"""Every number shared by training and firmware lives here.

export_c.py copies these values into the firmware's header file, so the ESP32
and the computer always agree on how sound is turned into model input.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # .../tinyml
REPO = ROOT.parent
DATA = ROOT / "data"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"

CLASSES = ["other", "knock", "doorbell"]            # index = model output number
OTHER, KNOCK, DOORBELL = 0, 1, 2

SAMPLE_RATE = 16000      # same as MIC_SAMPLE_RATE in MIC.h
FRAME = 256              # same as MIC_FFT_N in MIC.c -> 16 ms per frame
N_BINS = FRAME // 2 + 1  # 129 FFT bins, 62.5 Hz apart
N_MEL = 24               # Mel bands per frame
N_TONE = 2               # tone purity, tone steadiness
N_FEAT = N_MEL + N_TONE
N_FRAMES = 64            # one model input = 64 frames = 1.024 s
MEL_LOW, MEL_HIGH = 100.0, 7600.0
LOG_EPS = 1e-7
MEL_SCALE = 2.5          # divides the log-Mel values so they are roughly -2..2
TONE_FIRST_BIN = 5       # ignore rumble below about 300 Hz when finding a tone

HOP_FRAMES = 8           # run the model every 8 frames = 128 ms
SMOOTH = 2               # average this many predictions in a row
THRESHOLD = 0.80         # the average must be above this to raise an alert
COOLDOWN_FRAMES = 94     # about 1.5 s before the same alert can fire again

# Hybrid gate: a 16 ms frame is "loud" if its peak is above GATE_RATIO x the
# background average. Steady hiss alone already peaks at about 3.5 x its average.
GATE_RATIO = 8
GATE_MIN = 200
