import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packager.package_platform_esp32 import PackagePlatformEsp32


class PackagePlatformEsp32IncludeTest(unittest.TestCase):
    def test_get_include_flags_collects_tuyaopen_core_and_platform_paths(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            clone_path = root / "vendor-esp32"
            package_info = SimpleNamespace(
                output_path=str(root),
                name="vendor-esp32",
                build_app="apps/tuya_cloud/switch_demo",
            )
            platform = PackagePlatformEsp32(package_info, str(root / "staging"))

            include_dirs = [
                "src/common/include",
                "src/system/include",
                "tuyaopen-core/iot-core/cloud",
                "tuyaopen-core/iot-core/schema",
                "tuyaopen-core/port/tuyaopen/interface",
                "tuyaopen-core/third_party/cJSON",
                "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include/system",
                "platform/ESP32/tuya_open_sdk/tuyaos_adapter/tuyaopen/include/common",
                "platform/ESP32/esp-idf/components/foo/include",
                "apps/tuya_cloud/switch_demo/src",
                "boards/ESP32/ESP32-S3",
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
                        "src/system/include",
                        "tuyaopen-core/iot-core/cloud",
                        "tuyaopen-core/iot-core/schema",
                        "tuyaopen-core/port/tuyaopen/interface",
                        "tuyaopen-core/third_party/cJSON",
                    ]
                ),
            )

            tkl_lines = (output_path / "include_tkl.txt").read_text().splitlines()
            self.assertEqual(
                tkl_lines,
                [
                    "platform/ESP32/esp-idf/components/lwip/include",
                    "platform/ESP32/esp-idf/components/lwip/lwip/src/include",
                    "platform/ESP32/tuya_open_sdk/tuyaos_adapter/tuyaopen/include/common",
                    "platform/ESP32/tuya_open_sdk/build/config",
                    "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include",
                    "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include/security",
                    "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include/system",
                ],
            )

            vendor_lines = (output_path / "include_vendor.txt").read_text().splitlines()
            self.assertEqual(
                vendor_lines,
                [
                    "platform/ESP32/esp-idf/components/foo/include",
                    "platform/ESP32/esp-idf/components/freertos/FreeRTOS-Kernel/include/freertos",
                ],
            )

    def test_esp32_compile_flags_force_include_tal_compat(self):
        flags_dir = Path(__file__).resolve().parents[1] / "data" / "esp32" / "flags"
        for filename in ("c_flags.txt", "cpp_flags.txt"):
            tokens = (flags_dir / filename).read_text().split()
            self.assertIn("-include", tokens, filename)
            self.assertEqual(tokens[tokens.index("-include") + 1], "tal_compat.h", filename)

    def test_esp32_vendor_config_uses_new_version_and_pinned_source_commit(self):
        config_path = Path(__file__).resolve().parents[1] / "package-config.json"
        config = json.loads(config_path.read_text())
        esp32 = config["platforms"]["esp32"]
        self.assertTrue(esp32["enabled"])
        self.assertEqual(esp32["version"], "0.0.9")
        self.assertRegex(esp32["sourceCommit"], r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
