import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packager.package_platform_esp32 import PackagePlatformEsp32, install_esp_tools, install_tyutool, vfs_config, verify_vfs


class PackagePlatformEsp32IncludeTest(unittest.TestCase):
    def test_s3_builds_chat_once_per_bus(self):
        from packager import package_platform_esp32 as esp
        with tempfile.TemporaryDirectory() as tmp:
            info = SimpleNamespace(chip="esp32s3", name="sdk", output_path=tmp, build_app=str(esp.s3_chat.APP))
            pkg = PackagePlatformEsp32(info, tmp)
            pkg.profiles = ["opi", "qspi", "none"]
            with patch.multiple(pkg, git_clone=lambda: True, set_platform_ini=lambda _: True,
                                archive_vendor=lambda _: True), \
                    patch.object(pkg, "build_platform", return_value=True) as build, \
                    patch.object(pkg, "copy_assets", return_value=True) as copy, \
                    patch.object(esp, "s3_config"), patch.object(esp, "verify_profile"), \
                    patch.object(esp.s3_chat, "chat_build") as chat, patch.object(esp.s3_chat, "remove_board") as remove, \
                    patch.object(esp.subprocess, "run"), patch.object(esp, "share_files") as share:
                self.assertTrue(pkg.package())
            root = Path(tmp, "tmp/sdk")
            self.assertEqual(build.call_count, 4)
            self.assertEqual([c.args[1] for c in chat.call_args_list], pkg.profiles)
            self.assertEqual([Path(c.args[0]) for c in copy.call_args_list], [root / ram for ram in pkg.profiles])
            self.assertEqual([c.args[1] for c in remove.call_args_list], [root / ram for ram in pkg.profiles])
            share.assert_called_once_with(root, pkg.profiles)

    def test_chat_build_failure_restores_target_and_generated_files(self):
        from packager.sdk_targets import s3_chat
        with tempfile.TemporaryDirectory() as tmp:
            info = SimpleNamespace(chip="esp32s3", name="sdk", output_path=tmp, build_app=str(s3_chat.APP))
            pkg = PackagePlatformEsp32(info, tmp)
            original = pkg.build_app_path, pkg.staging_path
            root = Path(pkg.clone_path)
            app = root / s3_chat.APP
            (app / "config").mkdir(parents=True)
            (Path(tmp) / "app_default.config").write_text("pcm")
            pkg.profiles = ["opi"]
            defaults = app / "app_default.config"
            defaults.write_text("original")
            lang = root / "src/components/ai/assets/include/lang_config.h"
            lang.parent.mkdir(parents=True)

            def fail(prepare_only=False):
                if prepare_only:
                    return True
                self.assertEqual(defaults.read_text(), "pcm")
                lang.write_text("generated")
                pkg.staging_path = "changed"
                raise RuntimeError("interrupted")

            with patch.object(s3_chat, "chat_build"), patch.object(pkg, "build_platform", side_effect=fail), \
                    patch("packager.package_platform_esp32.s3_config"):
                with self.assertRaisesRegex(RuntimeError, "interrupted"):
                    pkg.package_s3(root / "out")
            self.assertEqual((pkg.build_app_path, pkg.staging_path), original)
            self.assertEqual(defaults.read_text(), "original")
            self.assertFalse(lang.exists())

    def test_vfs_defaults_restored_after_failed_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            defaults = Path(tmp, "sdkconfig_esp32c2")
            original = b"CONFIG_OTHER=y\n# CONFIG_VFS_SUPPORT_IO is not set\n"
            defaults.write_bytes(original)
            with self.assertRaises(RuntimeError):
                with vfs_config(defaults):
                    self.assertIn("CONFIG_VFS_SUPPORT_IO=y", defaults.read_text())
                    self.assertIn("CONFIG_VFS_SUPPORT_DIR=y", defaults.read_text())
                    raise RuntimeError("failed build")
            self.assertEqual(defaults.read_bytes(), original)
            for bad in ("", original.decode() * 2, "CONFIG_VFS_SUPPORT_IO=y"):
                defaults.write_text(bad)
                with self.assertRaises(ValueError), vfs_config(defaults):
                    self.fail("Unexpected upstream defaults")

    @patch("subprocess.check_output")
    def test_vfs_requires_config_and_real_directory_symbols(self, nm):
        with tempfile.TemporaryDirectory() as tmp:
            header = Path(tmp, "sdkconfig.h")
            header.write_text("#define CONFIG_VFS_SUPPORT_IO 1\n")
            lib = Path(tmp, "libvfs.a")
            with self.assertRaisesRegex(ValueError, "SUPPORT_DIR"):
                verify_vfs(header, lib)
            header.write_text(header.read_text() + "#define CONFIG_VFS_SUPPORT_DIR 1\n")
            nm.return_value = "0000 T mkdir\n0000 T opendir\n0000 T readdir\n0000 T esp_vfs_closedir\n"
            with self.assertRaisesRegex(ValueError, "closedir"):
                verify_vfs(header, lib)
            nm.return_value += "0000 T closedir\n"
            verify_vfs(header, lib)

    def test_release_requires_all_tyutool_hosts_and_restores_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, tools = Path(tmp, "uploaders"), Path(tmp, "packager-tools")
            for host in ("linux", "windows", "mac/arm64", "mac/x86_64"):
                folder = Path(tmp, "input", host)
                folder.mkdir(parents=True)
                (folder / ("esptool.exe" if host == "windows" else "esptool")).write_bytes(b"exe")
                (bundle / host).mkdir(parents=True)
                name = "tyutool_cli.exe" if host == "windows" else "tyutool_cli"
                for file in (name, "tyutool-LICENSE.txt", "tyutool-NOTICE.txt"):
                    (bundle / host / file).write_text(host)
            install_esp_tools(Path(tmp, "input"), bundle, tools)
            self.assertEqual((tools / "windows/tyutool_cli.exe").read_text(), "windows")
            for host in ("linux", "mac/arm64", "mac/x86_64"):
                self.assertTrue(os.access(tools / host / "tyutool_cli", os.X_OK))
                self.assertTrue(os.access(tools / host / "esptool", os.X_OK))
            (bundle / "mac/arm64/tyutool_cli").unlink()
            with self.assertRaises(FileNotFoundError):
                install_tyutool(bundle, tools)

    def test_candidate_needs_windows_and_linux_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, tools = Path(tmp, "uploaders"), Path(tmp, "tools")
            for host in ("linux", "windows"):
                (tools / host).mkdir(parents=True)
                (bundle / host).mkdir(parents=True)
                name = "tyutool_cli.exe" if host == "windows" else "tyutool_cli"
                for filename in (name, "tyutool-LICENSE.txt", "tyutool-NOTICE.txt"):
                    (bundle / host / filename).write_text(host)
            install_tyutool(bundle, tools, hosts=("linux", "windows"))
            with self.assertRaises(FileNotFoundError):
                install_tyutool(bundle, tools)
            (bundle / "windows/tyutool_cli.exe").unlink()
            with self.assertRaises(FileNotFoundError):
                install_tyutool(bundle, tools, hosts=("linux", "windows"))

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
        self.assertEqual(esp32["version"], "0.0.12")
        self.assertRegex(esp32["sourceCommit"], r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
