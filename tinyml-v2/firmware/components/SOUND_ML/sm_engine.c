#include "sm_engine.h"
#include <stdlib.h>
#include <string.h>

#define WARMUP 12

void sm_engine_init(sm_engine_t *e, sm_model_fn model, bool hybrid)
{
    memset(e, 0, sizeof(*e));
    e->model = model;
    e->hybrid = hybrid;
    e->noise = 4000;
    e->warmup = WARMUP;
    e->frames_since_loud = SM_FRAMES;
    e->frames_to_next_run = SM_HOP;
}

/* Background-noise tracker from the original rules, plus slow upward recovery:
 * the original never adapts if the background suddenly more than doubles. */
static bool frame_is_loud(sm_engine_t *e, const int16_t *pcm)
{
    uint32_t sum = 0, gate;
    int peak = 0, avg;

    for (int i = 0; i < SM_FRAME; i++) {
        int a = abs(pcm[i]);
        sum += a;
        if (a > peak) {
            peak = a;
        }
    }
    avg = sum / SM_FRAME;
    if (e->warmup) {
        e->warmup--;
        if (avg > 0 && avg < e->noise) {
            e->noise = avg;
        }
        return false;
    }
    if (avg > 0 && avg < e->noise * 2) {
        e->noise = (e->noise * 15u + avg) / 16u;
    } else if (avg > 0) {
        e->noise += 1 + e->noise / 256 - (e->noise >= 256);   /* slowly accept a louder room */
    }
    if (e->noise < 30) {
        e->noise = 30;
    }
    gate = (uint32_t)e->noise * SM_GATE_RATIO;
    return peak >= (int)(gate < SM_GATE_MIN ? SM_GATE_MIN : gate);
}

int sm_engine_push(sm_engine_t *e, const int16_t pcm[SM_FRAME])
{
    static int8_t input[SM_FRAMES * SM_FEAT];
    float probs[SM_CLASSES] = { 1.0f };
    int fired = SM_OTHER;

    if (frame_is_loud(e, pcm)) {
        e->frames_since_loud = 0;
    } else if (e->frames_since_loud < SM_FRAMES) {
        e->frames_since_loud++;
    }
    for (int c = 0; c < SM_CLASSES; c++) {
        if (e->cooldown[c]) {
            e->cooldown[c]--;
        }
    }
    sm_features_push(&e->features, pcm);
    if (!sm_features_ready(&e->features) || --e->frames_to_next_run > 0) {
        return SM_OTHER;
    }
    e->frames_to_next_run = SM_HOP;

    if (e->hybrid && e->frames_since_loud >= SM_FRAMES) {
        e->skipped++;                      /* quiet second: save the work */
    } else {
        sm_features_read(&e->features, input);
        if (!e->model(input, probs)) {
            return SM_OTHER;
        }
        e->runs++;
    }

    memmove(e->last[1], e->last[0], sizeof(e->last[0]) * (SM_HISTORY - 1));
    memcpy(e->last[0], probs, sizeof(probs));
    if (e->n_last < SM_HISTORY) {
        e->n_last++;
    }
    for (int c = 0; c < SM_CLASSES; c++) {
        e->smoothed[c] = 0.0f;
        if (e->n_last < sm_hold[c]) {
            continue;                      /* not enough answers yet for this sound */
        }
        for (int i = 0; i < sm_hold[c]; i++) {
            e->smoothed[c] += e->last[i][c] / sm_hold[c];
        }
    }
    for (int c = 1; c < SM_CLASSES; c++) {
        if (e->smoothed[c] > SM_THRESHOLD) {
            if (!e->cooldown[c]) {
                fired = c;
            }
            e->cooldown[c] = SM_COOLDOWN;  /* one ongoing sound = one alert */
        }
    }
    return fired;
}
