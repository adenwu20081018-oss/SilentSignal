"""Find clips, keep related clips together, and make training examples."""
import csv
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np
import config as C
from features import power_frames

# Clips in recordings/ that look like the same chime, door or session. They always
# stay on the same side of a split, otherwise the test would be too easy.
SAME_SOURCE = [
    ["doorbell_01", "doorbell_11"],
    ["doorbell_04", "doorbell_05", "doorbell_09", "doorbell_10"],
    ["doorbell_03", "doorbell_08"],
    ["knock_06", "knock_07", "knock_08"],
    ["knock_01", "knock_loud"],
    ["knock_noisy_1", "knock_noisy_2"],
]


@dataclass
class Clip:
    name: str
    label: int
    group: str                  # everything sharing a group stays in one split
    source: str                 # "phone", "device" or "esc50"
    power: np.ndarray           # [frames, 129]
    variants: list = field(default_factory=list)
    detail: str = ""            # e.g. ESC-50 category
    fold: int = -1              # ESC-50's own leak-safe fold


def read_audio(path):
    """Any audio file -> 16 kHz mono int16 (needs ffmpeg)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar",
                          str(C.SAMPLE_RATE), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16)


def repitch(x, ratio):
    return np.interp(np.arange(0, len(x) - 1, ratio), np.arange(len(x)), x)


def _make(name, label, group, source, x, **kw):
    ratios = (0.82, 0.9, 1.12, 1.25) if label != C.OTHER and source != "esc50" else ()
    return Clip(name, label, group, source, power_frames(x),
                [power_frames(repitch(x, r)) for r in ratios], **kw)


def load_phone():
    clips = []
    for p in sorted((C.REPO / "recordings").glob("*.m4a")):
        kind = p.stem.split("_")[0]
        label = {"knock": C.KNOCK, "doorbell": C.DOORBELL}.get(kind, C.OTHER)
        group = next((g[0] for g in SAME_SOURCE if p.stem in g), p.stem)
        clips.append(_make(p.stem, label, group, "phone", read_audio(p)))
    return clips


def load_device():
    """Clips recorded with collect/record_serial.py: data/device/<label>/<session>__*.wav"""
    clips = []
    for label, kind in enumerate(C.CLASSES):
        for p in sorted((C.DATA / "device" / kind).glob("*.wav")):
            clips.append(_make(p.stem, label, "device_" + p.stem.split("__")[0], "device", read_audio(p)))
    return clips


def load_esc50(root):
    """ESC-50 (CC BY-NC 3.0). door_wood_knock -> knock, everything else -> other."""
    root, clips = Path(root), []
    for r in csv.DictReader(open(root / "meta" / "esc50.csv")):
        label = C.KNOCK if r["category"] == "door_wood_knock" else C.OTHER
        x = read_audio(root / "audio" / r["filename"])
        nz = np.nonzero(x)[0]                       # ESC-50 pads short clips with silence
        x = x[:nz[-1] + 1] if len(nz) else x
        if len(x) >= C.FRAME * 12:
            clips.append(_make(r["filename"][:-4], label, "esc_" + r["src_file"], "esc50", x,
                               detail=r["category"], fold=int(r["fold"])))
    return clips


def active_frames(power):
    """Frames where something is happening, so a label is not put on silence."""
    e = np.log(power[:, 2:].sum(1) + C.LOG_EPS)
    hits = np.where(e > max(np.percentile(e, 20) + 1.2, e.max() - 4.5))[0]
    return hits if len(hits) else np.array([int(e.argmax())])


def synth_chime(rng):
    """A made-up doorbell: decaying notes. Used for TRAINING ONLY, never for testing."""
    n = int(C.SAMPLE_RATE * rng.uniform(2, 4))
    t, x, t0 = np.arange(n) / C.SAMPLE_RATE, np.zeros(n), 0.3
    base = np.exp(rng.uniform(np.log(450), np.log(2600)))
    partials = [(1, 1)] + [(rng.choice([2, 3, 4, 2.76, rng.uniform(1.2, 4.5)]), 10 ** rng.uniform(-1.8, -0.1))
                           for _ in range(rng.integers(0, 4))]
    decay = rng.uniform(1.5, 8)
    for i in range(rng.integers(1, 6)):
        f = base * 2 ** (rng.integers(-7, 8) / 12) if i else base
        env = (t >= t0) * np.exp(-decay * np.maximum(t - t0, 0))
        for ratio, amp in partials:
            if f * ratio < 7500:
                x += amp * env * np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 6))
        t0 += rng.uniform(0.15, 0.8)
    x = x / np.abs(x).max() * rng.uniform(0.05, 0.4) + rng.normal(0, 10 ** rng.uniform(-4, -2.7), n)
    return x * 32767


class Sampler:
    """Endless supply of augmented 1-second training examples.

    Augmentation: random time shift, pitch shift, volume, microphone colour (EQ),
    background-noise mixing and microphone hiss.
    """

    def __init__(self, clips, seed, n_synth=150):
        self.rng = rng = np.random.default_rng(seed)
        self.pos = {C.KNOCK: {}, C.DOORBELL: {}}
        self.neg = {}
        for c in clips:
            if c.label == C.OTHER:
                self.neg.setdefault("own" if c.source != "esc50" else "esc50", []).append(c.power)
            else:
                versions = [(p, active_frames(p)) for p in [c.power] * 3 + c.variants]
                self.pos[c.label].setdefault("own" if c.source != "esc50" else "esc50", []).append(versions)
        self.synth = [(p, active_frames(p)) for p in (power_frames(synth_chime(rng)) for _ in range(n_synth))]

    def _pool(self, pools):
        """Half from your own recordings, half from public data (when both exist)."""
        keys = sorted(pools)
        return pools[keys[self.rng.integers(len(keys))]]

    def _crop(self, p, start):
        rng, idx = self.rng, np.arange(start, start + C.N_FRAMES)
        out = np.percentile(p, 15, axis=0) * rng.exponential(1, (C.N_FRAMES, C.N_BINS))
        ok = (idx >= 0) & (idx < len(p))
        out[ok] = p[idx[ok]]
        return out

    def _negative(self):
        pool = self._pool(self.neg)
        p = pool[self.rng.integers(len(pool))]
        if self.rng.random() < 0.5:                 # aim at the loud part half the time
            return self._crop(p, self.rng.choice(active_frames(p)) - self.rng.integers(4, C.N_FRAMES - 4))
        return self._crop(p, self.rng.integers(-8, max(1, len(p) - C.N_FRAMES + 8)))

    def batch(self, n):
        rng, xs, ys = self.rng, [], []
        for _ in range(n):
            y = rng.choice([C.OTHER, C.OTHER, C.KNOCK, C.DOORBELL])
            bg = self._negative()
            if y == C.OTHER:
                p = bg
                if rng.random() < 0.3:
                    p = p + self._negative() * 10 ** rng.uniform(-1.5, 0.5)
            else:
                if y == C.DOORBELL and self.synth and rng.random() < 0.35:
                    versions = self.synth
                else:
                    pool = self._pool(self.pos[y])
                    versions = pool[rng.integers(len(pool))]
                src, hits = versions[rng.integers(len(versions))]
                p = self._crop(src, rng.choice(hits) - rng.integers(6, C.N_FRAMES - 6))
                if rng.random() < 0.5:
                    p = p + bg * p.max() / (bg.max() + 1e-9) * 10 ** rng.uniform(-3, -0.8)
            colour = np.linspace(-1, 1, C.N_BINS) * rng.uniform(-0.5, 0.5) + \
                np.interp(np.arange(C.N_BINS), np.arange(0, C.N_BINS, 8), rng.normal(0, 0.12, 17))
            hiss = 10 ** rng.uniform(-8, -5.5) * rng.exponential(1, (C.N_FRAMES, C.N_BINS))
            xs.append(p * 10 ** rng.uniform(-1.2, 0.6) * 10 ** colour + hiss)
            ys.append(y)
        return np.stack(xs).astype(np.float32), np.array(ys)
