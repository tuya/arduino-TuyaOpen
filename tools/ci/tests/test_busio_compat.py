"""Check that only the BusIO header sees the portable GPIO selection."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("g++"), "host compiler required")
class BusIOCompatTest(unittest.TestCase):
    def test_scoped_arm_detection_after_library_discovery(self):
        root = Path(__file__).resolve().parents[3]
        header = root / "cores/tuya_open/BusIOCompat.h"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            cmd = ["g++", "-E", "-x", "c++", "-I", tmp, "-include", str(header),
                   "-DARDUINO_ARCH_TUYA_OPEN", "-D__arm__=7", "-"]

            def preprocess():
                subprocess.run(cmd, check=True, text=True, stdout=subprocess.DEVNULL,
                               input="#if __arm__ != 7\n#error target macro changed\n#endif\n")

            for name in ("Arduino.h", "SPI.h"):
                (folder / name).write_text("#pragma once\n#error unrelated sketch\n")
            preprocess()
            for name in ("Arduino.h", "SPI.h"):
                (folder / name).write_text("#pragma once\n#if __arm__ != 7\n#error wrong target\n#endif\n")
            (folder / "Adafruit_SPIDevice.h").write_text(
                "#include <Arduino.h>\n#include <SPI.h>\n#ifdef __arm__\n#error fast GPIO\n#endif\n")
            preprocess()
