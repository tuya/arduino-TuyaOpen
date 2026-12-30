"""Checks for profile isolation and SDK sharing on a small synthetic checkout."""

import sys
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packager.s3_profiles import s3_config, share_files, verify_profile, verify_usb_uart


class S3ProfileTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sdk = self.root / "platform/ESP32/tuya_open_sdk"
        self.sdk.mkdir(parents=True)
        self.uart = self.sdk / "tuyaos_adapter/src/drivers/tkl_uart.c"
        self.uart.parent.mkdir(parents=True)
        self.uart.write_text("""
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
enum { ESP_OK, OPRT_COM_ERROR };
static int attempts, usb_serial_jtag_config;
static bool installed, failed;
static bool usb_serial_jtag_is_driver_installed(void) { return installed; }
static int usb_serial_jtag_driver_install(int *config) {
    assert(!installed);
    attempts++;
    installed = !failed;
    return failed;
}
static int start(bool fail_task) {
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb_serial_jtag_config));
    void *read_data = malloc(8);
    if (fail_task) {
        ESP_LOGI(DBG_TAG, "%s: xTaskCreate failed", __func__);
        return OPRT_COM_ERROR;
    }
    free(read_data);
    return ESP_OK;
}
int main(void) {
    failed = true;
    assert(start(false) == OPRT_COM_ERROR);
    failed = false;
    assert(start(true) == OPRT_COM_ERROR);
    assert(start(false) == ESP_OK && start(false) == ESP_OK);
    assert(attempts == 2);
}
""")
        self.board = self.root / "boards/ESP32/ESP32-S3/Kconfig"
        self.board.parent.mkdir(parents=True)
        self.board.write_text("config BOARD_CONFIG\n    select ENABLE_EXT_RAM\n")
        self.defaults = self.sdk / "sdkconfig_esp32s3_usb_jtag"
        self.defaults.write_text("CONFIG_SPIRAM=y\nCONFIG_ESP32S3_SPIRAM_SUPPORT=y\n"
                                 "# CONFIG_SPIRAM_MODE_QUAD is not set\nCONFIG_SPIRAM_MODE_OCT=y\n")
        self.base = self.sdk / "sdkconfig_esp32s3"
        self.base.write_text("original\n")

    def test_none_usb_to_chat_invalidates_idf_header_and_restores_defaults(self):
        header = self.sdk / "build/config/sdkconfig.h"
        header.parent.mkdir(parents=True)
        with s3_config(self.root, "none", "usb"):
            self.assertEqual(self.base.read_bytes(), self.defaults.read_bytes())
            self.assertNotIn("CONFIG_SPIRAM=y", self.base.read_text())
            header.write_text("/* CONFIG_SPIRAM not set */")
        with s3_config(self.root, "opi", "uart"):
            self.assertFalse(header.exists())
            self.assertEqual(self.base.read_text(), "original\n")

    @unittest.skipUnless(shutil.which("cc"), "host C compiler required")
    def test_usb_serial_reuses_driver_and_can_retry_after_failure(self):
        original = self.uart.read_bytes()
        for ram in ("opi", "qspi", "none"):
            with self.subTest(ram=ram), s3_config(self.root, ram, "usb"):
                binary = self.root / "usb-test"
                subprocess.run(["cc", "-DESP_LOGI(...)=", str(self.uart), "-o", binary], check=True)
                subprocess.run([binary], check=True)
            self.assertEqual(self.uart.read_bytes(), original)
        with s3_config(self.root, "opi", "uart"):
            self.assertEqual(self.uart.read_bytes(), original)

    def test_checkout_restored_on_failure(self):
        uart = self.uart.read_bytes()
        original = self.board.read_bytes(), self.defaults.read_bytes()
        with self.assertRaises(RuntimeError):
            with s3_config(self.root, "none", "usb"):
                self.assertNotIn("ENABLE_EXT_RAM", self.board.read_text())
                self.assertIn("select ENABLE_ESP32S3_USB_JTAG_ONLY", self.board.read_text())
                self.assertNotIn("CONFIG_SPIRAM=y", self.defaults.read_text())
                raise RuntimeError("interrupted build")
        self.assertEqual(original, (self.board.read_bytes(), self.defaults.read_bytes()))
        self.assertEqual(self.uart.read_bytes(), uart)
        with s3_config(self.root, "qspi", "usb"):
            self.assertIn("CONFIG_SPIRAM_MODE_QUAD=y", self.defaults.read_text())
            self.assertNotIn("CONFIG_SPIRAM_MODE_OCT=y", self.defaults.read_text())
        self.assertEqual(original, (self.board.read_bytes(), self.defaults.read_bytes()))

    @patch("subprocess.check_output")
    def test_usb_guard_must_come_from_uart_object(self, nm):
        nm.return_value = ("lib:tkl_uart.c.obj: U usb_serial_jtag_driver_install\n"
                           "lib:other.c.obj: U usb_serial_jtag_is_driver_installed\n")
        with self.assertRaises(ValueError):
            verify_usb_uart("test.a")
        nm.return_value += "lib:tkl_uart.c.obj: U usb_serial_jtag_is_driver_installed\n"
        verify_usb_uart("test.a")

    def test_mixed_headers_rejected(self):
        idf = self.sdk / "build/config/sdkconfig.h"
        tuya = self.sdk / "tuyaos_adapter/include/tuya_kconfig.h"
        for f in (idf, tuya):
            f.parent.mkdir(parents=True)
        idf.write_text("#define CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG 1\n")
        tuya.write_text("#define ENABLE_ESP32S3_USB_JTAG_ONLY 1\n")
        verify_profile(self.root, "none", "usb")
        with self.assertRaises(ValueError):
            verify_profile(self.root, "opi", "usb")
        tuya.write_text("#define ENABLE_EXT_RAM 1\n")
        with self.assertRaises(ValueError):
            verify_profile(self.root, "none", "usb")

    def test_share_only_identical_files(self):
        profiles = [("opi", "uart"), ("qspi", "usb")]
        for ram, console in profiles:
            root = self.root / ram / console
            for path in ("src", "libs", "flags", "tuyaopen-core"):
                (root / path).mkdir(parents=True)
            (root / "src/common.h").write_text("same")
            (root / "tuyaopen-core/config.h").write_text(ram)
            (root / "libs/unique.a").write_text(ram)
            (root / "libs/common.a").write_text("same")
            (root / "flags/include_tuya_open.txt").write_text("-iwithprefixbefore src/common\n")
        share_files(self.root, profiles)
        self.assertEqual((self.root / "shared/libs/common.a").read_text(), "same")
        for ram, console in profiles:
            root = self.root / ram / console
            self.assertEqual((root / "libs/unique.a").read_text(), ram)
            self.assertEqual((root / "tuyaopen-core/config.h").read_text(), ram)
            self.assertFalse((root / "libs/common.a").exists())
            self.assertEqual((root / "../../shared/src/common.h").read_text(), "same")
            self.assertIn("../../shared/src/", (root / "flags/include_tuya_open.txt").read_text())

    def test_shared_headers_keep_ai_additions_private(self):
        profiles = [("none", "uart"), ("qspi", "uart"), ("opi", "uart")]
        for name, console in profiles:
            root = self.root / name / console
            for folder in ("src", "tuyaopen-core", "flags"):
                (root / folder).mkdir(parents=True)
            (root / "src/example.h").write_text("common")
            (root / "tuyaopen-core/input.h").write_text("pcm" if name == "opi" else "default")
            (root / "flags/include_tuya_open.txt").write_text(
                "-iwithprefixbefore src/api\n-iwithprefixbefore tuyaopen-core/api\n")
        share_files(self.root, profiles)
        pcm = self.root / "opi/uart"
        flags = (pcm / "flags/include_tuya_open.txt").read_text()
        self.assertIn("../../shared/src/api", flags)
        self.assertIn("-iwithprefixbefore tuyaopen-core/api", flags)
        self.assertEqual((pcm / "tuyaopen-core/input.h").read_text(), "pcm")
        self.assertEqual((self.root / "shared/tuyaopen-core/input.h").read_text(), "default")
