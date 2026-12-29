import sys
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acceptance
import ecosystem
from compile_matrix import compile_matrix, BASE


class Acceptance(unittest.TestCase):
    def test_release_coverage(self):
        jobs = compile_matrix()["include"]
        for job in jobs:
            self.assertIn(BASE, job["sketches"].split(";"))
            self.assertIn("BoardSelfTest.ino", job["sketches"])
        self.assertEqual(sum(j["ecosystem"] for j in jobs), 9)

    def test_ecosystem_coverage_and_versions(self):
        boards = {j["board"] for j in compile_matrix()["include"] if j["ecosystem"]}
        self.assertEqual(set(ecosystem.EXAMPLES), boards)
        for library, _ in [*ecosystem.EXAMPLES.values(), *ecosystem.BUSIO_EXAMPLES]:
            self.assertIn(library, ecosystem.LIBRARIES)
        self.assertEqual(set(ecosystem.BUSIO_EXAMPLES), {
            ("Adafruit BusIO", "i2c_readwrite"), ("Adafruit BusIO", "spi_readwrite")})
        self.assertEqual(ecosystem.version_key("2.8"), ecosystem.version_key("2.8.0"))
        self.assertNotEqual(ecosystem.version_key("2.8.1"), ecosystem.version_key("2.8.0"))

    def test_ignore_unrelated_logs_and_stale_results(self):
        lines = iter(["boot", "@test old FAIL", "@test abc BEGIN T2",
                      "@test abc clock PASS", "@test abc memory PASS", "@test abc END"])
        result = acceptance.collect(lines, "abc", "T2", ["clock", "memory"])
        self.assertEqual(result, {"clock": "PASS", "memory": "PASS"})

    def test_incomplete_duplicate_reset_and_failure_never_pass(self):
        for messages in (["BEGIN T2"], ["BEGIN T2", "END"], ["BEGIN T2", "clock FAIL", "END"],
                         ["BEGIN T2", "clock PASS", "clock PASS", "END"],
                         ["BEGIN T2", "clock PASS", "BEGIN T2", "END"],
                         ["BEGIN T3", "clock PASS", "END"], ["clock PASS", "END"],
                         ["BEGIN T2", "clock SKIP", "END"]):
            with self.subTest(messages=messages), self.assertRaises((ValueError, TimeoutError)):
                acceptance.collect(("@test abc " + m for m in messages), "abc", "T2", ["clock"])

    def run_sketch(self, commands, *flags):
        if not shutil.which("g++"):
            self.skipTest("host compiler required")
        tests = Path(__file__).parent
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            for name in ("Arduino", "Wire", "SPI", "TuyaIoT", "WiFi", "esp_flash", "esp_partition", "esp_psram"):
                (tmp / (name + ".h")).touch()
            binary = tmp / "firmware"
            subprocess.run(["g++", "-std=c++11", *flags, "-I", tmp, "-I", tests.parent / "sketches/BoardSelfTest",
                            tests / "fixtures/acceptance.cpp", "-o", binary], check=True)
            return subprocess.check_output([binary], text=True, input=commands, timeout=5).splitlines()

    def test_sketch_protocol(self):
        commands = "TEST T3 wrong 7 60\nTEST T2 abc 7 60\nTEST T2 def 0 61\n"
        lines = self.run_sketch(commands)
        self.assertFalse(any("wrong" in line for line in lines))
        acceptance.collect(lines, "abc", "T2", ["clock", "memory", "license", "wifi", "spi", "i2c"])
        with self.assertRaisesRegex(ValueError, "i2c"):
            acceptance.collect(lines, "def", "T2", ["clock", "memory", "i2c"])

    def test_spi_loopback_rejects_missing_rx_or_driver_error(self):
        lines = self.run_sketch("TEST T2 noop 4 0\nTEST T2 spierr 4 0\n")
        for token in ("noop", "spierr"):
            with self.assertRaisesRegex(ValueError, "spi"):
                acceptance.collect(lines, token, "T2", ["clock", "memory", "spi"])

    def test_esp_storage_and_psram(self):
        cases = ("good", "small", "overlap", "wrongsize", "missing", "overflow", "noram")
        commands = "".join(f"TEST ESP32S3 {name} 0 0\n" for name in cases)
        lines = self.run_sketch(commands, "-DARDUINO_CHIP_esp32", "-DCONFIG_SPIRAM", "-DCONFIG_SPIRAM_MODE_OCT")
        required = ["clock", "memory", "storage", "psram_opi"]
        acceptance.collect(lines, "good", "ESP32S3", required)
        for name in cases[1:]:
            error = "psram" if name == "noram" else "storage"
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, error):
                acceptance.collect(lines, name, "ESP32S3", required)
        for mode, options in (("opi", ("-DCONFIG_SPIRAM", "-DCONFIG_SPIRAM_MODE_OCT")),
                              ("qspi", ("-DCONFIG_SPIRAM", "-DCONFIG_SPIRAM_MODE_QUAD")), ("none", ())):
            lines = self.run_sketch("TEST ESP32S3 good 0 0\n", "-DARDUINO_CHIP_esp32", *options)
            for expected in ("opi", "qspi", "none"):
                tests = required[:-1] + ["psram_" + expected]
                if mode == expected:
                    acceptance.collect(lines, "good", "ESP32S3", tests)
                else:
                    with self.assertRaisesRegex(ValueError, "psram"):
                        acceptance.collect(lines, "good", "ESP32S3", tests)
