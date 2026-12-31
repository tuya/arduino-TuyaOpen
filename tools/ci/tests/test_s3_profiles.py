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
        self.board = self.root / "boards/ESP32/ESP32S3_BREAD_COMPACT_WIFI/Kconfig"
        self.board.parent.mkdir(parents=True)
        self.board.write_text("config BOARD_CONFIG\n    select ENABLE_EXT_RAM\n")
        self.defaults = self.sdk / "sdkconfig_esp32s3_uart"
        self.defaults.write_text("CONFIG_SPIRAM=y\nCONFIG_ESP32S3_SPIRAM_SUPPORT=y\n"
                                 "# CONFIG_SPIRAM_MODE_QUAD is not set\nCONFIG_SPIRAM_MODE_OCT=y\n")
        self.base = self.sdk / "sdkconfig_esp32s3"
        self.base.write_text("original\n")

    def test_switching_buses_invalidates_header_and_restores_checkout(self):
        header = self.sdk / "build/config/sdkconfig.h"
        header.parent.mkdir(parents=True)
        files = (self.defaults, self.base, self.board)
        original = [p.read_bytes() for p in files]
        for ram in ("none", "opi", "qspi"):
            header.write_text("stale IDF defaults")
            with self.subTest(ram=ram), s3_config(self.root, ram):
                self.assertFalse(header.exists())
                self.assertEqual(self.base.read_bytes(), self.defaults.read_bytes())
                self.assertEqual("select ENABLE_EXT_RAM" in self.board.read_text(), ram != "none")
                self.assertEqual("CONFIG_SPIRAM=y" in self.base.read_text(), ram != "none")
                self.assertEqual("CONFIG_SPIRAM_MODE_QUAD=y" in self.base.read_text(), ram == "qspi")
            self.assertEqual(original, [p.read_bytes() for p in files])

    def test_checkout_restored_on_failure(self):
        files = (self.defaults, self.base, self.board)
        original = [p.read_bytes() for p in files]
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with s3_config(self.root, "none"):
                raise RuntimeError("interrupted")
        self.assertEqual(original, [p.read_bytes() for p in files])
        with self.assertRaises(ValueError), s3_config(self.root, "other"):
            self.fail("unknown profile")

    def test_mixed_headers_rejected(self):
        idf = self.sdk / "build/config/sdkconfig.h"
        tuya = self.sdk / "tuyaos_adapter/include/tuya_kconfig.h"
        for f in (idf, tuya):
            f.parent.mkdir(parents=True)
        uart = "#define CONFIG_ESP_CONSOLE_UART 1\n"
        idf.write_text(uart + "#define CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG 1\n")
        tuya.write_text("")
        verify_profile(self.root, "none")
        with self.assertRaises(ValueError):
            verify_profile(self.root, "opi")
        for key in ("ENABLE_EXT_RAM", "ENABLE_ESP32S3_USB_JTAG_ONLY"):
            tuya.write_text(f"#define {key} 1\n")
            with self.assertRaises(ValueError):
                verify_profile(self.root, "none")
        tuya.write_text("")
        idf.write_text(uart)
        with self.assertRaisesRegex(ValueError, "SECONDARY_USB"):
            verify_profile(self.root, "none")

    def test_share_only_identical_files(self):
        profiles = ["opi", "qspi"]
        for ram in profiles:
            root = self.root / ram
            for path in ("src", "libs", "flags", "tuyaopen-core"):
                (root / path).mkdir(parents=True)
            (root / "src/common.h").write_text("same")
            (root / "tuyaopen-core/config.h").write_text(ram)
            (root / "libs/unique.a").write_text(ram)
            (root / "libs/common.a").write_text("same")
            (root / "flags/include_tuya_open.txt").write_text("-iwithprefixbefore src/common\n")
        share_files(self.root, profiles)
        self.assertEqual((self.root / "shared/libs/common.a").read_text(), "same")
        for ram in profiles:
            root = self.root / ram
            self.assertEqual((root / "libs/unique.a").read_text(), ram)
            self.assertEqual((root / "tuyaopen-core/config.h").read_text(), ram)
            self.assertFalse((root / "libs/common.a").exists())
            self.assertEqual((root / "../shared/src/common.h").read_text(), "same")
            self.assertIn("../shared/src/", (root / "flags/include_tuya_open.txt").read_text())

    def test_shared_driver_includes_relocate_directory_and_children_only(self):
        for mode in ("opi", "qspi"):
            root = self.root / mode
            folder = root / "boards/ESP32/common"
            folder.mkdir(parents=True)
            (folder / "driver.h").write_text("header")
            (root / "flags").mkdir()
            (root / "flags/include_tuya_open.txt").write_text(
                "-iwithprefixbefore boards/ESP32/common\n-iwithprefixbefore boards/ESP32/common/button\n"
                "-iwithprefixbefore boards/ESP32/common_other\n")
        share_files(self.root, ["opi", "qspi"])
        self.assertEqual((self.root / "opi/flags/include_tuya_open.txt").read_text(),
                         "-iwithprefixbefore ../shared/boards/ESP32/common\n"
                         "-iwithprefixbefore ../shared/boards/ESP32/common/button\n"
                         "-iwithprefixbefore boards/ESP32/common_other\n")

    def test_shared_headers_keep_ai_additions_private(self):
        profiles = ["none", "qspi", "opi"]
        for name in profiles:
            root = self.root / name
            for folder in ("src", "tuyaopen-core", "flags"):
                (root / folder).mkdir(parents=True)
            (root / "src/example.h").write_text("common")
            (root / "tuyaopen-core/input.h").write_text("pcm" if name == "opi" else "default")
            (root / "flags/include_tuya_open.txt").write_text(
                "-iwithprefixbefore src/api\n-iwithprefixbefore tuyaopen-core/api\n")
        share_files(self.root, profiles)
        pcm = self.root / "opi"
        flags = (pcm / "flags/include_tuya_open.txt").read_text()
        self.assertIn("../shared/src/api", flags)
        self.assertIn("-iwithprefixbefore tuyaopen-core/api", flags)
        self.assertEqual((pcm / "tuyaopen-core/input.h").read_text(), "pcm")
        self.assertEqual((self.root / "shared/tuyaopen-core/input.h").read_text(), "default")
