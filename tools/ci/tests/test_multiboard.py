import copy
import json
import re
import shlex
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
CI = ROOT / "tools/ci"
sys.path.insert(0, str(CI))
sys.path.insert(0, str(ROOT))

from compile_matrix import compile_matrix
from generate_index_json import generate_index
from packager.package_platform import PackagePlatform
from tools.ci.tests.test_index_guards import base_index
from tools.packager.packager_esp32 import app_limit, flash_profile, verify_image
from tools.sketch_version import sketch_version_parse, sketch_version_write
from validate_index import validate_index_data


class BoardMatrixTest(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((CI / "package-config.json").read_text())
        self.boards = (ROOT / "boards.txt").read_text()
        self.rows = dict(line.split("=", 1) for line in self.boards.splitlines()
                         if line and not line.startswith("#"))

    def test_c6_pwm_does_not_reassign_flash_or_renumber_channels(self):
        port = ROOT / "variants/esp_common/esp32c6.inc"
        pins = re.search(r"pwmPins\[\]\s*=\s*\{([^}]+)\}", port.read_text()).group(1)
        self.assertEqual([int(n) for n in pins.split(",")], [18, 19, 22, 23])

    def test_compilers_variants_and_layouts(self):
        for key, config in self.config["platforms"].items():
            if not key.startswith("esp32"):
                continue
            self.assertTrue(config["enabled"])
            self.assertEqual(config["chip"], key)
            self.assertRegex(config["sourceCommit"], r"^[0-9a-f]{40}$")
            sdk_config = (CI / "config" / key / "app_default.config").read_text()
            if key == "esp32s3":
                self.assertEqual(config["buildApp"], "apps/tuya.ai/your_chat_bot")
                self.assertIn("CONFIG_BOARD_CHOICE_BREAD_COMPACT_WIFI=y", sdk_config)
                self.assertNotIn("TUYA_PRODUCT_ID", sdk_config)
                self.assertNotIn("PROJECT_VERSION", sdk_config)
            elif key != "esp32":
                self.assertIn("CONFIG_BOARD_CHOICE_ESP32_" + key[5:].upper() + "=y", sdk_config)
            for board in [key, *config["fixedBoards"]]:
                with self.subTest(board=board):
                    self.assertEqual(self.rows[board + ".build.chip"], key)
                    variant = self.rows[board + ".build.variant"]
                    self.assertTrue((ROOT / "variants" / variant / "pins_arduino.h").is_file())
                    prefix = "riscv32-esp-elf" if key.startswith("esp32c") else "xtensa-" + key + "-elf"
                    self.assertIn(prefix, self.rows[board + ".compiler.cmd.cpp"])
                    self.assertIn(config["toolName"], self.rows[board + ".vendor.path"])
                    self.assertEqual(self.rows[board + ".upload.tool"], "tyutool_esp")
                    if board == key and len(config["flashSizes"]) > 1:
                        sizes = re.findall(rf"^{board}\.menu\.FlashSize\.\w+\.build\.flash_mb=(\d+)$",
                                           self.boards, re.M)
                        self.assertEqual(list(map(int, sizes)), config["flashSizes"])
                    else:
                        fixed = config["fixedBoards"].get(board, config["flashSizes"][0])
                        self.assertEqual(int(self.rows[board + ".build.flash_mb"]), fixed)
                        self.assertIn(fixed, config["flashSizes"])

    def test_paths_with_spaces_stay_in_one_argument(self):
        # Substitute paths before splitting, as the CLI does for recipe arguments.
        platform = (ROOT / "platform.txt").read_text().splitlines()
        for row in [*platform, *self.boards.splitlines()]:
            if "=" not in row:
                continue
            key, value = row.split("=", 1)
            if not (key.startswith("recipe.") or ".compiler.includes" in key
                    or (".compiler.flags." in key and not key.endswith(".ld"))
                    or key.endswith(".appBuild.flags")):
                continue
            value = re.sub(r"\{(?:[^{}]+\.path|source_file|object_file|archive_file_path|sketch_path)\}",
                           "/Root With Spaces/leaf", value)
            for arg in shlex.split(value):
                if "/Root" in arg:
                    self.assertIn("/Root With Spaces/leaf", arg, key)

    def test_release_matrix(self):
        jobs = compile_matrix()["include"]
        self.assertEqual([j["board"] for j in jobs], re.findall(r"^(\w+)\.name=", self.boards, re.M))
        for job in jobs:
            for sketch in job["sketches"].split(";"):
                self.assertTrue((ROOT / sketch).is_file(), sketch)
        c3 = next(j for j in jobs if j["board"] == "esp32c3")
        self.assertEqual(c3["extra_options"], "FlashSize=8M;FlashSize=16M")
        self.assertIn("WiFiScan.ino", c3["sketches"])
        self.assertIn("ble_server.ino", c3["sketches"])
        c2 = next(j for j in jobs if j["board"] == "esp32c2")
        self.assertNotIn("ble_server.ino", c2["sketches"])
        self.assertIn("WiFiScan.ino", c2["sketches"])

    def test_s3_options_and_upload_defaults(self):
        jobs = {job["board"]: job for job in compile_matrix()["include"]}
        extra = jobs["esp32s3"]["extra_options"].split(";")
        self.assertEqual(len(set(extra)), 17)
        self.assertIn("FlashSize=4M,PSRAM=none,USBMode=usb", extra)
        for board in jobs:
            if self.rows[board + ".build.chip"].startswith("esp32"):
                self.assertLess(self.boards.index(board + ".menu.UploadMode.app="),
                                self.boards.index(board + ".menu.UploadMode.full="))
        s3 = self.config["platforms"]["esp32s3"]
        for board in s3["fixedBoards"]:
            self.assertEqual(self.rows[board + ".build.psram"], "opi")
            console = "usb" if board in s3["usbBoards"] else "uart"
            self.assertEqual(self.rows[board + ".build.console"], console)
            self.assertEqual(jobs[board]["extra_options"], "")

    def test_each_board_owns_its_variant(self):
        boards = re.findall(r"^(\w+)\.name=", self.boards, re.M)
        variants = ROOT / "variants"
        self.assertCountEqual(boards, [p.parent.name for p in variants.glob("*/pins_arduino.h")])
        for board in boards:
            with self.subTest(board=board):
                self.assertEqual(self.rows[board + ".build.variant"], board)
                folder = variants / board
                self.assertTrue(any(p.suffix in (".c", ".cpp") for p in folder.iterdir()))
                features = self.rows[board + ".build.capabilities"].split(",")
                self.assertEqual((folder / "TuyaBoardDisplay.h").is_file(), "display" in features)
                self.assertTrue((folder / "board_com_api.h").is_file())
                if self.rows[board + ".build.chip"] == "esp32s3":
                    self.assertEqual(self.rows[board + ".vendor.path"], "{runtime.tools.vendor-esp32s3.path}/{build.psram}")
                    self.assertIn("--console {build.console}", self.rows[board + ".build.image_args"])

    def test_index_contains_every_board_and_pinned_compilers(self):
        base = base_index()
        names = ["arduino_tuya_open-1.0.1.zip"]
        names.extend(f"{p['toolName']}-{p['version']}.tar.bz2"
                     for p in self.config["platforms"].values() if p["enabled"])
        manifest = {"artifacts": [{"name": n, "size": "42", "checksum": "SHA-256:" + "a" * 64}
                                  for n in names]}
        args = (self.config, "1.0.1", "tuya", "arduino-TuyaOpen")
        index = generate_index(base, manifest, *args)
        def validate(result):
            return validate_index_data(result, "1.0.1", manifest, base, self.config,
                                       "tuya", "arduino-TuyaOpen")[0]
        self.assertEqual(validate(index), [])
        boards = index["packages"][0]["platforms"][0]["boards"]
        self.assertCountEqual([b["name"] for b in boards], re.findall(r"^(\w+)\.name=", self.boards, re.M))
        altered = copy.deepcopy(index)
        tool = next(t for t in altered["packages"][0]["tools"] if t["name"] == "riscv32-esp-elf")
        tool["systems"][0]["checksum"] = "SHA-256:" + "a" * 64
        self.assertTrue(any("Toolchain" in e for e in validate(altered)))


class FirmwareTest(unittest.TestCase):
    @staticmethod
    def entry(kind, subtype, offset, size, label=b"test"):
        return struct.pack("<HBBII16sI", 0x50AA, kind, subtype, offset, size, label, 0)

    def test_ota_capacity_and_invalid_layouts(self):
        offsets = {"partition-table": 0x8000, "app": 0x10000, "otadata": 0xd000}
        table = self.entry(1, 0, 0xd000, 0x2000) + self.entry(0, 16, 0x10000, 0x180000)
        slots = table + self.entry(0, 17, 0x190000, 0x170000)
        valid = slots + self.entry(1, 0xaa, 0x3b0000, 0x28000, b"tuya")
        self.assertEqual(app_limit(valid, offsets, 4), 0x170000)
        for bad in (slots, slots + self.entry(1, 0xaa, 0x3b0000, 0x21000, b"tuya"),
                    valid + self.entry(1, 0xaa, 0x3e0000, 0x1000, b"tuya")):
            with self.assertRaisesRegex(ValueError, "tuya data"):
                app_limit(bad, offsets, 4)
        for start in [0x180000, 0x380000]:
            with self.assertRaises(ValueError):
                app_limit(table + self.entry(0, 17, start, 0x180000), offsets, 4)
        with self.assertRaisesRegex(ValueError, "Missing OTA"):
            app_limit(table, offsets, 4)
        with self.assertRaisesRegex(ValueError, "OTA data image"):
            app_limit(valid, offsets, 4, 0x2001)

    def test_merged_image_matches_sketch_and_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            offsets = {"bootloader": 0, "partition-table": 0x8000, "app": 0x10000}
            image = bytearray(0x10100)
            image[:4] = image[0x10000:0x10004] = bytes([0xE9, 1, 2, 0x30])
            image[0x8000:0x8003] = b"ota"
            struct.pack_into("<I12x32s32s", image, 0x10020, 0xABCD5432, b"1.2.3", b"ESP32C3")
            info = SimpleNamespace(bin_file_QIO=Path(temp, "merged.bin"), flash_mb=8,
                                   sketch_version="1.2.3", board="ESP32C3")
            info.bin_file_QIO.write_bytes(image)
            verify_image(info, offsets, b"ota")
            for pos in (3, 0x8000, 0x10003, 0x10030, 0x10050):
                altered = image.copy()
                altered[pos] ^= 0x10
                info.bin_file_QIO.write_bytes(altered)
                with self.assertRaises(ValueError):
                    verify_image(info, offsets, b"ota")

    def test_image_recipe_must_match_target(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "flash.json")
            path.write_text(json.dumps(dict(chip="esp32s3", sizes=[8, 16],
                                            elf2image=["--flash_size", "16MB", "--flash_freq", "80m"])))
            info = SimpleNamespace(tools_path=temp, chip="esp32s3", flash_mb=8)
            self.assertEqual(flash_profile(info)["elf2image"], ["--flash_size", "8MB", "--flash_freq", "80m"])
            for info.chip, info.flash_mb in [("esp32s3", 4), ("esp32c3", 8)]:
                with self.assertRaises(ValueError):
                    flash_profile(info)

    def test_sdk_application_macros_removed_without_touching_platform(self):
        with tempfile.TemporaryDirectory() as temp:
            header = Path(temp, "tuya_kconfig.h")
            header.write_text('#define TUYA_PRODUCT_ID "demo"\n# define PID "demo"\n'
                              '#define PROJECT_VERSION "9.9.9"\n#define PROJECT_NAME "demo"\n'
                              '#define PROJECT_VERSION_MAJOR 9\n#define OPEN_VERSION "v1"\n')
            PackagePlatform.strip_app_defines(temp)
            self.assertEqual(header.read_text().strip(), '#define PROJECT_VERSION_MAJOR 9\n#define OPEN_VERSION "v1"')

    def test_metadata_reset_and_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            src, out = Path(temp, "appConfig.json"), Path(temp, "build")
            src.write_text(json.dumps(dict(PROJECT_VERSION="2.0.1", TUYA_PRODUCT_ID="pid123")))
            self.assertTrue(sketch_version_write(src, out))
            self.assertEqual(sketch_version_parse(out / "appConfig.json"), "2.0.1")
            flags = out / "appBuildDefine.txt"
            self.assertIn(r'-DTUYA_PRODUCT_ID=\"pid123\"', flags.read_text())
            self.assertTrue(sketch_version_write(Path(temp, "absent"), out))
            self.assertEqual(sketch_version_parse(out / "appConfig.json"), "1.0.0")
            self.assertNotIn("TUYA_PRODUCT_ID", flags.read_text())
            for bad in [{"PROJECT_VERSION": 12}, {"TUYA_PRODUCT_ID": 'p" -DX=1'}]:
                src.write_text(json.dumps(bad))
                with self.assertLogs(level="ERROR"):
                    self.assertFalse(sketch_version_write(src, out))
