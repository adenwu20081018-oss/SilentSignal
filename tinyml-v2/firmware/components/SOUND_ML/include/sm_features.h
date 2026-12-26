#pragma once
#include <stdint.h>
#include "sm_model.h"

/* Turns 16 ms audio frames into model input. Plain C, so the same file is
 * compiled on a computer by training/test_parity.py. */

typedef struct {
    float logmel[SM_FRAMES][SM_MEL];
    float purity[SM_FRAMES];
    uint8_t peak[SM_FRAMES];
    int next;       /* ring buffer position */
    int filled;
} sm_features_t;

void sm_features_reset(sm_features_t *s);
void sm_features_push(sm_features_t *s, const int16_t pcm[SM_FRAME]);
int  sm_features_ready(const sm_features_t *s);
/* Writes SM_FRAMES * SM_FEAT int8 values, oldest frame first. */
void sm_features_read(const sm_features_t *s, int8_t *out);
