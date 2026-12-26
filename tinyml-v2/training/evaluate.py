"""Score the seven-answer model on clips it never heard, and compare it with version 1.

  python evaluate.py --v1 /path/to/version1/cv_predictions.pkl   (--v1 is optional)
"""
import argparse
import csv
import json
import pickle
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config as C
from engine import alerts, verdict

EXTRA_OK = {"knock_with_voices": {C.TALKING}}      # both answers are true for this clip
N = len(C.CLASSES)


def judge(r, th=C.THRESHOLD):
    fired = alerts(r["probs"], th) - (EXTRA_OK.get(r["name"], set()) - {r["label"]})
    want = {r["label"]} - {C.OTHER}
    return fired, fired == want, want <= fired


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--v1"); a = ap.parse_args()
    res = pickle.load(open(C.DATA / "cv_predictions.pkl", "rb"))
    seeds = sorted({r["seed"] for r in res}); out = {}
    for src, title in (("phone", "own"), ("esc50", "esc50")):
        part = [r for r in res if r["source"] == src]
        if not part:
            continue
        m = np.zeros((N, N + 1)); count = np.zeros(N); exact = np.zeros(N); caught = np.zeros(N)
        for r in part:
            fired, ok, hit = judge(r); t = r["label"]
            count[t] += 1; exact[t] += ok; caught[t] += hit
            for c in fired or {C.OTHER}:
                m[t, c] += 1
        k = len(seeds)
        out[title] = {C.CLASSES[t]: dict(clips=int(count[t] / k), recognized=round(caught[t] / k, 2), exactly_right=round(exact[t] / k, 2),
                                         also_or_instead={C.CLASSES[c]: round(float(m[t, c]) / k, 2) for c in range(N) if c != t and m[t, c]})
                      for t in range(N) if count[t]}
        print("\n" + title)
        for c, d in out[title].items():
            print(f"  {c:9s}{d['clips']:5d} clips  recognized {d['recognized'] if c != 'other' else '':7}  exactly right {d['exactly_right']:7}  {d['also_or_instead']}")
        rows = [t for t in range(N) if count[t]]
        fig, ax = plt.subplots(figsize=(8, 0.62 * len(rows) + 1.8), dpi=130)
        frac = m[rows, :N] / count[rows, None]
        ax.imshow(frac, cmap="Blues", vmin=0, vmax=1, aspect="auto")
        for y in range(len(rows)):
            for x in range(N):
                if frac[y, x]:
                    ax.text(x, y, f"{m[rows[y], x] / k:.1f}".removesuffix(".0"), ha="center", va="center", color="white" if frac[y, x] > .55 else "#333")
        ax.set(xticks=range(N), xticklabels=C.CLASSES, yticks=range(len(rows)), yticklabels=[f"{C.CLASSES[t]} ({round(count[t] / k)})" for t in rows],
               xlabel="Device says", ylabel="Actual sound (clips)")
        ax.spines[:].set_visible(False); fig.tight_layout(); fig.savefig(C.REPORTS / f"confusion_{title}.png"); plt.close(fig)
    if a.v1:
        old = [r for r in pickle.load(open(a.v1, "rb")) if r["source"] == "phone"]
        cmpd = {}
        for name, data in (("v1", old), ("v2", res)):
            data = [r for r in data if r["source"] == "phone" and r["name"].split("_")[0] in ("knock", "doorbell", "background")]
            k = len({r["seed"] for r in data}); c = dict(knocks=0, doorbells=0, false_knock_or_bell=0)
            for r in data:
                f = alerts(r["probs"]) & {1, 2}; kind = r["name"].split("_")[0]
                c["knocks"] += kind == "knock" and f == {1}; c["doorbells"] += kind == "doorbell" and f == {2}
                c["false_knock_or_bell"] += kind == "background" and bool(f)
            cmpd[name] = {q: round(v / k, 2) for q, v in c.items()}
        out["same_55_clips"] = cmpd; print("\nknock/doorbell alerts on the same 55 clips (14 knocks, 12 doorbells, 29 backgrounds):", cmpd)
    json.dump(out, open(C.REPORTS / "metrics.json", "w"), indent=1)
    with open(C.REPORTS / "own_clip_results.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["clip", "truth", "repeat", "device_said", "exactly_right"])
        for r in res:
            if r["source"] == "phone":
                fired, ok, _ = judge(r); w.writerow([r["name"], C.CLASSES[r["label"]], r["seed"], verdict(fired), ok])
    hist = json.load(open(C.REPORTS / "training_history.json"))
    fig, ax = plt.subplots(figsize=(7, 4), dpi=130)
    for key, col, lab in (("accuracy", "#2f6fb0", "training examples"), ("val_accuracy", "#d9822b", "unheard clips")):
        v = np.array([h[key] for h in hist]).mean(0); ax.plot(np.arange(1, len(v) + 1), v, color=col, label=lab)
    ax.set(ylim=(0, 1), xlabel="Epoch", title="Accuracy on 1-second examples"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(C.REPORTS / "training_curves.png"); plt.close(fig)


if __name__ == "__main__":
    main()
