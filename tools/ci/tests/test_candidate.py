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

    def test_release_and_candidate_use_installed_firmware_gate(self):
        for name in ("candidate", "release-ci-cd"):
            workflow = (CI.parents[1] / ".github/workflows" / (name + ".yml")).read_text()
            self.assertIn('python tools/ci/candidate.py compile "$env:BOARD" "$env:INSTALLED" "$env:LOGS"', workflow)
            self.assertNotIn("arduino-cli compile --clean", workflow)

    def test_s3_drivers_only_link_in_chat(self):
        from unittest.mock import patch
        import candidate
        installed = Path("packages/tuya_open/hardware/tuya_open/1.4.12")
        symbols = "0001 T board_register_hardware\n0002 T ai_audio_input_init\n" \
                  "0003 T tdd_audio_no_codec_register\n0004 T tdd_disp_esp_ssd1306_register\n"
        with patch.object(candidate.subprocess, "check_output", return_value=symbols):
            candidate.check_s3_link(installed, Path("chat.elf"), True)
            with self.assertRaisesRegex(ValueError, "board_register_hardware"):
                candidate.check_s3_link(installed, Path("iot.elf"), False)
        with patch.object(candidate.subprocess, "check_output", return_value="0001 T setup\n"):
            candidate.check_s3_link(installed, Path("iot.elf"), False)
            with self.assertRaisesRegex(ValueError, "ai_audio_input_init"):
                candidate.check_s3_link(installed, Path("chat.elf"), True)

    def test_board_registration_comes_from_installed_variant(self):
        from tempfile import TemporaryDirectory
        import candidate
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "variants/test"
            folder.mkdir(parents=True)
            (folder / "board.c").touch()
            link_map = root / "BoardCheck.ino.map"
            for owner in ("C:\\Sketch Build\\core\\board.c.o", "/tmp/core/board.c.o", "core.a(board.c.o)"):
                link_map.write_text("board_register_hardware  " + owner + "\n")
                candidate.check_variant_link(root, "test", link_map.with_suffix(".elf"))
            for owner in ("vendor/libtuyaopen.a(board.c.o)", "vendor/libtuyaopen.a(board_com_api.c.o)", ""):
                link_map.write_text("board_register_hardware  " + owner + "\n")
                with self.assertRaisesRegex(ValueError, "variant"):
                    candidate.check_variant_link(root, "test", link_map.with_suffix(".elf"))

    def test_missing_empty_and_failed_qio_do_not_pass(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from types import SimpleNamespace
        import candidate
        with TemporaryDirectory() as directory:
            installed = Path(directory) / "core"
            source = installed / "Example.ino"
            installed.mkdir()
            source.touch()
            (installed / "boards.txt").touch()
            matrix = {"include": [{"board": "t2", "sketches": source.name, "extra_options": ""}]}
            for payload, code, expected in ((None, 0, 1), (b"", 0, 1), (b"x", 1, 1), (b"x", 0, 0)):
                def compile_stub(args, **kwargs):
                    self.assertEqual(Path(args[-1]), source)
                    if payload is not None:
                        build = Path(args[args.index("--build-path") + 1])
                        (build / "Example.ino_QIO.bin").write_bytes(payload)
                    return SimpleNamespace(returncode=code)

                with patch.object(candidate, "compile_matrix", return_value=matrix), \
                     patch.object(candidate.subprocess, "run", side_effect=compile_stub), patch("builtins.print"):
                    self.assertEqual(candidate.compile_board("t2", installed, Path(directory) / "logs"), expected)
