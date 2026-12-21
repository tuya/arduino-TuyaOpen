import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packager.package_platform import PackagePlatform
from packager.package_platform_t5 import PackagePlatformT5


class PackagePlatformT5Test(unittest.TestCase):
    def test_get_include_flags_collects_tuyaopen_core_and_platform_paths(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            clone_path = root / "vendor-T5"
            package_info = SimpleNamespace(
                output_path=str(root),
                name="vendor-T5",
                build_app="apps/tuya.ai/your_chat_bot",
            )
            platform = PackagePlatformT5(package_info, str(root / "staging"))

            include_dirs = [
                "src/common/include",
                "src/components/ai/ai_agent/include",
                "tuyaopen-core/agent-core/port/include",
                "tuyaopen-core/iot-core/cloud",
                "tuyaopen-core/iot-core/schema",
                "platform/T5AI/tuyaos/tuyaos_adapter/include",
                "platform/T5AI/tuyaos/tuyaos_adapter/include/security",
                "platform/T5AI/tuyaos/tuyaos_adapter/include/utilities/include",
                "platform/T5AI/tuyaos/tuyaos_adapter/tuyaopen",
                "platform/T5AI/t5_os/ap/include",
                "platform/T5AI/t5_os/ap/middleware/driver/include",
                "apps/tuya.ai/your_chat_bot/.build/include",
            ]
            compile_command = " ".join(f"-I{clone_path / path}" for path in include_dirs)

            compile_commands_file = root / "compile_commands.json"
            compile_commands_file.write_text(json.dumps([{"command": compile_command}]))

            output_path = root / "output"
            output_path.mkdir()
            platform.get_include_flags(str(compile_commands_file), str(output_path))

            tuya_open_lines = (output_path / "include_tuya_open.txt").read_text().splitlines()
            self.assertEqual(
                tuya_open_lines,
                sorted(
                    [
                        "src/common/include",
                        "src/components/ai/ai_agent/include",
                        "tuyaopen-core/agent-core/port/include",
                        "tuyaopen-core/iot-core/cloud",
                        "tuyaopen-core/iot-core/schema",
                    ]
                ),
            )

            tkl_lines = (output_path / "include_tkl.txt").read_text().splitlines()
            self.assertEqual(
                tkl_lines,
                [
                    "platform/T5AI/tuyaos/tuyaos_adapter/tuyaopen/include/common",
                    "platform/T5AI/tuyaos/tuyaos_adapter/include",
                    "platform/T5AI/tuyaos/tuyaos_adapter/include/security",
                    "platform/T5AI/tuyaos/tuyaos_adapter/include/posix_compat",
                    "platform/T5AI/tuyaos/tuyaos_adapter/include/utilities/include",
                    "platform/T5AI/tuyaos/tuyaos_adapter/tuyaopen",
                ],
            )

            vendor_lines = (output_path / "include_vendor.txt").read_text().splitlines()
            self.assertEqual(
                vendor_lines,
                [
                    "platform/T5AI/t5_os/ap/include",
                    "platform/T5AI/t5_os/ap/middleware/driver/include",
                ],
            )

    def test_t5_compile_flags_force_include_tal_compat(self):
        flags_dir = Path(__file__).resolve().parents[1] / "data" / "t5" / "flags"
        for filename in ("c_flags.txt", "cpp_flags.txt"):
            tokens = (flags_dir / filename).read_text().split()
            self.assertIn("-include", tokens, filename)
            self.assertEqual(tokens[tokens.index("-include") + 1], "tal_compat.h", filename)

    def test_t5_build_uses_shared_export_environment(self):
        self.assertIs(PackagePlatformT5.build_platform, PackagePlatform.build_platform)

    def test_t5_vendor_config_pins_source_commit(self):
        config_path = Path(__file__).resolve().parents[1] / "package-config.json"
        config = json.loads(config_path.read_text())
        t5 = config["platforms"]["t5"]
        self.assertEqual(t5["sourceCommit"], config["platforms"]["esp32"]["sourceCommit"])
        self.assertRegex(t5["sourceCommit"], r"^[0-9a-f]{40}$")

    def test_t5_app_config_uses_current_kconfig_symbols(self):
        config_path = (
            Path(__file__).resolve().parents[1] / "config" / "t5" / "app_default.config"
        )
        content = config_path.read_text()
        for symbol in (
            "CONFIG_TUYA_T5AI_BOARD_LCD_35565=y",
            "CONFIG_TUYA_T5AI_BOARD_CAMERA=y",
            "CONFIG_ENABLE_LVGL_TP=y",
            "CONFIG_ENABLE_COMP_AI_AUDIO_CODEC_OPUS=y",
            "CONFIG_ENABLE_COMP_AI_PICTURE=y",
            "CONFIG_AI_AUDIO_OPUS_STACK_SIZE=28672",
        ):
            self.assertIn(symbol, content)
        for obsolete in (
            "CONFIG_TUYA_T5AI_BOARD_EX_MODULE_35565LCD",
            "CONFIG_ENABLE_EX_MODULE_CAMERA",
            "CONFIG_LVGL_ENABLE_TP",
            "CONFIG_ENABLE_TUYA_CODEC_OPUS",
        ):
            self.assertNotIn(obsolete, content)

    def test_t5_patch_targets_split_tuyaopen_layout(self):
        patch_path = Path(__file__).resolve().parents[1] / "data" / "t5" / "t5_platform.patch"
        content = patch_path.read_text()
        self.assertIn("src/components/ai/ai_audio/src/ai_audio_player.c", content)
        self.assertIn("src/components/ai/ai_skills/src/ai_skill.c", content)
        self.assertNotIn("apps/tuya.ai/ai_components/", content)


if __name__ == "__main__":
    unittest.main()
