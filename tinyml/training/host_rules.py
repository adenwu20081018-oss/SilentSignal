"""Run the ORIGINAL rule-based recognizer on a computer.

The rules are not rewritten: this cuts the relevant functions out of
firmware/main/main.c and firmware/components/MIC/MIC.c, adds a fake microphone
that reads samples from memory, and compiles the result with gcc.
"""
import subprocess
import tempfile
from pathlib import Path
import numpy as np
import config as C


def _between(text, start, end):
    return text[text.index(start):text.index(end)]


def build():
    main = (C.REPO / "firmware/main/main.c").read_text(encoding="utf-8")
    mic = (C.REPO / "firmware/components/MIC/MIC.c").read_text(encoding="utf-8")
    src = r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <setjmp.h>
#define MIC_SAMPLE_RATE 16000
#define ESP_OK 0
typedef int esp_err_t;
typedef struct {uint16_t peak,avg,f0_hz,crest_x10;uint8_t tone_x100,low_x100;uint16_t samples;} mic_frame_t;
''' + _between(mic, "#define MIC_FFT_N", "static const char *TAG") \
        + _between(main, "#define WARMUP_FRAMES", "#define KEY_CONFIRM") + r'''
static int16_t *pcm; static int total, pos; static jmp_buf finished; static int count[4];
static int MIC_ReadFrame(mic_frame_t *o) {
    uint32_t sum = 0; int peak = 0;
    if (pos + 256 > total) longjmp(finished, 1);
    for (int i = 0; i < 256; i++) { int a = abs(pcm[pos+i]); if (a > 32767) a = 32767; sum += a; if (a > peak) peak = a; }
    o->peak = peak; o->avg = sum / 256; o->samples = 256;
    o->crest_x10 = o->avg ? (uint16_t)(peak * 10u / o->avg) : 0;
    mic_spectrum(pcm + pos, o); pos += 256; return 0;
}
static uint8_t view_take_ack(void) { return 0; }
static void view_store_level(uint16_t a, uint8_t b) { (void)a; (void)b; }
static void view_other_done(void) {}
static uint8_t view_publish(uint8_t r, uint8_t b) { (void)b; count[r]++; return r; }
''' + _between(main, "static uint16_t gate_of", "static void ui_task") + r'''
int main(void) {   /* stdin: int32 length + samples, repeated */
    while (fread(&total, 4, 1, stdin) == 1) {
        pcm = malloc(total * 2 + 2); if (fread(pcm, 2, total, stdin) != (size_t)total) return 1;
        pos = 0; memset(count, 0, sizeof count);
        if (!setjmp(finished)) mic_task(0);
        printf("%d %d %d\n", count[1], count[2], count[3]); free(pcm);
    }
}
'''
    d = Path(tempfile.mkdtemp())
    (d / "rules.c").write_text(src, encoding="utf-8")
    subprocess.run(["gcc", "-O2", "-w", str(d / "rules.c"), "-o", str(d / "rules"), "-lm"], check=True)
    return d / "rules"


def run(sample_list):
    """list of int16 arrays -> list of (knock alerts, doorbell alerts, 'other' count)"""
    blob = b"".join(np.int32(len(x)).tobytes() + np.asarray(x, np.int16).tobytes() for x in sample_list)
    text = subprocess.run([str(build())], input=blob, capture_output=True, check=True).stdout.decode()
    return [tuple(map(int, line.split())) for line in text.splitlines()]


def candidate_frames(x):
    """Hybrid gate: is this 16 ms frame clearly louder than the running background?
    Noise tracker from main.c, plus slow upward recovery: the original
    never adapts if the background suddenly more than doubles."""
    f = np.abs(np.asarray(x[:len(x) // C.FRAME * C.FRAME], np.int32)).reshape(-1, C.FRAME)
    peak, avg = f.max(1), f.sum(1) // C.FRAME
    noise, out = 4000, np.zeros(len(f), bool)
    for i in range(len(f)):
        if i < 12:
            noise = min(noise, avg[i]) if avg[i] > 0 else noise
            continue
        if 0 < avg[i] < noise * 2:
            noise = (noise * 15 + avg[i]) // 16
        elif avg[i] > 0:
            noise += max(1, noise // 256)       # slowly accept a louder room
        noise = max(noise, 30)
        out[i] = peak[i] >= max(noise * C.GATE_RATIO, C.GATE_MIN)
    return out
