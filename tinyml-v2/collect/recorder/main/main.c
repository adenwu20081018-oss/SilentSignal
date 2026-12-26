/* SilentSignal recorder: streams the INMP441 to the computer over the normal USB
 * cable. Flash this temporarily to collect training sounds, then flash the real
 * firmware again. Computer side: collect/record_serial.py
 *
 * Packet: "SMPL" | uint32 number | 256 x int16 samples | uint16 checksum (sum of sample bytes) */
#include <string.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <driver/uart.h>
#include <esp_log.h>
#include "LED.h"
#include "OLED.h"
#include "MIC.h"
#include "MIC_pcm.h"

#define BAUD 921600

typedef struct __attribute__((packed)) {
    char magic[4];
    uint32_t number;
    int16_t pcm[256];
    uint16_t sum;
} packet_t;

static void stream_task(void *arg)
{
    static packet_t pkt = { .magic = { 'S', 'M', 'P', 'L' } };
    mic_frame_t frame;

    (void)arg;
    while (1) {
        if (MIC_ReadFrame(&frame) != ESP_OK || !MIC_LastPcm()) {
            continue;
        }
        memcpy(pkt.pcm, MIC_LastPcm(), sizeof(pkt.pcm));
        pkt.sum = 0;
        for (size_t i = 0; i < sizeof(pkt.pcm); i++) {
            pkt.sum += ((const uint8_t *)pkt.pcm)[i];
        }
        uart_write_bytes(UART_NUM_0, &pkt, sizeof(pkt));
        pkt.number++;
    }
}

void app_main(void)
{
    OLED_Init();
    OLED_Clear();
    OLED_ShowLine16(0, "RECORDER");
    if (MIC_Init() != ESP_OK) {
        OLED_ShowLine16(2, "MIC INIT FAIL");
        return;
    }
    OLED_ShowLine16(2, "STREAMING USB");
    esp_log_level_set("*", ESP_LOG_NONE);        /* log text would corrupt the audio */
    vTaskDelay(pdMS_TO_TICKS(200));
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 1024, 16384, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_set_baudrate(UART_NUM_0, BAUD));
    xTaskCreatePinnedToCore(stream_task, "stream", 4096, NULL, 5, NULL, 1);
}
