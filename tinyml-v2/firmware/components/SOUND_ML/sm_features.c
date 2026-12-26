#include "sm_features.h"
#include <math.h>
#include <string.h>

#define PI_F 3.14159265358979f

static float s_window[SM_FRAME], s_cos[SM_FRAME / 2], s_sin[SM_FRAME / 2];
static float s_re[SM_FRAME], s_im[SM_FRAME];
static int s_tables_ready;

static void make_tables(void)
{
    for (int i = 0; i < SM_FRAME; i++) {
        s_window[i] = 0.5f * (1.0f - cosf(2.0f * PI_F * i / (SM_FRAME - 1)));
    }
    for (int i = 0; i < SM_FRAME / 2; i++) {
        s_cos[i] = cosf(-2.0f * PI_F * i / SM_FRAME);
        s_sin[i] = sinf(-2.0f * PI_F * i / SM_FRAME);
    }
    s_tables_ready = 1;
}

/* Radix-2 FFT, same algorithm as the one in MIC.c but with stored sines. */
static void fft(void)
{
    for (int i = 1, j = 0; i < SM_FRAME; i++) {
        int bit = SM_FRAME >> 1;
        for (; j & bit; bit >>= 1) {
            j ^= bit;
        }
        j ^= bit;
        if (i < j) {
            float t = s_re[i]; s_re[i] = s_re[j]; s_re[j] = t;
            t = s_im[i]; s_im[i] = s_im[j]; s_im[j] = t;
        }
    }
    for (int len = 2; len <= SM_FRAME; len <<= 1) {
        int step = SM_FRAME / len;
        for (int i = 0; i < SM_FRAME; i += len) {
            for (int k = 0; k < len / 2; k++) {
                float wr = s_cos[k * step], wi = s_sin[k * step];
                int u = i + k, v = u + len / 2;
                float tr = wr * s_re[v] - wi * s_im[v];
                float ti = wr * s_im[v] + wi * s_re[v];
                s_re[v] = s_re[u] - tr; s_im[v] = s_im[u] - ti;
                s_re[u] += tr;          s_im[u] += ti;
            }
        }
    }
}

void sm_features_reset(sm_features_t *s)
{
    memset(s, 0, sizeof(*s));
}

int sm_features_ready(const sm_features_t *s)
{
    return s->filled >= SM_FRAMES;
}

void sm_features_push(sm_features_t *s, const int16_t pcm[SM_FRAME])
{
    float mean = 0.0f, total = 0.0f;
    const float *w = sm_mel_weight;
    int best = SM_TONE_FIRST, mid;

    if (!s_tables_ready) {
        make_tables();
    }
    for (int i = 0; i < SM_FRAME; i++) {
        mean += pcm[i] / 32768.0f;
    }
    mean /= SM_FRAME;
    for (int i = 0; i < SM_FRAME; i++) {
        s_re[i] = (pcm[i] / 32768.0f - mean) * s_window[i];
        s_im[i] = 0.0f;
    }
    fft();
    for (int k = 0; k < SM_BINS; k++) {
        s_re[k] = (s_re[k] * s_re[k] + s_im[k] * s_im[k]) / SM_FRAME;
    }

    for (int b = 0; b < SM_MEL; b++) {
        float e = 0.0f;
        for (int k = 0; k < sm_mel_count[b]; k++) {
            e += *w++ * s_re[sm_mel_first[b] + k];
        }
        s->logmel[s->next][b] = logf(e + SM_LOG_EPS);
    }

    for (int k = SM_TONE_FIRST; k < SM_BINS; k++) {
        total += s_re[k] + 1e-9f;
        if (s_re[k] > s_re[best]) {
            best = k;
        }
    }
    mid = best;
    if (mid < SM_TONE_FIRST + 1) {
        mid = SM_TONE_FIRST + 1;
    }
    if (mid > SM_BINS - 2) {
        mid = SM_BINS - 2;
    }
    s->purity[s->next] = (s_re[mid - 1] + s_re[mid] + s_re[mid + 1] + 3e-9f) / total;
    s->peak[s->next] = (uint8_t)best;

    s->next = (s->next + 1) % SM_FRAMES;
    if (s->filled < SM_FRAMES) {
        s->filled++;
    }
}

static int8_t to_int8(float v)
{
    int q = (int)floorf(v / SM_IN_SCALE + 0.5f) + SM_IN_ZERO;
    return (int8_t)(q < -128 ? -128 : q > 127 ? 127 : q);
}

void sm_features_read(const sm_features_t *s, int8_t *out)
{
    float mean = 0.0f;

    for (int t = 0; t < SM_FRAMES; t++) {
        for (int b = 0; b < SM_MEL; b++) {
            mean += s->logmel[t][b];
        }
    }
    mean /= SM_FRAMES * SM_MEL;

    for (int t = 0; t < SM_FRAMES; t++) {
        int i = (s->next + t) % SM_FRAMES;
        float steady = 0.0f;
        for (int b = 0; b < SM_MEL; b++) {
            *out++ = to_int8((s->logmel[i][b] - mean) / SM_MEL_SCALE);
        }
        if (t >= 3) {
            int j = (s->next + t - 3) % SM_FRAMES;
            int d = (int)s->peak[i] - (int)s->peak[j];
            if (d >= -1 && d <= 1) {
                steady = fminf(s->purity[i], s->purity[j]);
            }
        }
        *out++ = to_int8(2.0f * s->purity[i]);
        *out++ = to_int8(2.0f * steady);
    }
}
