from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which("g++"), "host compiler required")
class SpiTest(unittest.TestCase):
    def test_port_pinmux_and_transfer_results(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "api").mkdir()
            for header in ("api/HardwareSPI", "Arduino", "tal_log", "tkl_spi", "tuya_cloud_types", "tkl_pinmux"):
                (path / (header + ".h")).touch()
            for board in ("ESP32C6", "ESP32S3", "WAVESHARE_ESP32S3_AMOLED_18", "XTEINK_X4_PRO"):
                with self.subTest(board=board):
                    variant = {"ESP32C6": "esp32c6", "XTEINK_X4_PRO": "XTEINK_X4_PRO"}.get(board, "esp32s3")
                    binary = path / "spi.exe"
                    subprocess.run(["g++", "-std=c++11", "-DARDUINO_CHIP_esp32", "-DARDUINO_" + board,
                                    "-I", path, "-I", ROOT / "variants" / variant, "-I", ROOT / "libraries/SPI/src",
                                    Path(__file__).parent / "fixtures/spi.cpp", "-o", binary], check=True)
                    subprocess.run([binary], check=True, timeout=10)
