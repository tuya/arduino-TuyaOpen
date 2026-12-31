"""Exercise read-only probes and TyuTool writes without opening serial hardware."""

import binascii
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.upload_esp32 import selected_slot, upload
from tools.packager.packager_esp32 import host_tool, upload_manifest


def ota_record(sequence, state=2):
    seq = struct.pack("<I", sequence)
    return struct.pack("<I20xII", sequence, state, binascii.crc32(seq, 0xffffffff)).ljust(4096, b"\xff")


class UploadTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name, "qspi", "packager-tools")
        self.writer = Path(host_tool(self.root, "tyutool_cli"))
        self.writer.parent.mkdir(parents=True)
        self.writer.touch()
        offsets = {"bootloader": 0, "partition-table": 0x8000, "otadata": 0xd000, "app": 0x10000}
        recipe = {"chip": "esp32s3", "sizes": [4], "offsets": offsets}
        (self.root / "flash.json").write_text(json.dumps(recipe))
        table = b"".join(struct.pack("<HBBII16sI", 0x50aa, kind, sub, addr, size, b"tuya" if sub == 0xaa else b"test", 0)
                         for kind, sub, addr, size in [(1, 0, 0xd000, 0x2000),
                                                       (0, 16, 0x10000, 0x180000),
                                                       (0, 17, 0x190000, 0x180000),
                                                       (1, 0xaa, 0x3b0000, 0x28000)])
        (self.root / "partitions_4M.bin").write_bytes(table)
        self.binary = self.root / "my image.bin"
        self.app = bytes([0xe9, 0, 0, 0x20]) + bytes(4096)
        image = bytearray(b"\xff" * 65536)
        image[:24] = self.app[:24]
        image[0x8000:0x8000 + len(table)] = table
        self.binary.write_bytes(image + self.app)
        self.save_manifest()
        self.device = image
        self.writes = []
        self.reads = []
        self.probe = b"Detected flash size: 4MB\r\n"

    def save_manifest(self):
        data = upload_manifest(self.binary.read_bytes(), "esp32s3", "ESP32S3", 4, self.root, "usb")
        self.binary.with_suffix(".json").write_text(json.dumps(data))

    def emulate(self, args, check, **kwargs):
        self.assertTrue(check)
        if "flash_id" in args:
            return subprocess.CompletedProcess(args, 0, stdout=self.probe)
        if "read_flash" in args:
            offset, length = (int(n, 0) for n in args[-3:-1])
            self.reads.append((offset, length))
            Path(args[-1]).write_bytes(self.device[offset:offset + length])
        else:
            self.assertEqual(args[:-3], [str(self.writer), "--plain", "write", "-d", "esp32s3",
                                         "-p", "COM1", "-b", "115200", "-s"])
            self.assertEqual(args[-2], "-f")
            self.writes.append((int(args[-3], 0), Path(args[-1]).read_bytes()))

    def flash(self, mode="app"):
        with patch("tools.upload_esp32.subprocess.run", side_effect=self.emulate):
            upload(self.root, "esp32s3", "COM1", "115200", str(self.binary), mode, self.root, 4, "ESP32S3", "usb")

    def test_serial_change_requires_recompile_even_with_shared_sdk(self):
        with patch("tools.upload_esp32.subprocess.run") as run:
            with self.assertRaisesRegex(ValueError, "Recompile"):
                upload(self.root, "esp32s3", "COM1", "115200", self.binary, "app", self.root, 4, "ESP32S3", "uart")
            run.assert_not_called()

    def test_stale_or_damaged_image_never_opens_port(self):
        original = self.binary.read_bytes()
        with patch("tools.upload_esp32.subprocess.run") as run:
            for mode in ("app", "full"):
                for image in (original[:0x10000 + 112], original[:-1] + b"x"):
                    self.binary.write_bytes(image)
                    with self.assertRaisesRegex(ValueError, "Recompile"):
                        upload(self.root, "esp32s3", "COM1", "115200", self.binary, mode, self.root, 4, "ESP32S3", "usb")
                self.binary.write_bytes(original)
                for key in ("board", "psram", "console"):
                    self.save_manifest()
                    path = self.binary.with_suffix(".json")
                    path.write_text(json.dumps({**json.loads(path.read_text()), key: "other"}))
                    with self.assertRaisesRegex(ValueError, "Recompile"):
                        upload(self.root, "esp32s3", "COM1", "115200", self.binary, mode, self.root, 4, "ESP32S3", "usb")
                self.save_manifest()
            run.assert_not_called()

    def test_tyutool_failure_does_not_fall_back(self):
        def fail_write(args, **kwargs):
            if "write" in args:
                raise subprocess.CalledProcessError(1, args)
            return self.emulate(args, **kwargs)
        for mode in ("app", "full"):
            with patch("tools.upload_esp32.subprocess.run", side_effect=fail_write) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    upload(self.root, "esp32s3", "COM1", "115200", self.binary, mode, self.root, 4, "ESP32S3", "usb")
                self.assertEqual(run.call_count, 4 if mode == "app" else 2)
                self.assertEqual(run.call_args.args[0][0], str(self.writer))

    def test_missing_esp_tyutool_stops_before_probe(self):
        self.writer.unlink()
        for mode in ("app", "full"):
            with self.assertRaisesRegex(ValueError, "TyuTool"):
                self.flash(mode)
        self.assertFalse(self.reads or self.writes)

    def test_only_boot_selected_app_is_written(self):
        self.flash()
        self.assertEqual(self.writes, [(0x10000, self.app)])
        self.assertEqual(self.reads, [(0, 0x8080), (0xd000, 8192)])
        self.device[0xd000:0xf000] = ota_record(7) + ota_record(8, 0xffffffff)
        self.flash()
        self.assertEqual(self.writes[-1], (0x190000, self.app))
        self.assertEqual(selected_slot(ota_record(7) + ota_record(8, 3)), 0)

    def test_reject_blank_wrong_layout_or_bootloader(self):
        for pos in [0, 3, 12, 0x8002]:
            self.device[pos] ^= 1
            with self.assertRaises(ValueError):
                self.flash()
            self.device[pos] ^= 1
        self.device[:] = b"\xff" * len(self.device)
        with self.assertRaises(ValueError):
            self.flash()
        self.assertEqual(self.writes, [])

    def test_no_fallback_for_corrupt_or_pending_ota(self):
        for state in [0, 1, 9]:
            self.device[0xd000:0xf000] = ota_record(2, state) + ota_record(1)
            with self.assertRaises(ValueError):
                self.flash()
        self.device[0xd01c] ^= 1
        with self.assertRaises(ValueError):
            self.flash()
        self.assertEqual(self.writes, [])

    def test_read_failure_never_triggers_write(self):
        with patch("tools.upload_esp32.subprocess.run", side_effect=[
                subprocess.CompletedProcess([], 0, stdout=self.probe), subprocess.CalledProcessError(1, "read_flash")]) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                upload(self.root, "esp32s3", "COM1", "115200", str(self.binary), "app", self.root, 4, "ESP32S3", "usb")
            self.assertEqual(run.call_count, 2)
            self.assertIn("read_flash", run.call_args.args[0])

    def test_capacity_checked_before_both_upload_modes(self):
        for data in (b"Detected flash size: 2MB", b"Detected flash size: Unknown", b""):
            self.probe = data
            for mode in ("app", "full"):
                with self.subTest(data=data, mode=mode), self.assertRaisesRegex(ValueError, "Flash"):
                    self.flash(mode)
        self.assertFalse(self.reads or self.writes)
        self.probe = b"Detected flash size: 8 MB"
        self.flash()
        self.assertEqual(len(self.writes), 1)

    def test_full_rejects_wrong_boot_capacity(self):
        image = bytearray(self.binary.read_bytes())
        image[3] = 0x30
        self.binary.write_bytes(image)
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "layout"):
            self.flash("full")
        self.assertFalse(self.writes)

    def test_full_must_be_explicit(self):
        with self.assertRaises(ValueError):
            self.flash("unknown")
        self.flash("full")
        self.assertEqual(self.reads, [])
        self.assertEqual(self.writes, [(0, self.binary.read_bytes())])
