"""Compile both SSD1306 variants against a recording Wire bus."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which("g++"), "host compiler required")
class S3DisplayTest(unittest.TestCase):
    def test_oled_variants(self):
        boards = dict(line.split("=", 1) for line in (ROOT / "boards.txt").read_text().splitlines() if "=" in line)
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            for header in ("Arduino.h", "Wire.h"):
                (tmp / header).touch()
            (tmp / "tuya_cloud_types.h").write_text(
                "using TUYA_ADC_NUM_E = int; using TUYA_ADC_BASE_CFG_T = int;\n"
                "using TUYA_PWM_NUM_E = int; using TUYA_PWM_BASE_CFG_T = int;\n")
            for board, height in (("ESP32S3_BREAD_COMPACT_WIFI", 32), ("XINGZHI_ESP32S3_CUBE_096", 64)):
                with self.subTest(board=board):
                    variant = ROOT / "variants" / boards[board + ".build.variant"]
                    binary = tmp / "oled"
                    subprocess.run(["g++", "-std=c++11", "-I", tmp, "-I", variant,
                                    "-DARDUINO_" + board, f"-DEXPECT_HEIGHT={height}",
                                    Path(__file__).parent / "fixtures/s3_oled.cpp", "-o", binary], check=True)
                    subprocess.run([binary], timeout=5, check=True)
