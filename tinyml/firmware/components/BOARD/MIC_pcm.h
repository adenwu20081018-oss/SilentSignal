#pragma once
#include <stdint.h>
/* 256 samples from the last MIC_ReadFrame(), or NULL if the frame was incomplete. */
const int16_t *MIC_LastPcm(void);
