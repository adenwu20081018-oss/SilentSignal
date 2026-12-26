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
    ["baby_01", "baby_02", "baby_03", "baby_04", "baby_05", "baby_06"],
    ["baby_07", "baby_08"],
    ["phone_06", "phone_07"],
    ["people_01", "people_06"],
    ["siren_03", "siren_04"],
]


PREFIX = {"knock": C.KNOCK, "doorbell": C.DOORBELL, "phone": C.PHONE, "people": C.TALKING,
          "baby": C.BABY, "siren": C.SIREN}
TALKING_BACKGROUNDS = {f"background_{i:02d}" for i in (3, 7, 8, 9, 18)}   # labelled "(talking)" by the author
ESC50 = {"door_wood_knock": C.KNOCK, "crying_baby": C.BABY, "siren": C.SIREN}
ESC50_SKIP = {"laughing"}                    # too close to talking to call it "other"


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
    for p in sorted((C.REPO / "recordings").glob("*.m4a")) + sorted((C.DATA / "phone").glob("*.m4a")):
        kind = p.stem.split("_")[0]
        label = C.TALKING if p.stem in TALKING_BACKGROUNDS else PREFIX.get(kind, C.OTHER)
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
        if r["category"] in ESC50_SKIP:
            continue
        label = ESC50.get(r["category"], C.OTHER)
        x = read_audio(root / "audio" / r["filename"])
        nz = np.nonzero(x)[0]                       # ESC-50 pads short clips with silence
        x = x[:nz[-1] + 1] if len(nz) else x
        if len(x) >= C.FRAME * 12:
            clips.append(_make(r["filename"][:-4], label, "esc_" + r["src_file"], "esc50", x,
                               detail=r["category"], fold=int(r["fold"])))
    return clips


def load_voices(root, per_speaker=12):
    """Different voices for TRAINING ONLY, from the Free Spoken Digit Dataset (CC BY-SA 4.0).
    Single digits are strung together so they sound more like continuous speech."""
    rng, clips = np.random.default_rng(1), []
    by = {}
    for p in sorted((Path(root) / "recordings").glob("*.wav")):
        by.setdefault(p.stem.split("_")[1], []).append(p)
    for who, files in by.items():
        for i in range(per_speaker):
            parts = []
            for p in rng.choice(files, 12, replace=False):
                x = read_audio(p).astype(np.float32)
                parts += [x / max(1, np.abs(x).max()) * 6000, rng.normal(0, 8, int(rng.uniform(0.02, 0.35) * C.SAMPLE_RATE))]
            clips.append(_make(f"voice_{who}_{i:02d}", C.TALKING, "voice_" + who, "voices", np.concatenate(parts).astype(np.int16)))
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


def synth_ring(rng):
    """A made-up phone ring: two tones swapping quickly, on for a while, then off. TRAINING ONLY."""
    n = int(C.SAMPLE_RATE * rng.uniform(2.5, 4))
    t = np.arange(n) / C.SAMPLE_RATE
    f1 = np.exp(rng.uniform(np.log(400), np.log(1600)))
    f2, swap = f1 * rng.uniform(1.1, 1.5), rng.uniform(8, 28)
    first = np.sin(2 * np.pi * swap * t) > 0
    x = np.zeros(n)
    for h in range(1, rng.integers(2, 7)):
        amp = h ** -rng.uniform(0.2, 1.5)
        for f, on in ((f1, first), (f2, ~first)):
            if f * h < 7500:
                x += amp * on * np.sin(2 * np.pi * f * h * t)
    on, off = rng.uniform(0.4, 2.0), rng.uniform(0.2, 2.0)
    x = x * (((t + rng.uniform(0, 1)) % (on + off)) < on)
    x = x / (np.abs(x).max() + 1e-9) * rng.uniform(0.05, 0.4) + rng.normal(0, 10 ** rng.uniform(-4, -2.7), n)
    return x * 32767


class Sampler:
    """Endless supply of augmented 1-second training examples.

    Augmentation: random time shift, pitch shift, volume, microphone colour (EQ),
    background-noise mixing and microphone hiss.
    """

    def __init__(self, clips, seed, n_synth=150):
        self.rng = rng = np.random.default_rng(seed)
        self.pos = {c: {} for c in range(1, len(C.CLASSES))}
        self.neg = {}
        for c in clips:
            if c.label == C.OTHER:
                self.neg.setdefault("own" if c.source != "esc50" else "esc50", []).append(c.power)
            else:
                versions = [(p, active_frames(p)) for p in [c.power] * 3 + c.variants]
                self.pos[c.label].setdefault("public" if c.source in ("esc50", "voices") else "own", []).append(versions)
        self.synth = {c: [(p, active_frames(p)) for p in (power_frames(make(rng)) for _ in range(n_synth))]
                      for c, make in ((C.DOORBELL, synth_chime), (C.PHONE, synth_ring))} if n_synth else {}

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
            y = rng.choice(len(C.CLASSES), p=C.CLASS_MIX)
            if y != C.OTHER and not self.pos[y]:
                y = C.OTHER                      # class missing from this split
            bg = self._negative()
            if y == C.OTHER:
                p = bg
                if rng.random() < 0.3:
                    p = p + self._negative() * 10 ** rng.uniform(-1.5, 0.5)
            else:
                if y in self.synth and rng.random() < 0.35:
                    versions = self.synth[y]
                else:
                    pool = self._pool(self.pos[y])
                    versions = pool[rng.integers(len(pool))]
                src, hits = versions[rng.integers(len(versions))]
                p = self._crop(src, rng.choice(hits) - rng.integers(6, C.N_FRAMES - 6))
                if y in (C.KNOCK, C.DOORBELL, C.PHONE) and self.pos[C.TALKING] and rng.random() < 0.3:
                    pool = self._pool(self.pos[C.TALKING])       # someone talking over the real sound
                    talk, th = pool[rng.integers(len(pool))][0]
                    bg = self._crop(talk, rng.choice(th) - rng.integers(4, C.N_FRAMES - 4))
                if rng.random() < 0.5:
                    p = p + bg * p.max() / (bg.max() + 1e-9) * 10 ** rng.uniform(-3, -0.8)
            colour = np.linspace(-1, 1, C.N_BINS) * rng.uniform(-0.5, 0.5) + \
                np.interp(np.arange(C.N_BINS), np.arange(0, C.N_BINS, 8), rng.normal(0, 0.12, 17))
            hiss = 10 ** rng.uniform(-8, -5.5) * rng.exponential(1, (C.N_FRAMES, C.N_BINS))
            xs.append(p * 10 ** rng.uniform(-1.2, 0.6) * 10 ** colour + hiss)
            ys.append(y)
        return np.stack(xs).astype(np.float32), np.array(ys)
