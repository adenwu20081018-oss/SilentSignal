#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "sm_features.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Decision logic around the model. Knows nothing about ESP-IDF; the model
 * itself is passed in as a function, so this runs on a computer too. */

typedef bool (*sm_model_fn)(const int8_t *input, float probs[SM_CLASSES]);

typedef struct {
    sm_features_t features;
    sm_model_fn model;
    bool hybrid;                 /* true: only run the model after a loud frame */
    uint16_t noise;
    uint8_t warmup;
    int frames_since_loud;
    int frames_to_next_run;
    int cooldown[SM_CLASSES];
    float last[SM_HISTORY][SM_CLASSES];
    uint8_t n_last;
    float smoothed[SM_CLASSES];  /* most recent averaged result, for logging */
    uint32_t runs, skipped;
} sm_engine_t;

void sm_engine_init(sm_engine_t *e, sm_model_fn model, bool hybrid);

/* Feed one 16 ms frame. Returns a sound number (SM_KNOCK, SM_PHONE...) when it should
 * fire, otherwise SM_OTHER. */
int sm_engine_push(sm_engine_t *e, const int16_t pcm[SM_FRAME]);

#ifdef __cplusplus
}
#endif
