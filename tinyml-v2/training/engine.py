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


def alerts(probs, threshold=C.THRESHOLD, hold=C.HOLD):
    """The set of sound numbers the device would announce during a clip."""
    fired = set()
    for c in range(1, probs.shape[1]):
        k = hold[c]
        avg = [probs[i:i + k, c].mean() for i in range(len(probs) - k + 1)]
        if avg and max(avg) > threshold:
            fired.add(c)
    return fired


def verdict(fired):
    names = [C.CLASSES[c] for c in sorted(fired)]
    return "+".join(names) if names else "other"
