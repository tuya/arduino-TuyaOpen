/**
 * @file scan.cpp
 * @brief Verify ownership of scan results.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include <cassert>
#include <string>
#include <cstdint>
using String            = std::string;
using WF_AP_AUTH_MODE_E = int;
enum { OPRT_OK, WAAM_OPEN, WIFI_OFF, WIFI_STA, WIFI_AP, WIFI_SCAN_FAILED = -2 };
#ifdef ARDUINO_CHIP_esp32
static struct {
    int  current = WIFI_OFF;
    bool ready   = false;
    int  getMode() { return current; }
    bool mode(int requested)
    {
        assert(current == WIFI_OFF && requested == WIFI_STA);
        if (ready)
            current = requested;
        return ready;
    }
} WiFi;
#endif
struct AP_IF_S {
    uint8_t ssid[33], bssid[6], security, channel;
    int     rssi;
};
static AP_IF_S ap;
static int     releases;
static int     status;
int            tkl_wifi_scan_ap(const char *, AP_IF_S **result, uint32_t *count)
{
    *result = &ap;
    *count  = 1;
    return status;
}
void tkl_wifi_release_ap(AP_IF_S *p)
{
    assert(p == &ap);
    ++releases;
}
#define PR_INFO(...)
#include "WiFiScan.cpp"
int main()
{
    WiFiScanClass scan{};
#ifdef ARDUINO_CHIP_esp32
    assert(scan.scanNetworks() == WIFI_SCAN_FAILED);
    WiFi.ready = true;
#endif
    assert(scan.scanNetworks() == 1);
#ifdef ARDUINO_CHIP_esp32
    assert(WiFi.current == WIFI_STA);
    WiFi.current = WIFI_AP;
#endif
    assert(scan.scanNetworks() == 1);
    assert(releases == 1);
    scan.scanDelete();
    scan.scanDelete();
    assert(releases == 2 && scan.getScanInfoByIndex(0) == nullptr);
    status = -1;
    assert(scan.scanNetworks() == WIFI_SCAN_FAILED);
    assert(scan.getScanInfoByIndex(0) == nullptr);
}
