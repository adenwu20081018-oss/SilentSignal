"""Pictures for the docs, drawn from real recordings."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config as C
from dataset import read_audio
from features import power_frames, features

plt.rcParams.update({"font.size": 11, "figure.dpi": 130})
shots = [("knock_01", "Knock", 0.6), ("doorbell_01", "Doorbell", 1.4), ("background_11", "Background noise", 3.0), ("background_03", "Background noise", 2.0)]
fig, ax = plt.subplots(2, 4, figsize=(13, 5.4), sharex=True, gridspec_kw={"height_ratios": [1, 2]})
for j, (name, title, start) in enumerate(shots):
    x = read_audio(C.REPO / "recordings" / f"{name}.m4a")
    s = int(start * C.SAMPLE_RATE) // C.FRAME
    f = features(power_frames(x)[s:s + C.N_FRAMES])
    w = x[s * C.FRAME:(s + C.N_FRAMES) * C.FRAME] / 32768
    ax[0, j].plot(np.arange(len(w)) / C.SAMPLE_RATE, w, lw=.5, color="#2f6fb0"); ax[0, j].set_ylim(-1, 1)
    ax[0, j].set_title(f"{title}\n{name}", fontsize=11)
    ax[1, j].imshow(f[:, :C.N_MEL].T, origin="lower", aspect="auto", cmap="magma", vmin=-2.5, vmax=2.5, extent=[0, 1.024, 0, C.N_MEL])
    ax[1, j].set_xlabel("Seconds")
ax[0, 0].set_ylabel("Sound wave"); ax[1, 0].set_ylabel("Pitch band (low to high)")
fig.tight_layout(); fig.savefig(C.REPORTS / "what_the_model_sees.png")
