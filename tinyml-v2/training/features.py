"""Turn sound into model input. firmware/components/SOUND_ML/sm_features.c is
the same maths in C; test_parity.py checks that the two agree."""
import numpy as np
import config as C

WINDOW = (0.5 * (1 - np.cos(2 * np.pi * np.arange(C.FRAME) / (C.FRAME - 1)))).astype(np.float32)


def hz_to_mel(f):
    return 2595.0 * np.log10(1.0 + np.asarray(f, float) / 700.0)


def mel_to_hz(m):
    return 700.0 * (10.0 ** (np.asarray(m, float) / 2595.0) - 1.0)


def mel_filterbank():
    """24 overlapping triangles, narrow at low pitch and wide at high pitch."""
    edges = mel_to_hz(np.linspace(hz_to_mel(C.MEL_LOW), hz_to_mel(C.MEL_HIGH), C.N_MEL + 2))
    freqs = np.arange(C.N_BINS) * C.SAMPLE_RATE / C.FRAME
    bank = np.zeros((C.N_MEL, C.N_BINS), np.float32)
    for b in range(C.N_MEL):
        left, centre, right = edges[b:b + 3]
        bank[b] = np.maximum(0, np.minimum((freqs - left) / (centre - left),
                                           (right - freqs) / (right - centre)))
        if bank[b].sum() < 0.5:      # band narrower than one FFT bin
            bank[b, int(round(centre / (C.SAMPLE_RATE / C.FRAME)))] = 1.0
        bank[b] /= bank[b].sum()
    return bank


MEL = mel_filterbank()


def power_frames(samples):
    """int16 samples -> [frames, 129] power spectrum (back-to-back 16 ms frames)."""
    x = np.asarray(samples, np.float32)
    x = x[:len(x) // C.FRAME * C.FRAME].reshape(-1, C.FRAME) / 32768.0
    x = x - x.mean(axis=1, keepdims=True)
    return (np.abs(np.fft.rfft(x * WINDOW, axis=1)) ** 2 / C.FRAME).astype(np.float32)


def features(power):
    """[..., T, 129] power -> [..., T, N_FEAT] model input.

    Subtracting the window's own average makes the result independent of volume:
    a quiet knock and a loud knock look the same to the model.
    """
    logmel = np.log(power @ MEL.T + C.LOG_EPS)
    logmel = (logmel - logmel.mean((-1, -2), keepdims=True)) / C.MEL_SCALE

    q = power[..., C.TONE_FIRST_BIN:] + 1e-9
    peak = q.argmax(-1)
    mid = np.clip(peak, 1, q.shape[-1] - 2)
    near = sum(np.take_along_axis(q, (mid + d)[..., None], -1)[..., 0] for d in (-1, 0, 1))
    purity = near / q.sum(-1)                       # 1 = one clean pitch, 0 = noise
    steady = np.zeros_like(purity)                  # same pitch as 3 frames ago?
    same = np.abs(peak[..., 3:] - peak[..., :-3]) <= 1
    steady[..., 3:] = same * np.minimum(purity[..., 3:], purity[..., :-3])
    return np.concatenate([logmel, 2 * purity[..., None], 2 * steady[..., None]], -1).astype(np.float32)
