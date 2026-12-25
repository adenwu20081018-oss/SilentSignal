"""Compare the original rules, the TinyML model and the hybrid on the same clips.

Uses cross-validation predictions: every clip is scored by a model that never
heard it. Writes tables and graphs to tinyml/reports/.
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
import host_rules
from dataset import read_audio
from engine import alerts, verdict

ENGINES = ["Original rules", "TinyML", "Hybrid"]
VERDICTS = ["other", "knock", "doorbell", "both"]
BLUE, ORANGE, GREEN, INK = "#2f6fb0", "#d9822b", "#3f8f5f", "#333"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 130})


def audio_path(name, source, esc50):
    if source == "phone":
        return C.REPO / "recordings" / f"{name}.m4a"
    if source == "device":
        return next((C.DATA / "device").rglob(f"{name}.wav"))
    return f"{esc50}/audio/{name}.wav"


def hybrid_probs(r, x):
    """The model only runs if the last second contained a candidate frame."""
    cand, p = host_rules.candidate_frames(x), r["probs"].copy()
    ran = np.array([cand[max(0, e - C.N_FRAMES):max(0, e)].any() for e in r["ends"]])
    p[~ran] = [1, 0, 0]
    return p, ran.mean()


def metrics(cm):
    """cm[truth][verdict] with 3 truths x 4 verdicts. 'both' always counts as wrong."""
    out = {"accuracy": float(np.trace(cm[:, :3]) / cm.sum())}
    for i, c in enumerate(C.CLASSES):
        tp, said, true = cm[i, i], cm[:, i].sum(), cm[i].sum()
        prec, rec = tp / said if said else 0.0, tp / true if true else 0.0
        out[c] = dict(precision=float(prec), recall=float(rec), f1=float(2 * prec * rec / (prec + rec) if prec + rec else 0))
    out["false_alert_rate"] = float(cm[0, 1:].sum() / max(1, cm[0].sum()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esc50", default=None)
    a = ap.parse_args()
    res = pickle.load(open(C.DATA / "cv_predictions.pkl", "rb"))
    seeds = sorted({r["seed"] for r in res})
    uniq = {(r["source"], r["name"]): r for r in res}
    audio = {k: read_audio(audio_path(k[1], k[0], a.esc50)) for k in uniq}
    keys = list(uniq)
    rules = {k: verdict(n[0] > 0, n[1] > 0) for k, n in zip(keys, host_rules.run([audio[k] for k in keys]))}

    rows, sweeps, ran_all = [], {}, {}
    ths = np.round(np.arange(0.3, 0.96, 0.05), 2)
    for r in res:
        k = (r["source"], r["name"])
        hp, ran = hybrid_probs(r, audio[k])
        ran_all.setdefault(k[0], []).append(ran)
        rows.append(dict(source=k[0], clip=k[1], detail=r["detail"], truth=C.CLASSES[r["label"]], seed=r["seed"],
                         **{"Original rules": rules[k], "TinyML": verdict(*alerts(r["probs"])), "Hybrid": verdict(*alerts(hp))}))
        for t in ths:
            v = verdict(*alerts(r["probs"], t))
            sweeps.setdefault((k[0], t), []).append((r["label"], v))
    with open(C.REPORTS / "clip_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)

    summary, cms = {}, {}
    for s in sorted({r["source"] for r in rows}):
        for e in ENGINES:
            per = []
            for sd in seeds:
                cm = np.zeros((3, 4), int)
                for r in rows:
                    if r["source"] == s and r["seed"] == sd:
                        cm[C.CLASSES.index(r["truth"]), VERDICTS.index(r[e])] += 1
                per.append(cm)
            cms[s, e] = np.stack(per)
            summary[f"{s} | {e}"] = dict(counts_mean=cms[s, e].mean(0).round(2).tolist(),
                                         correct_each_repeat=[int(np.trace(c[:, :3])) for c in per], clips=int(per[0].sum()),
                                         **metrics(cms[s, e].mean(0)))
        summary[f"{s} | model runs in hybrid"] = float(np.mean(ran_all[s]))
    json.dump(summary, open(C.REPORTS / "metrics.json", "w"), indent=1)

    for s in sorted({r["source"] for r in rows}):
        print(f"\n{s}: rows = truth {C.CLASSES}, columns = {VERDICTS}, average of {len(seeds)} repeats")
        for e in ENGINES:
            m = summary[f"{s} | {e}"]
            print(f"  {e:15s} correct {m['correct_each_repeat']} of {m['clips']}  false alerts {m['false_alert_rate']:.0%}  {m['counts_mean']}")
        fig, ax = plt.subplots(1, 3, figsize=(13, 3.9))
        for a_, e in zip(ax, ENGINES):
            cm = cms[s, e].mean(0); n = cm.sum(1, keepdims=True); shown = [i for i in range(3) if n[i, 0]]
            a_.imshow(cm[shown] / n[shown], cmap="Blues", vmin=0, vmax=1, aspect="auto")
            for yy, i in enumerate(shown):
                for j in range(4):
                    a_.text(j, yy, f"{cm[i, j]:.1f}".removesuffix(".0"), ha="center", va="center",
                            color="white" if cm[i, j] / n[i, 0] > .55 else INK)
            a_.set(title=e, xticks=range(4), xticklabels=VERDICTS, yticks=range(len(shown)),
                   yticklabels=[f"{C.CLASSES[i]} ({round(n[i, 0])})" for i in shown], xlabel="Device says")
            a_.spines[:].set_visible(False)
        ax[0].set_ylabel("Actual sound (clips)")
        fig.tight_layout(); fig.savefig(C.REPORTS / f"confusion_{s}.png"); plt.close(fig)

    # Per-category false alerts on ESC-50
    det = {}
    for r in rows:
        if r["source"] == "esc50":
            d = det.setdefault(r["detail"], {e: [] for e in ENGINES})
            for e in ENGINES:
                d[e].append(r[e] != r["truth"])
    if det:
        with open(C.REPORTS / "esc50_by_category.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["category", "wrong: " + ENGINES[0], "wrong: " + ENGINES[1], "wrong: " + ENGINES[2]])
            for k, d in sorted(det.items(), key=lambda kv: -np.mean(kv[1]["TinyML"])):
                w.writerow([k] + [f"{np.mean(d[e]):.3f}" for e in ENGINES])

    fig, ax = plt.subplots(figsize=(7, 4.2))
    src = "device" if any(s == "device" for s, _ in sweeps) else "phone"
    for lab, col, mark in ((C.KNOCK, ORANGE, "o"), (C.DOORBELL, GREEN, "s"), (C.OTHER, BLUE, "^")):
        y = [np.mean([v == C.CLASSES[l] if l else v != "other" for l, v in sweeps[src, t] if l == lab]) * 100 for t in ths]
        ax.plot(ths, y, color=col, marker=mark, ms=4, label={0: "Background wrongly alerting", 1: "Knocks detected", 2: "Doorbells detected"}[lab])
    ax.axvline(C.THRESHOLD, color=INK, lw=1, ls=":")
    ax.set(xlabel="Confidence needed before alerting", ylabel="% of clips", ylim=(0, 100), title="Trade-off when moving the confidence threshold")
    ax.legend(frameon=False, fontsize=9); fig.tight_layout(); fig.savefig(C.REPORTS / "threshold_tradeoff.png"); plt.close(fig)

    hist = json.load(open(C.REPORTS / "training_history.json"))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for a_, key, name in ((ax[0], "accuracy", "Accuracy"), (ax[1], "loss", "Loss")):
        for k, col, lab in ((key, BLUE, "training examples"), ("val_" + key, ORANGE, "unheard clips")):
            m = np.array([h[k] for h in hist]); x = np.arange(1, m.shape[1] + 1)
            a_.plot(x, m.mean(0), color=col, label=lab); a_.fill_between(x, m.min(0), m.max(0), color=col, alpha=.15, lw=0)
        a_.set(xlabel="Epoch", title=f"{name} on 1-second examples"); a_.legend(frameon=False)
    ax[0].set_ylim(0, 1); fig.tight_layout(); fig.savefig(C.REPORTS / "training_curves.png"); plt.close(fig)


if __name__ == "__main__":
    main()
