"""Decisions, exactly as the firmware makes them, so clip scores mean something."""
import numpy as np
import config as C
from features import features


def windows(power):
    """Slide the 1-second window over a clip, with quiet before and after it."""
    rng = np.random.default_rng(0)
    quiet = (np.percentile(power, 15, axis=0) * rng.exponential(1, (C.N_FRAMES, C.N_BINS))).astype(np.float32)
    p = np.concatenate([quiet, power, quiet[:16]])
    ends = np.arange(C.N_FRAMES, len(p) + 1, C.HOP_FRAMES)
    x = features(np.stack([p[e - C.N_FRAMES:e] for e in ends]))
    return x[:, :, None, :], ends - C.N_FRAMES       # end frame, relative to the clip


def alerts(probs, threshold=C.THRESHOLD, smooth=C.SMOOTH):
    """Which alerts would fire: (knock?, doorbell?)"""
    avg = np.stack([probs[i:i + smooth].mean(0) for i in range(len(probs) - smooth + 1)])
    return bool((avg[:, C.KNOCK] > threshold).any()), bool((avg[:, C.DOORBELL] > threshold).any())


def verdict(knock, bell):
    return "both" if knock and bell else "knock" if knock else "doorbell" if bell else "other"
