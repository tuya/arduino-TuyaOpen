"""Build the pin headers selected by boards.txt without a vendor installation."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/ci"))
from compile_matrix import compile_matrix


# Main key, direct LED, SDA, SCL, Wire controller, active-high power latch.
NC = 0xFF
PROFILES = {
    "T3_LCD_DEVKIT": (NC, NC, 13, 12, 0, NC),
    "ATK_T5AI_MINI_BOARD": (12, 18, 15, 13, 0, NC),
    "LCKFB_T5AI_TOUCH": (7, NC, 43, 42, 1, NC),
    "NICEMCU_T5_0_96ISP": (8, NC, 43, 42, 0, NC),
    "NICEMCU_T5_2_8ISP": (8, NC, 21, 20, 1, NC),
    "NICEMCU_T5_DEV": (0, NC, 21, 20, 0, NC),
    "T5AI_MINI": (NC, NC, 21, 20, 0, NC),
    "T5AI_MODULE": (NC, NC, 21, 20, 0, NC),
    "T5AI_MOJI_1_28": (17, 18, 21, 20, 0, NC),
    "T5AI_OTTO": (NC, NC, 21, 20, 0, NC),
    "TUYA_T5AI_DESKTOP_ROBOT": (28, NC, 21, 20, 0, 4),
    "TUYA_T5AI_DOG": (5, 9, 21, 20, 0, NC),
    "TUYA_T5AI_EINK_NFC": (24, 9, 21, 20, 0, NC),
    "TUYA_T5AI_EVB": (4, 8, 21, 20, 0, NC),
    "TUYA_T5AI_PIXEL": (44, 47, 21, 20, 0, NC),
    "TUYA_T5AI_POCKET": (17, 28, 21, 20, 0, NC),
    "WAVESHARE_T5AI_TOUCH_AMOLED_1_75": (12, NC, 21, 20, 0, 19),
    "ZECTRIX_T5AI_NOTE_4": (43, 34, NC, NC, 0, 44),
    "ESP32C2_DEVKITM_1": (9, 8, 4, 5, 0, NC),
    "WAVESHARE_ESP32C6_DEV_KIT_N16": (9, 8, 4, 5, 0, NC),
    "DNESP32S3": (0, NC, 41, 42, 0, NC),
    "DNESP32S3_BOX": (0, 4, 48, 45, 0, NC),
    "DNESP32S3_BOX2_WIFI": (0, NC, 48, 47, 0, NC),
    "M5STACK_STICKS3": (11, NC, 47, 48, 0, NC),
    "SEEED_ESP32S3_XIAO_SENSE": (0, 21, 5, 6, 0, NC),
    "XINGZHI_ESP32S3_CUBE_096": (0, NC, 41, 42, 0, NC),
    "WAVESHARE_ESP32S3_AMOLED_18": (0, NC, 15, 14, 0, NC),
    "XTEINK_X4_PRO": (0, NC, 39, 38, 0, NC),
}


class BoardProfileTest(unittest.TestCase):
    def test_capabilities_match_installed_profiles(self):
        rows = dict(line.split("=", 1) for line in (ROOT / "boards.txt").read_text().splitlines() if "=" in line)
        config = json.loads((ROOT / "variants/capabilities.json").read_text())
        jobs = {job["board"]: job["sketches"].split(";") for job in compile_matrix()["include"]}
        for key, names in config.items():
            self.assertFalse(set(names) - jobs.keys(), key)
            self.assertEqual(len(names), len(set(names)), key)
        for board, sketches in jobs.items():
            with self.subTest(board=board):
                self.assertTrue(any(s.endswith("/BoardCheck.ino") for s in sketches))
                features = rows[board + ".build.capabilities"].split(",")
                self.assertEqual("spi_loopback" in features, board not in config["no_spi_loopback"])
                self.assertEqual("i2c" in features, board not in config["no_default_i2c"])
                for key in ("display", "audio", "touch", "pcm_chat"):
                    self.assertEqual(key in features, board in config[key])
                self.assertNotIn("/pcm/", rows[board + ".vendor.path"])
                self.assertEqual("-ltuya_bread_compact" in rows[board + ".compiler.flags.libs"], "pcm_chat" in features)
                self.assertEqual("-DTUYA_AI_UI=BOT_UI_OLED" in rows[board + ".appBuild.flags"], "pcm_chat" in features)
                if rows[board + ".build.chip"] == "esp32s3":
                    self.assertEqual(rows[board + ".vendor.path"], rows["esp32s3.vendor.path"])
                    self.assertEqual("pcm_chat" in features, any(s.endswith("/YourChatBot.ino") for s in sketches))

    def test_release_coverage(self):
        jobs = {job["board"]: job["sketches"].split(";") for job in compile_matrix()["include"]}
        for board in PROFILES:
            with self.subTest(board=board):
                examples = {Path(path).stem for path in jobs[board]}
                self.assertTrue({"BoardCheck", "BoardSelfTest", "00_IoT_SimpleExample"} <= examples)

    @unittest.skipUnless(shutil.which("g++"), "host compiler required")
    def test_variant_wiring(self):
        rows = dict(line.split("=", 1) for line in (ROOT / "boards.txt").read_text().splitlines() if "=" in line)
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            (tmp / "tuya_cloud_types.h").write_text(
                "typedef int TUYA_ADC_NUM_E, TUYA_ADC_BASE_CFG_T, TUYA_PWM_NUM_E, TUYA_PWM_BASE_CFG_T;\n")
            for board, (button, led, sda, scl, port, hold) in PROFILES.items():
                with self.subTest(board=board):
                    source = f"""
#define HIGH 1
#define LOW 0
#include "pins_arduino.h"
#ifndef TUYA_DEFAULT_WIRE_PORT
#define TUYA_DEFAULT_WIRE_PORT 0
#endif
#ifndef TUYA_POWER_HOLD_PIN
#define TUYA_POWER_HOLD_PIN 0xFF
#endif
static_assert(BUTTON_BUILTIN == {button} && LED_BUILTIN == {led}, "button or LED");
static_assert(SDA == {sda} && SCL == {scl} && TUYA_DEFAULT_WIRE_PORT == {port}, "Wire");
static_assert(TUYA_POWER_HOLD_PIN == {hold}, "battery latch");
"""
                    if led != NC and rows[board + ".build.chip"] == "T5" and board != "ATK_T5AI_MINI_BOARD":
                        active = "LOW" if board == "ZECTRIX_T5AI_NOTE_4" else "HIGH"
                        source += f'static_assert(LED_BUILTIN_ACTIVE == {active}, "LED polarity");\n'
                    variant = ROOT / "variants" / rows[board + ".build.variant"]
                    subprocess.run(["g++", "-x", "c++", "-std=c++11", "-fsyntax-only", "-I", tmp,
                                    "-I", variant, "-"],
                                   input=source, text=True, check=True)
