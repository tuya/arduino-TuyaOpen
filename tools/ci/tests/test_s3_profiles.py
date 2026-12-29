"""Checks for profile isolation and SDK sharing on a small synthetic checkout."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packager.s3_profiles import s3_config, share_files, verify_profile


class S3ProfileTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sdk = self.root / "platform/ESP32/tuya_open_sdk"
        self.sdk.mkdir(parents=True)
        self.board = self.root / "boards/ESP32/ESP32-S3/Kconfig"
        self.board.parent.mkdir(parents=True)
        self.board.write_text("config BOARD_CONFIG\n    select ENABLE_EXT_RAM\n")
        self.defaults = self.sdk / "sdkconfig_esp32s3_usb_jtag"
        self.defaults.write_text("CONFIG_SPIRAM=y\nCONFIG_ESP32S3_SPIRAM_SUPPORT=y\n"
                                 "# CONFIG_SPIRAM_MODE_QUAD is not set\nCONFIG_SPIRAM_MODE_OCT=y\n")

    def test_checkout_restored_on_failure(self):
        original = self.board.read_bytes(), self.defaults.read_bytes()
        with self.assertRaises(RuntimeError):
            with s3_config(self.root, "none", "usb"):
                self.assertNotIn("ENABLE_EXT_RAM", self.board.read_text())
                self.assertIn("select ENABLE_ESP32S3_USB_JTAG_ONLY", self.board.read_text())
                self.assertNotIn("CONFIG_SPIRAM=y", self.defaults.read_text())
                raise RuntimeError("interrupted build")
        self.assertEqual(original, (self.board.read_bytes(), self.defaults.read_bytes()))
        with s3_config(self.root, "qspi", "usb"):
            self.assertIn("CONFIG_SPIRAM_MODE_QUAD=y", self.defaults.read_text())
            self.assertNotIn("CONFIG_SPIRAM_MODE_OCT=y", self.defaults.read_text())
        self.assertEqual(original, (self.board.read_bytes(), self.defaults.read_bytes()))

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
