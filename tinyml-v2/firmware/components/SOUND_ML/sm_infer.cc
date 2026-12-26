/* Runs the INT8 model with TensorFlow Lite Micro (ESP-NN speeds it up on the S3). */
#include "sm_infer.h"
#include <string.h>
#include "esp_log.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
/* This header has moved between library versions. */
#if __has_include("tensorflow/lite/micro/schema/schema_generated.h")
#include "tensorflow/lite/micro/schema/schema_generated.h"
#elif __has_include("tensorflow/compiler/mlir/lite/schema/schema_generated.h")
#include "tensorflow/compiler/mlir/lite/schema/schema_generated.h"
#else
#include "tensorflow/lite/schema/schema_generated.h"
#endif

static const char *TAG = "SOUND_ML";
/* Working memory. In fast internal RAM; the log line at start-up prints how much is really used. */
static constexpr size_t kArenaBytes = 24 * 1024;
alignas(16) static uint8_t s_arena[kArenaBytes];
static tflite::MicroInterpreter *s_interp;

extern "C" bool sm_infer_init(void)
{
    const tflite::Model *model = tflite::GetModel(sm_model_data);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        ESP_LOGE(TAG, "model file version does not match the library");
        return false;
    }
    static tflite::MicroMutableOpResolver<7> ops;
    ops.AddConv2D();
    ops.AddDepthwiseConv2D();
    ops.AddMaxPool2D();
    ops.AddAveragePool2D();
    ops.AddConcatenation();
    ops.AddFullyConnected();
    ops.AddSoftmax();
    static tflite::MicroInterpreter interp(model, ops, s_arena, kArenaBytes);
    if (interp.AllocateTensors() != kTfLiteOk || interp.input(0)->bytes != SM_FRAMES * SM_FEAT) {
        ESP_LOGE(TAG, "could not set up the model");
        return false;
    }
    s_interp = &interp;
    ESP_LOGI(TAG, "model %u bytes, working memory %u of %u bytes",
             (unsigned)SM_MODEL_BYTES, (unsigned)interp.arena_used_bytes(), (unsigned)kArenaBytes);
    return true;
}

extern "C" size_t sm_infer_arena_used(void)
{
    return s_interp ? s_interp->arena_used_bytes() : 0;
}

extern "C" bool sm_infer(const int8_t *input, float probs[SM_CLASSES])
{
    if (!s_interp) {
        return false;
    }
    memcpy(s_interp->input(0)->data.int8, input, SM_FRAMES * SM_FEAT);
    if (s_interp->Invoke() != kTfLiteOk) {
        return false;
    }
    for (int c = 0; c < SM_CLASSES; c++) {
        probs[c] = (s_interp->output(0)->data.int8[c] - SM_OUT_ZERO) * SM_OUT_SCALE;
    }
    return true;
}
