"""Train the SilentSignal sound model.

  python train.py --mode cv    --esc50 ../data/ESC-50   # honest test: 5 rounds, each on unheard clips
  python train.py --mode final --esc50 ../data/ESC-50   # final model, trained on everything

--esc50 is optional. Clips in data/device/ (from record_serial.py) are used automatically.
"""
import argparse
import json
import os
import pickle
from multiprocessing import get_context
import numpy as np
import config as C

FOLDS = 5
EPOCHS, STEPS, BATCH = 50, 50, 64
PEAK_LR = 4e-3


def load_all(esc50, voices=None):
    from dataset import load_phone, load_device, load_esc50, load_voices
    cache = C.DATA / "cache.pkl"
    files = sorted((C.DATA / "device").rglob("*.wav")) + sorted((C.REPO / "recordings").glob("*.m4a")) + sorted((C.DATA / "phone").glob("*.m4a"))
    key = [str(esc50), str(voices)] + [f"{f}:{f.stat().st_mtime}" for f in files]
    if cache.exists():
        old = pickle.load(open(cache, "rb"))
        if old["key"] == key:
            return old["clips"]
    clips = load_phone() + load_device() + (load_esc50(esc50) if esc50 else []) + (load_voices(voices) if voices else [])
    cache.parent.mkdir(exist_ok=True)
    pickle.dump({"key": key, "clips": clips}, open(cache, "wb"))
    return clips


def assign_folds(clips, seed=0):
    """Every group (same source) goes to exactly one fold. ESC-50 keeps its official
    folds, except that a few original recordings appear in two of them; those clips are
    moved together so nothing leaks."""
    rng = np.random.default_rng(seed)
    fold = {}
    for label in range(len(C.CLASSES)):
        groups = sorted({c.group for c in clips if c.label == label and c.source not in ("esc50", "voices")})
        rng.shuffle(groups)
        fold.update({g: i % FOLDS for i, g in enumerate(groups)})
    for c in clips:
        if c.source == "esc50":
            fold.setdefault(c.group, c.fold - 1)
    return np.array([-1 if c.source == "voices" else fold[c.group] for c in clips])   # -1: always train


def fit(train_clips, val_clips, seed):
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(1)
    from dataset import Sampler
    from features import features
    import model as M
    net = M.build(seed)
    net.compile(tf.keras.optimizers.Adam(tf.keras.optimizers.schedules.CosineDecay(
                    PEAK_LR / 10, EPOCHS * STEPS - 200, warmup_target=PEAK_LR, warmup_steps=200)),
                tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.05), metrics=["accuracy"])
    data = Sampler(train_clips, seed)

    def stream():
        while True:
            p, y = data.batch(BATCH)
            yield features(p)[:, :, None, :], np.eye(len(C.CLASSES), dtype=np.float32)[y]
    val = None
    if val_clips:     # only for drawing the curve; never used to pick or stop a model
        p, y = Sampler(val_clips, 999, n_synth=0).batch(600)
        val = (features(p)[:, :, None, :], np.eye(len(C.CLASSES), dtype=np.float32)[y])
    h = net.fit(stream(), steps_per_epoch=STEPS, epochs=EPOCHS, validation_data=val, verbose=0)
    return net, {k: [float(v) for v in vs] for k, vs in h.history.items()}


def run_fold(args):
    esc50, voices, seed, k = args
    from engine import windows
    clips = load_all(esc50, voices)
    fold = assign_folds(clips, seed)
    train = [c for c, f in zip(clips, fold) if f != k]
    test = [c for c, f in zip(clips, fold) if f == k]
    assert not {c.group for c in train} & {c.group for c in test}, "leak!"
    net, hist = fit(train, test, seed * 10 + k)
    out = []
    for c in test:
        x, ends = windows(c.power)
        out.append(dict(name=c.name, label=c.label, source=c.source, detail=c.detail, seed=seed, fold=k,
                        probs=net(x, training=False).numpy(), ends=ends))
    print(f"seed {seed} fold {k}: trained on {len(train)} clips, tested on {len(test)}", flush=True)
    return out, hist


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["cv", "final"], default="cv")
    ap.add_argument("--esc50", default=None)
    ap.add_argument("--voices", default=None, help="Free Spoken Digit Dataset folder")
    ap.add_argument("--seeds", type=int, default=3, help="repeat the whole test this many times")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    clips = load_all(a.esc50, a.voices)
    C.REPORTS.mkdir(exist_ok=True), C.MODELS.mkdir(exist_ok=True)
    print({f"{s}/{C.CLASSES[l]}": sum(c.source == s and c.label == l for c in clips)
           for s in sorted({c.source for c in clips}) for l in range(len(C.CLASSES))})
    if a.mode == "cv":
        jobs = [(a.esc50, a.voices, s, k) for s in range(a.seeds) for k in range(FOLDS)]
        with get_context("spawn").Pool(a.jobs) as pool:
            res = pool.map(run_fold, jobs, chunksize=1)
        pickle.dump(sum((r[0] for r in res), []), open(C.DATA / "cv_predictions.pkl", "wb"))
        json.dump([r[1] for r in res], open(C.REPORTS / "training_history.json", "w"))
        print("saved; now run: python evaluate.py")
    else:
        net, _ = fit(clips, None, 0)
        net.save(C.MODELS / "silentsignal_float.keras")
        print("saved models/silentsignal_float.keras; now run: python quantize.py")
