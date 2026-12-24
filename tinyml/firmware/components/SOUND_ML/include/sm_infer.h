#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "sm_model.h"

#ifdef __cplusplus
extern "C" {
#endif
bool sm_infer_init(void);
bool sm_infer(const int8_t *input, float probs[SM_CLASSES]);
size_t sm_infer_arena_used(void);
#ifdef __cplusplus
}
#endif
