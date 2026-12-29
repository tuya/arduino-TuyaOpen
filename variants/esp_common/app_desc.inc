// Override ESP-IDF's weak descriptor from the vendor build. The version in
// the OTA image must match the version passed to TuyaIoT.begin().
#include "esp_app_desc.h"
#include "esp_idf_version.h"
#include "sdkconfig.h"

#define ESP_STRING_IMPL(value) #value
#define ESP_STRING(value)      ESP_STRING_IMPL(value)

_Static_assert(sizeof(PROJECT_VERSION) <= sizeof(((esp_app_desc_t *)0)->version), "Version too long");
const esp_app_desc_t esp_app_desc __attribute__((section(".rodata_desc"))) = {
    .magic_word = ESP_APP_DESC_MAGIC_WORD,
#ifdef CONFIG_BOOTLOADER_APP_SECURE_VERSION
    .secure_version = CONFIG_BOOTLOADER_APP_SECURE_VERSION,
#endif
    .version      = PROJECT_VERSION,
    .project_name = BOARD_NAME,
#ifdef CONFIG_APP_COMPILE_TIME_DATE
    .time = __TIME__,
    .date = __DATE__,
#endif
    .idf_ver = "v" ESP_STRING(ESP_IDF_VERSION_MAJOR) "." ESP_STRING(ESP_IDF_VERSION_MINOR) "." ESP_STRING(
        ESP_IDF_VERSION_PATCH),
    .min_efuse_blk_rev_full = CONFIG_ESP_EFUSE_BLOCK_REV_MIN_FULL,
    .max_efuse_blk_rev_full = CONFIG_ESP_EFUSE_BLOCK_REV_MAX_FULL,
    .mmu_page_size          = 31 - __builtin_clz(CONFIG_MMU_PAGE_SIZE),
};
