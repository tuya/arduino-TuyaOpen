import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
from ci.check_t5_ui import verify_hardware
from ci.compile_matrix import compile_matrix
from sketch_version.hardware import hardware_flags
from sketch_version.sketch_version import sketch_version_write

BOARD = "TUYA_T5AI_BOARD"


class ExpansionTest(unittest.TestCase):
    def test_defaults_and_reset(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "appConfig.json"
            out = root / "out"
            (root / "libs").mkdir()
            (root / "libs/libtuya_ui_oled.a").touch()
            (root / "capabilities.json").write_text(json.dumps({
                "format": 1, "target": "t5",
                "components": {"TUYA_AI_UI": {"BOT_UI_OLED": "libtuya_ui_oled.a"}}}))
            path.write_text(json.dumps({"hardware": {"display": "ssd1306", "camera": False}}))
            self.assertTrue(sketch_version_write(path, out, "T5", root, BOARD))
            flags = out / "appBuildDefine.txt"
            link = out / "resourceLink.txt"
            self.assertIn("-DTUYA_AI_UI=BOT_UI_OLED", flags.read_text())
            self.assertIn("-DTUYA_HAS_CAMERA=0", flags.read_text())
            self.assertEqual(link.read_text().strip(), "-ltuya_ui_oled")
            path.unlink()
            self.assertTrue(sketch_version_write(path, out, "T5", root, BOARD))
            self.assertEqual(link.read_text(), "")
            self.assertNotIn("OLED", flags.read_text())
            for flag in ("DISPLAY_ILI9488", "DISPLAY_COUNT", "HAS_TOUCH", "CAMERA_GC2145", "HAS_CAMERA"):
                self.assertIn(f"-DTUYA_{flag}=1", flags.read_text())

    def test_board_scope(self):
        for chip, board in (("T5", "t5"), ("T5", "TUYA_T5AI_CORE"), ("esp32", "esp32")):
            self.assertEqual(hardware_flags({}, chip, board), "")
            with self.assertRaisesRegex(ValueError, BOARD):
                hardware_flags({"hardware": {}}, chip, board)
        jobs = compile_matrix()["include"]
        self.assertEqual([j["board"] for j in jobs if "T5AI_Expansion" in j["sketches"]], [BOARD])

    def test_independent_modules(self):
        for display, count in (("none", 0), ("st7735s", 1), ("dual-st7735s", 2)):
            flags = hardware_flags({"hardware": {"display": display, "camera": True}}, "T5", BOARD)
            self.assertIn(f"-DTUYA_DISPLAY_COUNT={count}", flags)
            self.assertIn("-DTUYA_HAS_TOUCH=0", flags)
            self.assertIn("-DTUYA_CAMERA_GC2145=1", flags)
        cfg = {"hardware": {"display": "ssd1306"}, "defines": {"TUYA_AI_UI": "BOT_UI_USER"}}
        hardware_flags(cfg, "T5", BOARD)
        self.assertEqual(cfg["defines"]["TUYA_AI_UI"], "BOT_UI_USER")

    def test_bad_options(self):
        for opts in [None, [], {"display": []}, {"display": "bad"}, {"camera": 1}, {"camera": "uvc"},
                     {"touch": 1}, {"panel": "none"}, {"display": "st7735s", "touch": True}]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                hardware_flags({"hardware": opts}, "T5", BOARD)
        for display, ui in (("none", "USER"), ("ssd1306", "CHATBOT"), ("ili9488", "OLED")):
            with self.assertRaises(ValueError):
                hardware_flags({"hardware": {"display": display}, "defines": {"TUYA_AI_UI": "BOT_UI_" + ui}},
                               "T5", BOARD)

    def test_driver_check(self):
        symbols = "1234 T tdd_camera_dvp_ov2640_register\n"
        verify_hardware(symbols, {"ov2640"})
        for expected in (set(), {"gc2145"}, {"ov2640", "st7735s"}):
            with self.assertRaises(ValueError):
                verify_hardware(symbols, expected)

    @unittest.skipUnless(shutil.which("g++"), "host compiler required")
    def test_camera_buffers(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            for header in ("tal_api", "board_com_api", "tuya_cloud_types", "tdl_camera_manage", "tdl_camera_driver"):
                (path / (header + ".h")).touch()
            fixture = Path(__file__).parent / "fixtures/t5_camera.cpp"
            binary = path / "camera.exe"
            subprocess.run(["g++", "-std=c++11", "-pthread", "-I", str(path), "-I", str(TOOLS.parent / "libraries/Camera/src"),
                            str(fixture), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
