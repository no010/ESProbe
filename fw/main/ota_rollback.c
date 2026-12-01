/**
 * @file ota_rollback.c
 * @brief OTA image confirmation for CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE.
 */
#include "sdkconfig.h"

#include "main/ota_rollback.h"

#include "esp_err.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "OTA_ROLLBACK";

#ifdef CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE

// Short enough to keep the first-boot power-loss window small, long enough to
// catch crashes in early initialization.
#define OTA_CONFIRM_DELAY_MS 10000

static void ota_confirm_task(void *arg)
{
    (void)arg;
    vTaskDelay(pdMS_TO_TICKS(OTA_CONFIRM_DELAY_MS));

    esp_err_t err = esp_ota_mark_app_valid_cancel_rollback();
    if (err == ESP_OK)
        ESP_LOGI(TAG, "OTA image confirmed after %d ms", OTA_CONFIRM_DELAY_MS);
    else
        ESP_LOGE(TAG, "Failed to confirm OTA image: %s", esp_err_to_name(err));

    vTaskDelete(NULL);
}

#endif

void ota_rollback_init(void)
{
#ifdef CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE
    const esp_partition_t *running = esp_ota_get_running_partition();
    esp_ota_img_states_t state;

    if (running == NULL ||
        esp_ota_get_state_partition(running, &state) != ESP_OK ||
        state != ESP_OTA_IMG_PENDING_VERIFY) {
        return;
    }

    ESP_LOGI(TAG, "OTA image pending verification; confirming in %d ms",
             OTA_CONFIRM_DELAY_MS);
    if (xTaskCreate(ota_confirm_task, "ota_confirm", 3072, NULL, 5, NULL) != pdPASS)
        ESP_LOGE(TAG, "Failed to create OTA confirm task");
#endif
}
