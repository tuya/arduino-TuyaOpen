import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stage_release import stage_release


class StageReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "upload"
        self.config = {"platforms": {"esp32": {"enabled": True, "toolName": "vendor-esp32",
                                             "version": "0.0.11", "archiveType": "tar.bz2"}}}
        self.core = self.artifact("arduino-core", "arduino_tuya_open-1.4.10.zip")

    def artifact(self, job, name, version="1.4.10"):
        folder = self.root / "artifacts" / job
        folder.mkdir(parents=True)
        data = name.encode()
        (folder / name).write_bytes(data)
        entry = dict(name=name, size=str(len(data)), checksum="SHA-256:" + hashlib.sha256(data).hexdigest())
        (folder / "manifest.json").write_text(json.dumps(dict(version=version, artifacts=[entry])))
        return folder / name

    def stage(self):
        stage_release(self.root / "artifacts", self.output, "1.4.10", self.config)

    def test_missing_vendor_blocks_core_upload(self):
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.output.exists())

    def test_core_only_allowed_when_vendors_disabled(self):
        self.config["platforms"]["esp32"]["enabled"] = False
        self.stage()
        self.assertTrue((self.output / self.core.name).is_file())

    def test_compile_only_artifact_cannot_be_published(self):
        sdk = self.artifact("vendor-esp32", "vendor-esp32-0.0.11.tar.bz2")
        path = sdk.parent / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["compile_only"] = True
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "compile-only"):
            self.stage()
        self.assertFalse(self.output.exists())
        stage_release(self.root / "artifacts", self.output, "1.4.10", self.config, candidate=True)
        self.assertTrue(json.loads((self.output / "manifest.json").read_text())["compile_only"])

    def test_wrong_release_is_rejected(self):
        self.artifact("vendor-esp32", "vendor-esp32-0.0.11.tar.bz2", "1.4.9")
        with self.assertRaises(ValueError):
            self.stage()

    def test_duplicate_is_rejected(self):
        self.artifact("vendor-esp32", "vendor-esp32-0.0.11.tar.bz2")
        self.artifact("duplicate", self.core.name)
        with self.assertRaises(ValueError):
            self.stage()

    def test_missing_or_corrupt_archive_is_rejected(self):
        path = self.artifact("vendor-esp32", "vendor-esp32-0.0.11.tar.bz2")
        for content in (b"", b"x" * path.stat().st_size, None):
            with self.subTest(content=content), self.assertRaises(ValueError):
                if content is None:
                    path.unlink()
                else:
                    path.write_bytes(content)
                self.stage()
        self.assertFalse(self.output.exists())

    def test_only_verified_files_are_staged(self):
        vendor = self.artifact("vendor-esp32", "vendor-esp32-0.0.11.tar.bz2")
        (vendor.parent / "stale.zip").touch()
        self.stage()
        self.assertEqual({p.name for p in self.output.iterdir()}, {self.core.name, vendor.name, "manifest.json"})
        merged = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual({a["name"] for a in merged["artifacts"]}, {self.core.name, vendor.name})
