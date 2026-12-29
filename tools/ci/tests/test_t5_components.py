import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
from ci.check_t5_ui import verify_symbols
from ci.packager.package_arduino import _ignore_patterns
from ci.packager.sdk_targets.t5 import check_platform
from sketch_version.components import component_flags
from sketch_version.sketch_version import sketch_version_write


class T5ComponentsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.libs = self.root / "libs"
        self.libs.mkdir()
        self.choices = {"BOT_UI_WECHAT": "libtuyaos.a", "BOT_UI_CHATBOT": "libtuya_ui_chatbot.a",
                        "BOT_UI_OLED": "libtuya_ui_oled.a"}
        self.manifest = self.root / "capabilities.json"
        self.manifest.write_text(json.dumps({"format": 1, "target": "t5",
                                             "components": {"TUYA_AI_UI": self.choices}}))
        for library in self.choices.values():
            (self.libs / library).touch()

    def test_sdk_target_is_ci_only(self):
        cfg = json.loads((TOOLS / "ci/package-config.json").read_text())["platforms"]["t5"]
        self.assertEqual(cfg["sdkTarget"], "arduino-t5")
        self.assertNotIn("buildApp", cfg)
        self.assertIn("ci", _ignore_patterns(TOOLS.parent)(TOOLS, ["ci", "prebuild.py"]))

    def test_abi_guard(self):
        header = self.root / "src/ai_components/ai_ui/include/ai_ui_manage.h"
        header.parent.mkdir(parents=True)
        header.write_text("incompatible callback layout")
        with self.assertRaisesRegex(ValueError, "ABI"):
            check_platform(self.root)

    def test_select_and_clear(self):
        path = self.root / "appConfig.json"
        output = self.root / "build"
        for name, link in [("BOT_UI_CHATBOT", "-ltuya_ui_chatbot"), ("BOT_UI_OLED", "-ltuya_ui_oled"),
                           ("BOT_UI_WECHAT", ""), ("BOT_UI_USER", ""), (None, "")]:
            path.write_text(json.dumps({"defines": {"TUYA_AI_UI": name}} if name else {}))
            self.assertTrue(sketch_version_write(path, output, "T5", self.root))
            self.assertEqual((output / "resourceLink.txt").read_text().strip(), link)
            flags = (output / "appBuildDefine.txt").read_text()
            if name:
                self.assertIn("-DTUYA_AI_UI=" + name, flags)
            else:
                self.assertNotIn("-DTUYA_AI_UI", flags)

    def test_reject_unknown_or_internal_choices(self):
        for values in ({"ENABLE_COMP_AI_AUDIO_CODEC_PCM": 1}, {"TUYA_AI_UI": "BOT_UI_UNKNOWN"},
                       {"TUYA_AI_UI": "BOT_UI_WECHAT -DBAD"}, {"TUYA_AI_UI": []}, None):
            with self.subTest(values=values), self.assertRaises(ValueError):
                component_flags(values, "T5", self.root)
        with self.assertRaises(ValueError):
            component_flags({"TUYA_AI_UI": "BOT_UI_CHATBOT"}, "esp32", self.root)
        with self.assertRaisesRegex(ValueError, "vendor-T5"):
            component_flags({"TUYA_AI_UI": "BOT_UI_CHATBOT"}, "T5", self.libs)
        (self.libs / "libtuya_ui_chatbot.a").unlink()
        with self.assertRaisesRegex(ValueError, "library"):
            component_flags({"TUYA_AI_UI": "BOT_UI_CHATBOT"}, "T5", self.root)

    def test_linked_firmware_must_have_one_selected_implementation(self):
        good = "01234 T ai_ui_chat_chatbot_register\n"
        with self.assertRaisesRegex(ValueError, "Opus"):
            verify_symbols(good, "CHATBOT")
        verify_symbols("", "USER")
        with self.assertRaisesRegex(ValueError, "Custom UI"):
            verify_symbols(good, "USER")
        good += "12345 D g_tuya_ai_encoder_opus\n"
        verify_symbols(good, "CHATBOT")
        verify_symbols("", "USER")
        with self.assertRaisesRegex(ValueError, "Custom UI"):
            verify_symbols(good, "USER")
        for bad in ("", good + "05678 T ai_ui_chat_wechat_register\n", good.replace(" T ", " U ")):
            with self.assertRaises(ValueError):
                verify_symbols(bad, "CHATBOT")
