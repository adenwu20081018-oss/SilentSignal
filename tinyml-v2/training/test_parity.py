"""Does the ESP32 code compute the same thing as the Python training code?

Compiles sm_features.c and sm_engine.c with gcc, runs them on every clip in
recordings/, and compares model inputs and final alerts with Python.
"""
import ctypes
import subprocess
import sys
import tempfile
import numpy as np
import config as C
from dataset import read_audio, PREFIX, TALKING_BACKGROUNDS
from features import features, power_frames
from quantize import FW, Lite

SHIM = r'''
#include "sm_engine.h"
static sm_engine_t e; static sm_features_t f;
void t_reset(void *model, int hybrid) { sm_engine_init(&e, (sm_model_fn)model, hybrid); sm_features_reset(&f); }
int t_engine(const int16_t *p) { return sm_engine_push(&e, p); }
void t_feat(const int16_t *p) { sm_features_push(&f, p); }
void t_read(int8_t *o) { sm_features_read(&f, o); }
void t_runs(unsigned *r) { r[0] = e.runs; r[1] = e.skipped; }
'''


def main():
    d = tempfile.mkdtemp()
    open(f"{d}/shim.c", "w").write(SHIM)
    subprocess.run(["gcc", "-O2", "-Wall", "-shared", "-fPIC", f"-I{FW}/include", f"{d}/shim.c", str(FW / "sm_features.c"),
                    str(FW / "sm_engine.c"), str(FW / "sm_model.c"), "-o", f"{d}/sm.so", "-lm"], check=True)
    lib = ctypes.CDLL(f"{d}/sm.so")
    lite = Lite((C.MODELS / "silentsignal_int8.tflite").read_bytes())
    s, z = lite.i["quantization"]; so, zo = lite.o["quantization"]
    shape = (C.N_FRAMES, 1, C.N_FEAT)

    @ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int8), ctypes.POINTER(ctypes.c_float))
    def model(inp, probs):
        out = lite.raw(np.ctypeslib.as_array(inp, (int(np.prod(shape)),)).reshape(shape).copy())
        for c in range(len(C.CLASSES)):
            probs[c] = (int(out[c]) - zo) * so
        return True

    worst = total = off = 0
    runs = np.zeros(2, np.uint32)
    ok = {0: 0, 1: 0}
    files = sorted((C.REPO / "recordings").glob("*.m4a")) + sorted((C.DATA / "phone").glob("*.m4a"))
    for p in files:
        x = read_audio(p); x = x[:len(x) // C.FRAME * C.FRAME].copy()
        frames = x.reshape(-1, C.FRAME); power = power_frames(x)
        ptr = lambda f: f.ctypes.data_as(ctypes.c_void_p)
        lib.t_reset(model, 0)
        for i, f in enumerate(frames):
            lib.t_feat(ptr(f))
            if i + 1 >= C.N_FRAMES and i % 16 == 0:
                got = np.zeros(int(np.prod(shape)), np.int8); lib.t_read(ptr(got))
                ref = features(power[i + 1 - C.N_FRAMES:i + 1])
                ref = np.clip(np.floor(ref / s + 0.5) + z, -128, 127).astype(int).ravel()
                diff = np.abs(ref - got); worst = max(worst, diff.max()); off += (diff > 0).sum(); total += diff.size
        for hybrid in (0, 1):                 # quiet second first, like a running device
            lib.t_reset(model, hybrid)
            rng = np.random.default_rng(0)
            quiet = (rng.normal(0, 12, (C.N_FRAMES, C.FRAME))).astype(np.int16)
            fired = {lib.t_engine(ptr(f)) for f in np.concatenate([quiet, frames])} - {0}
            label = C.TALKING if p.stem in TALKING_BACKGROUNDS else PREFIX.get(p.stem.split("_")[0], 0)
            truth = {label} - {0}
            ok[hybrid] += fired == truth
            if hybrid:
                r = np.zeros(2, np.uint32); lib.t_runs(ptr(r)); runs += r
    print(f"model input: {total} values compared, {off / total:.3%} differ, largest difference {worst} step(s) of 1/256 range")
    print(f"C engine on {len(files)} clips the final model was TRAINED on (checks wiring, not accuracy): AI {ok[0]}, hybrid {ok[1]} as labelled")
    print(f"hybrid skipped the model {runs[1]} of {runs.sum()} times")
    sys.exit(worst > 2)


if __name__ == "__main__":
    main()
