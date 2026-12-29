import json
from pathlib import Path
import sys
import unittest

CI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CI))


class CandidateTest(unittest.TestCase):
    def test_all_sdk_packages_use_verified_inputs(self):
        platforms = json.loads((CI / "package-config.json").read_text())["platforms"]
        self.assertEqual(len(platforms), 9)
        for key, config in platforms.items():
            self.assertTrue(config["enabled"], key)
            if key in {"ln882h", "t2", "t3"}:
                base = config["binaryBase"]
                self.assertRegex(base["sha256"], "^[a-f0-9]{64}$")
                self.assertNotIn(f"-{config['version']}.tar.bz2", base["url"])
            else:
                self.assertRegex(config["sourceCommit"], "^[a-f0-9]{40}$")

    def test_installed_sketches_and_options(self):
        from candidate import targets
        from compile_matrix import BASE, ROOT, compile_matrix

        installed = Path("isolated") / "core"
        for job in compile_matrix()["include"]:
            seen = set()
            for fqbn, path in targets(job, installed):
                self.assertNotIn((fqbn, path), seen)
                seen.add((fqbn, path))
                if path.name == "BoardSelfTest.ino":
                    self.assertEqual(path, CI / "sketches/BoardSelfTest/BoardSelfTest.ino")
                else:
                    self.assertTrue((ROOT / path.relative_to(installed)).is_file())
                if fqbn.count(":") == 3:
                    self.assertEqual(path, installed / BASE)
            self.assertIn(("tuya_open:tuya_open:" + job["board"], installed / BASE), seen)
