"""Host checks against the same S3 PCM sources that the vendor build compiles."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from packager.sdk_targets import s3_chat

SDK = os.getenv("TUYAOPEN_SDK_ROOT")


class ProfileTests(unittest.TestCase):
    def test_only_raise_matching_send_buffer(self):
        text = ("CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP=y\nCONFIG_LWIP_TCP_MSS=1440\n"
                "CONFIG_LWIP_TCP_SND_BUF_DEFAULT=5760\nCONFIG_TCP_SND_BUF_DEFAULT=5760\n")
        self.assertEqual(s3_chat.tcp_config(text), text.replace("5760", "23040"))
        for value in ("1440", "5760", "=y"):
            with self.assertRaises(ValueError):
                s3_chat.tcp_config(text.replace(value, ""))

    def test_reject_non_breadboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / s3_chat.APP
            app.mkdir(parents=True)
            (app / "app_default.config").write_text("CONFIG_BOARD_CHOICE_OTHER=y\n")
            with self.assertRaises(ValueError):
                with s3_chat.pcm_profile(tmp):
                    self.fail("unexpected target")


@unittest.skipUnless(SDK and shutil.which("cc"), "set TUYAOPEN_SDK_ROOT and install cc")
class ChatRuntimeTests(unittest.TestCase):
    def compile_run(self, name, source):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / name
            binary.with_suffix(".c").write_text(re.sub(r'^#include .*$', '', source, flags=re.M))
            subprocess.run(["cc", "-std=c11", "-Werror=implicit-function-declaration", "-I", tmp,
                            HERE / "fixtures" / f"s3_chat_{name}.c", "-o", binary], check=True)
            subprocess.run([binary], timeout=10, check=True, cwd=tmp)

    def test_build_failure_restores_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = root / s3_chat.APP
            app.mkdir(parents=True)
            (app / "app_default.config").write_text("CONFIG_BOARD_CHOICE_BREAD_COMPACT_WIFI=y\n")
            ai = Path("src/components/ai")
            files = [s3_chat.INPUT, ai / "ai_audio/src/ai_audio_input.c"]
            files += [ai / f"ai_mode/src/ai_mode_{mode}.c" for mode in s3_chat.MODES]
            for path in files:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(SDK) / path, root / path)
            defaults = root / "platform/ESP32/tuya_open_sdk/sdkconfig_esp32s3_uart"
            defaults.parent.mkdir(parents=True)
            text = ("CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP=y\nCONFIG_LWIP_TCP_MSS=1440\n"
                    "CONFIG_LWIP_TCP_SND_BUF_DEFAULT=5760\nCONFIG_TCP_SND_BUF_DEFAULT=5760\n")
            defaults.write_text(text)
            base = defaults.with_name("sdkconfig_esp32s3")
            base.write_text(text)
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                with s3_chat.chat_build(root):
                    self.assertIn("CONFIG_LWIP_TCP_SND_BUF_DEFAULT=23040", defaults.read_text())
                    self.assertEqual(base.read_bytes(), defaults.read_bytes())
                    for path in files:
                        self.assertNotEqual((root / path).read_bytes(), (Path(SDK) / path).read_bytes())
                    raise RuntimeError("interrupted")
            self.assertEqual(defaults.read_text(), text)
            self.assertEqual(base.read_text(), text)
            for path in files:
                self.assertEqual((root / path).read_bytes(), (Path(SDK) / path).read_bytes())

    def test_modes(self):
        for mode in s3_chat.MODES:
            with self.subTest(mode=mode):
                path = Path(SDK) / f"src/components/ai/ai_mode/src/ai_mode_{mode}.c"
                code = s3_chat.mode_source(path.read_text())
                self.assertNotIn("tal_sw_timer_", code)
                code = code[code.index("#define MODE_STATE_CHANGE"):code.index(
                    f"static OPERATE_RET __ai_mode_{mode}_handle_event")]
                self.compile_run("mode", code.replace(f"__ai_mode_{mode}_", "mode_"))

    def test_input(self):
        code = s3_chat.pcm_source((Path(SDK) / s3_chat.INPUT).read_bytes()).decode()
        self.compile_run("input", code[:code.index("OPERATE_RET tuya_ai_input_init(")])
