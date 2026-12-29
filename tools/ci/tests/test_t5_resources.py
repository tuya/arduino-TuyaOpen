import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
from sketch_version.resources import selection, write_resources
from ci.packager.t5_resources import checked_input, generate_resources

FONTS = ["puhui_14_1", "puhui_18_2"]
LANGUAGES = ["en-US", "zh-CN"]


class T5ResourceTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.assets = self.root / "resources"
        self.assets.mkdir()
        (self.assets / "resources.json").write_text(json.dumps({
            "format": 1, "fonts": FONTS, "languages": LANGUAGES,
        }))

    def test_sketch_scope(self):
        settings = {"resources": {"languages": ["en-US"], "audio": []}}
        flags = write_resources(settings, self.root, "T5", self.root)
        self.assertIn("-DTUYA_T5_RESOURCES", flags)
        header = self.root / "tuya_resource_selection.h"
        linker = self.root / "resourceLink.txt"
        self.assertIn("TUYA_LANGUAGES_EN", header.read_text())
        self.assertNotIn("TUYA_AUDIO", header.read_text())
        self.assertNotIn("TUYA_LANGUAGES_ZH", header.read_text())
        self.assertIn("--wrap=ai_ui_get_text_font", linker.read_text())
        self.assertEqual(write_resources({}, self.root, "T5", None), "")
        self.assertEqual(header.read_text() + linker.read_text(), "")

    def test_invalid_choices(self):
        for opts in (None, {"fonts": []}, {"audio": ["en-US"]}, {"languages": "zh-CN"},
                     {"languages": ["fr"]}, {"defaultLanguage": "en-US"}, {"defaultFont": "bad"},
                     {"fonts": ["unknown"]}, {"audio": ["zh-CN"] * 2}, {"language": "en-US"}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                selection(opts, "T5", self.root)
        with self.assertRaisesRegex(ValueError, "T5/T5AI"):
            selection({}, "ESP32", self.root)
        with self.assertRaisesRegex(ValueError, "vendor-T5"):
            selection({}, "T5", self.assets)

    def test_reject_modified_asset(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            checked_input("", self.assets / "resources.json", "0" * 64)

    @patch("ci.packager.t5_resources.checked_input")
    def test_vendor_resources(self, read):
        def sample(url, local, digest):
            if url.endswith(".json"):
                return json.dumps({"strings": {"STANDBY": "Ready"}}).encode()
            suffix = url[-4:-2]
            return "".join(f"const char media_src_{k}_{suffix}[1] = {{0x01}};\n"
                           for k in ["prologue", *range(12)]).encode()

        read.side_effect = sample
        dest = self.root / "vendor"
        generate_resources(dest, "fixture")
        manifest = json.loads((dest / "resources.json").read_text())
        self.assertEqual(manifest["keys"], ["STANDBY"])
        self.assertEqual(len(manifest["fonts"]), 7)
        for locale in ("zh", "en"):
            alerts = (dest / f"alerts_{locale}.inc").read_text()
            self.assertEqual(alerts.count("static const uint8_t"), 13)
            self.assertEqual(alerts.count(".ts2.rodata.tuya_alerts"), 1)
            self.assertIn(f"media_src_prologue_{locale}", alerts)
        read.side_effect = lambda *args: sample(*args).replace(b"[1]", b"[2]")
        with self.assertRaisesRegex(ValueError, "audio length"):
            generate_resources(self.root / "broken", "fixture")

    @unittest.skipUnless(shutil.which("g++"), "requires a host C++ compiler")
    def test_runtime(self):
        settings = {"resources": {"languages": LANGUAGES, "fonts": FONTS,
                                  "defaultFont": FONTS[1], "audio": ["en-US"]}}
        flags = write_resources(settings, self.root, "T5", self.root)
        library = TOOLS.parent / "libraries/AIcomponents/src"
        for path in ("TuyaResources.h", "TuyaResources.cpp"):
            shutil.copy(library / path, self.root)
        for stub in ("TuyaAI.h", "lv_vendor.h", "ai_audio_player.h", "ai_ui_icon_font.h"):
            (self.root / stub).touch()
        for lang, suffix in (("en", ""), ("zh", "ZH")):
            (self.root / f"text_{lang}.inc").write_text(
                f'{{"STANDBY","Ready{suffix}"}}, {{"HOLD_TALK","Hold{suffix}"}},')
        alerts = ("prologue network_conn network_config network_conn_success network_conn_failed "
                  "network_reconfigure low_battery please_again long_press press_talk wakeup_chat free_chat ai")
        (self.root / "alerts_en.inc").write_text("".join(
            f"const uint8_t media_src_{name}_en[] = {{{i}}};\n"
            for i, name in enumerate(alerts.split(), 1)))
        fixture = Path(__file__).parent / "fixtures/t5_resources.cpp"
        binary = self.root / "test"
        subprocess.run(["g++", "-std=c++17", flags.strip(), "-I", self.root, fixture, "-o", binary],
                       check=True)
        subprocess.run([binary], cwd=self.root, check=True)
