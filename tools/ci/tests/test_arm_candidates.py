"""Windows include discovery and T2 image assembly regression tests."""
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CI))
from packager.package_platform import PackagePlatform
from tools.packager import packager_t2


class ArmCandidates(unittest.TestCase):
    def test_private_headers_do_not_shadow_arduino_libraries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            flags = root / "flags/include_vendor.txt"
            flags.parent.mkdir()
            directories = {
                "driver/spi": "spi.h", "include/modules": "wifi.h", "components/utils": "crc32.h",
                "components/wifi/wifi_lib_export": "wifi.h",
            }
            for name, file in directories.items():
                path = root / name
                path.mkdir(parents=True)
                (path / file).write_bytes(b"private")
                (path / "other.h").write_bytes(b"sibling")
            header = root / "components/utils/system_parameter.h"
            header.write_bytes(b'#include "wifi.h"\r\n')
            flags.write_text("".join("-iwithprefixbefore " + entry + "\n"
                                     for entry in ["include", "components", *directories]))
            PackagePlatform.isolate_driver_headers(root)
            exported = [root / line.split()[1] for line in flags.read_text().splitlines()]
            for path in exported:
                names = {p.name.casefold() for p in path.iterdir()}
                self.assertFalse(names & {"spi.h", "wifi.h", "crc32.h"})
            self.assertTrue(all((path / "other.h").is_file() for path in exported[2:]))
            self.assertEqual(header.read_bytes(), b'#include "wifi/wifi_lib_export/wifi.h"\r\n')
            self.assertTrue((root / "include/modules/wifi.h").is_file())

    def test_t2_payload_validation_checks_the_last_partial_block(self):
        app = bytes(range(45))
        start = packager_t2.APP_OFFSET
        image = bytearray(start + packager_t2.APP_SIZE)
        image[start:start + 47] = app[:32] + b"xx" + app[32:]
        self.assertTrue(packager_t2._has_application(image, app))
        image[start + 46] ^= 1
        self.assertFalse(packager_t2._has_application(image, app))
        self.assertFalse(packager_t2._has_application(image, b""))

    def test_t2_packer_uses_local_names_and_rejects_partial_output(self):
        with tempfile.TemporaryDirectory(prefix="T2 build with spaces ") as tmp:
            root = Path(tmp)
            for name in ("windows/encrypt.exe", "windows/beken_packager.exe", "t2_bootloader_enc.bin",
                         "t2_ate", "my sketch.ino.bin"):
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(b"firmware")
            info = SimpleNamespace(output_path=tmp, tools_path=tmp, sketch_name="my sketch.ino",
                                   sketch_version="1.0.0", bin_file=str(root / "my sketch.ino.bin"), chip="t2", board="T2",
                                   bin_file_QIO=None)
            original = Path.cwd()

            def tool(cmd, *, cwd, **kwargs):
                directory = Path(cwd)
                self.assertEqual(Path(cmd[1]).name, cmd[1])
                if cmd[0].endswith("encrypt.exe"):
                    (directory / "app_enc.bin").write_bytes(b"firmware")
                else:
                    config = json.loads((directory / cmd[1]).read_text())
                    for section in config["section"]:
                        name = section["firmware"]
                        self.assertEqual(name, Path(name).name)
                        self.assertTrue((directory / name).is_file())
                    image = bytearray(b"\xff" * 1220464)
                    if valid:
                        image[0x11000:0x11008] = b"firmware"
                    (directory / "all_1.00.bin").write_bytes(image)
                    return subprocess.CompletedProcess(cmd, code)
                return subprocess.CompletedProcess(cmd, 0)

            with patch.object(packager_t2.platform, "system", return_value="Windows"), \
                    patch.object(packager_t2.subprocess, "run", side_effect=tool):
                for valid, code in ((True, 1), (False, 0), (True, 0)):
                    if valid and code == 0:
                        self.assertTrue(packager_t2.get_qio_binary_t2(info))
                    else:
                        with self.assertLogs(level="ERROR"):
                            self.assertFalse(packager_t2.get_qio_binary_t2(info))
                        self.assertIsNone(info.bin_file_QIO)
                    self.assertEqual(Path.cwd(), original)
                self.assertEqual(Path(info.bin_file_QIO).read_bytes()[0x11000:0x11008], b"firmware")
