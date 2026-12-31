"""Public configuration and packaging invariants, with no SDK checkout required."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
from ci.packager.package_arduino import write_example_guides
from ci.packager.package_platform import PackagePlatform
from sketch_version.options import SCHEMA
from sketch_version.sketch_version import read_config, sketch_version_write


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_vendor_guards_and_archive(self):
        base = self.root / "vendor"
        base.mkdir()
        header = base / "tuya_kconfig.h"
        header.write_text('#ifndef TUYA_PRODUCT_ID\n#define TUYA_PRODUCT_ID "demo_product"\n#endif\n'
                          '#ifndef PROJECT_VERSION\n#define PROJECT_VERSION "1.2.3"\n#endif\n'
                          '#define OPEN_VERSION "v1"\n')
        products = PackagePlatform.strip_app_defines(base)
        self.assertEqual(header.read_text().strip(), '#define OPEN_VERSION "v1"')
        self.assertEqual(products, {"demo_product"})

        def verify():
            path = self.root / "test.tar.bz2"
            with tarfile.open(path, "w:bz2") as tar:
                tar.add(base, arcname="vendor")
            PackagePlatform.verify_vendor_archive(path, products)

        verify()
        for name, content in (("flags.txt", b"-DPROJECT_VERSION=1"), ("other.h", b"# define TUYA_PRODUCT_ID X"),
                              ("lib.a", b"abc\0demo_product\0")):
            bad = base / name
            bad.write_bytes(content)
            with self.assertRaises(ValueError):
                verify()
            bad.unlink()

    def test_option_tabs_and_schema(self):
        target = self.root / "tools"
        (target / "sketch_version").mkdir(parents=True)
        for name in ["appConfig.schema.json", "sketch_version/options.py"]:
            shutil.copyfile(TOOLS / name, target / name)
        examples = self.root / "libraries/Peripherals/examples"
        for name in ("BoardCheck", "T5AI_Expansion"):
            (examples / name).mkdir(parents=True)
            (examples / name / (name + ".ino")).touch()
        write_example_guides(self.root)
        board = (examples / "BoardCheck/TuyaOptions.h").read_text()
        expansion = (examples / "T5AI_Expansion/TuyaOptions.h").read_text()
        self.assertNotIn("hardware.display", board)
        self.assertIn("PSRAM", board)
        for panel in SCHEMA["properties"]["hardware"]["properties"]["display"]["enum"]:
            self.assertIn(panel, expansion)
        self.assertNotIn("BOT_UI", expansion)

    def test_storage_is_not_an_application_macro(self):
        config = self.root / "appConfig.json"
        for key in ("FlashSize", "PSRAM", "storage"):
            config.write_text(json.dumps({key: 8}))
            with self.assertRaisesRegex(ValueError, "Tools menu"):
                read_config(config)

    def test_summary_hides_pid(self):
        config = self.root / "appConfig.json"
        config.write_text('{"TUYA_PRODUCT_ID":"private_test_pid","hardware":{"display":"ssd1306","camera":false},'
                          '"defines":{"TUYA_AI_UI":"BOT_UI_USER"}}')
        with self.assertLogs(level="INFO") as logs:
            self.assertTrue(sketch_version_write(config, self.root / "out", "T5", self.root, "TUYA_T5AI_BOARD"))
        summary = " ".join(logs.output)
        self.assertIn("ssd1306", summary)
        self.assertIn("BOT_UI_USER", summary)
        self.assertNotIn("private_test_pid", summary)

    @unittest.skipUnless(shutil.which("gcc"), "host C compiler required")
    def test_s3_header_must_match_menu(self):
        (self.root / "sdkconfig.h").write_text(
            "#define CONFIG_IDF_TARGET_ESP32S3 1\n#define CONFIG_SPIRAM 1\n#define CONFIG_SPIRAM_MODE_OCT 1\n"
            '#define CONFIG_ESP_CONSOLE_UART 1\n#define CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG 1\n#define CONFIG_ESPTOOLPY_FLASHSIZE_16MB 1\n')
        header = TOOLS.parent / "variants/esp_common/flash.h"
        for ram, console, ok in (("opi", "uart", True), ("qspi", "uart", False), ("none", "uart", False),
                                 ("opi", "usb", True), ("opi", "invalid", False)):
            result = subprocess.run(["gcc", "-E", "-dM", "-x", "c", "-I", str(self.root), "-DTUYA_FLASH_MB=8",
                                     "-DARDUINO_CHIP_esp32s3", "-DTUYA_PSRAM_" + ram, "-DTUYA_CONSOLE_" + console,
                                     str(header)], capture_output=True, text=True)
            self.assertEqual(result.returncode == 0, ok, result.stderr)
            if ok:
                self.assertIn('CONFIG_ESPTOOLPY_FLASHSIZE "8MB"', result.stdout)
                self.assertNotIn("CONFIG_ESPTOOLPY_FLASHSIZE_16MB", result.stdout)
