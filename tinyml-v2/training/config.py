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

CLASSES = ["other", "knock", "doorbell", "phone", "talking", "baby", "siren"]   # index = model output number
OTHER, KNOCK, DOORBELL, PHONE, TALKING, BABY, SIREN = range(7)
# How often each class appears in training
CLASS_MIX = [0.28, 0.15, 0.22, 0.11, 0.11, 0.06, 0.07]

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
# How many answers in a row (128 ms apart) are averaged for each class before it may
# be announced. Knocks are short, so 2. A siren keeps going, so it needs 10 (about
# 1.3 s); that stops one-second doorbell chimes from being called sirens.
HOLD = [2, 2, 2, 3, 4, 4, 10]
THRESHOLD = 0.80         # the average must be above this to raise an alert
COOLDOWN_FRAMES = 94     # about 1.5 s before the same alert can fire again

# Hybrid gate: a 16 ms frame is "loud" if its peak is above GATE_RATIO x the
# background average. Steady hiss alone already peaks at about 3.5 x its average.
GATE_RATIO = 8
GATE_MIN = 200
