from pathlib import Path
import shutil
import subprocess
import unittest
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which("g++"), "host compiler required")
class CoreIoTest(unittest.TestCase):
    def test_analog_and_interrupt_contract(self):
        with TemporaryDirectory() as directory:
            tmp = Path(directory)
            for name in ("Arduino.h", "tkl_adc.h", "tkl_pwm.h", "tkl_gpio.h"):
                (tmp / name).touch()
            for name in ("wiring_analog.cpp", "Interrupts.cpp"):
                shutil.copy(ROOT / "cores/tuya_open" / name, tmp)
            binary = tmp / "io"
            subprocess.run(["g++", "-std=c++11", "-I", tmp,
                            Path(__file__).parent / "fixtures/core_io.cpp", "-o", binary], check=True)
            subprocess.run([binary], check=True, timeout=5)

    def test_wire_and_uart_lifecycle(self):
        self.check_bus("-DTUYA_HAS_AUX_UART")

    def test_board_wire_port_one(self):
        self.check_bus("-DTUYA_HAS_AUX_UART", "-DTUYA_DEFAULT_WIRE_PORT=1")

    def test_s3_usb_lifecycle(self):
        self.check_bus("-DARDUINO_CHIP_esp32s3", "-DTUYA_CONSOLE_usb")

    def check_bus(self, *flags):
        with TemporaryDirectory() as directory:
            tmp = Path(directory)
            for name in ("Arduino", "tuya_cloud_types", "tal_memory", "tkl_pinmux", "tkl_i2c",
                         "tkl_uart", "tal_mutex"):
                (tmp / (name + ".h")).touch()
            (tmp / "driver").mkdir()
            for header in ("usb_serial_jtag.h", "usb_serial_jtag_vfs.h"):
                (tmp / "driver" / header).touch()
            for name in ("SerialUART.h", "SerialUART.cpp"):
                shutil.copy(ROOT / "cores/tuya_open" / name, tmp)
            binary = tmp / "bus"
            subprocess.run(["g++", "-std=c++11", *flags, "-I", tmp, "-I", ROOT / "ArduinoCore-API",
                            "-I", ROOT / "libraries/Wire/src", Path(__file__).parent / "fixtures/bus.cpp",
                            "-o", binary], check=True)
            subprocess.run([binary], check=True, timeout=5)

    def test_scan_releases_each_result_once(self):
        with TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "lwip").mkdir()
            for stem in ("Arduino", "WiFi", "WiFiGeneric", "WiFiType", "tal_log",
                         "lwip/ip_addr", "lwip/err"):
                (tmp / (stem + ".h")).touch()
            for name in ("WiFiScan.h", "WiFiScan.cpp"):
                shutil.copy(ROOT / "libraries/WiFi/src" / name, tmp)
            binary = tmp / "wifi"
            for flags in ([], ["-DARDUINO_CHIP_esp32"]):
                subprocess.run(["g++", "-std=c++11", *flags, "-I", tmp, Path(__file__).parent / "fixtures/scan.cpp",
                                "-o", binary], check=True)
                subprocess.run([binary], check=True, timeout=5)
