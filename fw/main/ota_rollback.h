#ifndef _OTA_ROLLBACK_H_
#define _OTA_ROLLBACK_H_

/**
 * @brief Confirm a freshly flashed OTA image after a short boot-stability window.
 *
 * Only acts when the running partition is ESP_OTA_IMG_PENDING_VERIFY. If the
 * device reboots before the confirmation task fires, the bootloader rolls back
 * to the previous image instead.
 */
void ota_rollback_init(void);

#endif
