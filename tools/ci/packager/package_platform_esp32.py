# -*- coding: utf-8 -*-

from contextlib import contextmanager
import logging
import re
import os
import shutil
import json
import shlex
import subprocess
import sys
from pathlib import Path

from .package_platform import PackagePlatform
from .sdk_targets import s3_chat
from .s3_profiles import share_files, s3_config, verify_profile, verify_usb_uart


RELEASE_HOSTS = ("linux", "windows", "mac/arm64", "mac/x86_64")
COMPILE_HOSTS = ("linux", "windows")


@contextmanager
def vfs_config(defaults):
    """Enable VFS in the private platform checkout before ESP-IDF builds its archives."""
    original = defaults.read_bytes()
    config = original.decode("utf-8")
    disabled = "# CONFIG_VFS_SUPPORT_IO is not set"
    if config.splitlines().count(disabled) != 1 or "CONFIG_VFS_SUPPORT_DIR" in config:
        raise ValueError(f"Unexpected VFS defaults in {defaults}")
    try:
        defaults.write_text(config.replace(disabled, "CONFIG_VFS_SUPPORT_IO=y\nCONFIG_VFS_SUPPORT_DIR=y"))
        yield
    finally:
        defaults.write_bytes(original)


def verify_vfs(header, library):
    config = header.read_text()
    for key in ("CONFIG_VFS_SUPPORT_IO", "CONFIG_VFS_SUPPORT_DIR"):
        if not re.search(rf"^#define\s+{key}\s+1\b", config, re.M):
            raise ValueError(f"Missing {key} in {header}")
    # The TKL calls POSIX names. Check that libvfs provides them directly,
    # so the linker cannot silently fall back to newlib's ENOSYS stubs.
    symbols = subprocess.check_output(["nm", "-g", "--defined-only", library], text=True)
    defined = set(re.findall(r"^\S+ T (\w+)$", symbols, re.M))
    missing = {"mkdir", "opendir", "readdir", "closedir"} - defined
    if missing:
        raise ValueError(f"Missing VFS functions in {library}: {sorted(missing)}")


def install_tyutool(source, tools, *, hosts=RELEASE_HOSTS):
    for host in hosts:
        folder = source / host
        binary = "tyutool_cli.exe" if host == "windows" else "tyutool_cli"
        for name in (binary, "tyutool-LICENSE.txt", "tyutool-NOTICE.txt"):
            if not (folder / name).stat().st_size:
                raise ValueError(f"Empty TyuTool artifact: {host}/{name}")
            shutil.copy2(folder / name, tools / host / name)
        # GitHub artifact downloads do not preserve executable bits.
        (tools / host / binary).chmod(0o755)


def install_esp_tools(source, bundle, tools, *, hosts=RELEASE_HOSTS):
    shutil.copytree(source, tools,
                    ignore=shutil.ignore_patterns("espefuse*", "espsecure*", "esp_rfc2217_server*"))
    for host in RELEASE_HOSTS:
        binary = tools / host / ("esptool.exe" if host == "windows" else "esptool")
        binary.chmod(0o755)
    install_tyutool(bundle, tools, hosts=hosts)


class PackagePlatformEsp32(PackagePlatform):
    SDK_INCLUDE_PREFIXES = ("src/", "tuyaopen-core/")

    def copy_from_string(self, input_str, output_lib_path):
        tmp_list = [x for x in input_str.split() if x]
        lib_fragments = sorted(set(lib for lib in tmp_list if lib.endswith(".a")))

        remove_lib_list = ["libtuyaapp.a"]
        rename_lib_dict = {
            "esp-idf/mbedtls/mbedtls/library/libmbedtls.a": "libmbedtls_library.a"
        }

        output_libs = {}
        for lib_fragment in lib_fragments:
            full_lib_path = lib_fragment
            if lib_fragment.startswith("esp-idf/"):
                full_lib_path = os.path.normpath(
                    os.path.join(self.vendor_path, "tuya_open_sdk", "build", lib_fragment)
                )
            output_lib_name = os.path.basename(lib_fragment)
            if output_lib_name in remove_lib_list:
                continue
            for rename_key, new_name in rename_lib_dict.items():
                if rename_key in lib_fragment:
                    output_lib_name = new_name
                    break
            if output_lib_name in output_libs:
                raise ValueError(f"Duplicate ESP-IDF library {output_lib_name}")
            output_libs[output_lib_name] = full_lib_path

        for out_name, src_path in output_libs.items():
            if not os.path.exists(src_path):
                raise FileNotFoundError(src_path)
            shutil.copy2(src_path, os.path.join(output_lib_path, out_name))
        return True

    def copy_from_link_path(self, input_str, output_path):
        # Resolve the target-specific BT, ROM and RISC-V directories at
        # package time. Only ship linker inputs, never absolute build paths.
        for flag in shlex.split(input_str):
            if not flag.startswith("-L"):
                continue
            folder = Path(flag[2:])
            if not folder.is_dir():
                raise FileNotFoundError(folder)
            for src in folder.iterdir():
                if src.suffix in (".a", ".ld") and src.is_file():
                    dst = Path(output_path, src.name)
                    if dst.exists() and dst.read_bytes() != src.read_bytes():
                        raise ValueError(f"Conflicting linker inputs: {src.name}")
                    if not dst.exists():
                        shutil.copy2(src, dst)

    def get_libs_flags(self, input_str, output_file):
        link_txt_lists = [x for x in input_str.split() if x]

        remove_lib_list = ["libtuyaapp.a"]
        for remove_lib in remove_lib_list:
            link_txt_lists = [x for x in link_txt_lists if remove_lib not in x]

        # IDF also emits -L "absolute/path" for managed components.
        # Their archives have already been copied from LINK_LIBRARIES.
        tokens = iter(link_txt_lists[2:])
        lib_list = []
        for flag in tokens:
            if flag == "-L":
                next(tokens)
            elif not flag.startswith("-L"):
                lib_list.append(flag)

        rename_lib_dict = {
            "esp-idf/mbedtls/mbedtls/library/libmbedtls.a": "libmbedtls_library.a"
        }
        write_lib_list = []
        for lib in lib_list:
            tmp_name = os.path.basename(lib)
            for rename_key, new_name in rename_lib_dict.items():
                if rename_key in lib:
                    tmp_name = new_name
                    break
            if tmp_name.endswith(".a"):
                write_lib_list.append(f"-l{tmp_name[3:-2]}")
            else:
                write_lib_list.append(tmp_name)

        one_line = False
        with open(output_file, "w") as f:
            for lib in write_lib_list:
                lib_stripped = lib.strip()
                if lib_stripped == "-u":
                    one_line = True
                else:
                    one_line = False
                f.write(f"{lib_stripped} " if one_line else f"{lib_stripped}\n")
        return True

    def get_ld_flags(self, build_ninja_path, output_file):
        ld_flags_list = []
        with open(build_ninja_path, "r") as f:
            for line in f:
                if "LINK_FLAGS" in line:
                    ld_flags_list = [x for x in line.split() if x]
                    break

        ld_flags_list = ld_flags_list[2:]
        ld_flags_list.insert(0, "-Wno-frame-address")
        if self.package_info.chip in ("esp32", "esp32s3"):
            ld_flags_list.insert(0, "-mlongcalls")
        ld_flags_list = [x for x in ld_flags_list if "-Wl,--Map=" not in x]

        one_line = False
        with open(output_file, "w") as f:
            for ld_flag in ld_flags_list:
                l_stripped = ld_flag.strip()
                if l_stripped == "-T":
                    one_line = True
                else:
                    one_line = False
                f.write(f"{l_stripped} " if one_line else f"{l_stripped}\n")
        return True

    def get_include_flags(self, compile_commands_file, output_path):
        with open(compile_commands_file, "r") as f:
            compile_json = json.load(f)
            compile_commands = compile_json[0]["command"]

        compile_list = [x for x in compile_commands.split(" ") if x]
        include_list = list(set(
            item[2:].replace(self.clone_path + "/", "")
            for item in compile_list if item.startswith("-I")
        ))

        tuya_open_include_list = sorted(
            x for x in include_list if x.startswith(self.SDK_INCLUDE_PREFIXES)
        )
        with open(os.path.join(output_path, "include_tuya_open.txt"), "w") as f:
            f.write("\n".join(tuya_open_include_list) + "\n")

        # The platform copy of tuya_cloud_types.h lacks legacy types such as
        # CHAR_T; this copy must win when the headers are resolved.
        explicit_tkl_includes = [
            "platform/ESP32/tuya_open_sdk/tuyaos_adapter/tuyaopen/include/common",
            "platform/ESP32/tuya_open_sdk/build/config",
            "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include",
            "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include/security",
        ]
        # ESP-IDF's lwIP wrapper and the real lwIP headers must be found before
        # tuyaos_adapter's sockets.h wrapper, otherwise the same BSD wrappers
        # are defined twice.
        lwip_priority_includes = [
            "platform/ESP32/esp-idf/components/lwip/include",
            "platform/ESP32/esp-idf/components/lwip/lwip/src/include",
        ]
        tuyaos_adapter_include_list = sorted(
            x for x in include_list
            if x.startswith("platform/ESP32/tuya_open_sdk/tuyaos_adapter/")
            and x not in explicit_tkl_includes
        )
        with open(os.path.join(output_path, "include_tkl.txt"), "w") as f:
            for item in lwip_priority_includes + explicit_tkl_includes:
                f.write(f"{item}\n")
            for item in tuyaos_adapter_include_list:
                f.write(f"{item}\n")

        # Some common Arduino libraries use the legacy flat FreeRTOS include
        # names. ESP-IDF exposes them under the freertos/ prefix.
        explicit_vendor_includes = [
            "platform/ESP32/esp-idf/components/freertos/FreeRTOS-Kernel/include/freertos",
        ]
        vendor_include_list = sorted(set(
            explicit_vendor_includes + [
                x for x in include_list if x.startswith("platform/ESP32/esp-idf/")
            ]
        ))
        with open(os.path.join(output_path, "include_vendor.txt"), "w") as f:
            f.write("\n".join(vendor_include_list) + "\n")
        return True

    def copy_assets(self, output_tmp_path, *, archive=True):
        build_ninja_path = os.path.join(
            self.clone_path, "platform", "ESP32", "tuya_open_sdk", "build", "build.ninja"
        )
        if not os.path.exists(build_ninja_path):
            logging.error(f"Can't find {build_ninja_path}")
            return False

        link_info = ""
        with open(build_ninja_path, "r") as f:
            for line in f:
                if "LINK_LIBRARIES" in line:
                    link_info = line.strip()
                    break
        if not link_info:
            logging.error("Can't find LINK_LIBRARIES in build.ninja")
            return False

        output_lib_path = os.path.join(output_tmp_path, "libs")
        if os.path.exists(output_lib_path):
            shutil.rmtree(output_lib_path)
        os.makedirs(output_lib_path)
        self.copy_from_string(link_info, output_lib_path)
        verify_vfs(Path(build_ninja_path).parent / "config/sdkconfig.h", Path(output_lib_path, "libvfs.a"))

        link_path = ""
        with open(build_ninja_path, "r") as f:
            for line in f:
                if "LINK_PATH" in line:
                    link_path = line.strip()
                    break
        if link_path:
            self.copy_from_link_path(link_path, output_lib_path)

        self.staging_path = os.path.join(self.build_app_path, ".build", "arduino")
        os.makedirs(self.staging_path, exist_ok=True)
        self.copy_after_delete(
            os.path.join(self.data_path, "flags"),
            os.path.join(self.staging_path, "flags"),
        )

        libs_flags_file = os.path.join(self.staging_path, "flags", "libs_flags.txt")
        self.get_libs_flags(link_info, libs_flags_file)

        ld_flags_file = os.path.join(self.staging_path, "flags", "ld_flags.txt")
        self.get_ld_flags(build_ninja_path, ld_flags_file)

        compile_commands_file = os.path.join(
            self.vendor_path, "tuya_open_sdk", "build", "compile_commands.json"
        )
        if not os.path.exists(compile_commands_file):
            logging.error(f"Can't find {compile_commands_file}")
            return False

        staging_includes = os.path.join(self.staging_path, "includes")
        os.makedirs(staging_includes, exist_ok=True)
        self.get_include_flags(compile_commands_file, staging_includes)

        include_ignore = None
        if Path(self.build_app_path) == Path(self.clone_path) / s3_chat.APP:
            s3_chat.add_chat_headers(self.clone_path, self.staging_path)
            # LVGL and the AI fonts are compiled into the SDK already.
            include_ignore = shutil.ignore_patterns(".git", "tests", "demos", "examples", "docs",
                                                    "*.c", "*.cpp", "*.py", "*.png", "*.jpg", "*.ttf")
        chip = self.package_info.chip
        flags = Path(self.staging_path, "flags")
        if chip.startswith("esp32c"):
            march = next(x for x in Path(ld_flags_file).read_text().split() if x.startswith("-march="))
            for lang in ("c", "cpp", "S"):
                path = flags / f"{lang}_flags.txt"
                path.write_text(path.read_text().replace("-mlongcalls", march))
        # One copy of esptool for the entire platform, supplied by vendor-esp32.
        tools = Path(output_tmp_path, "packager-tools")
        if chip == "esp32":
            install_esp_tools(Path(self.data_path, "packager-tools"), self.tyutool_dir, tools,
                              hosts=self.uploader_hosts)
        tools.mkdir(exist_ok=True)
        self.prepare_images(tools)
        return self.copy_tuya_open(output_tmp_path, archive=archive, include_ignore=include_ignore)

    def prepare_images(self, tools):
        sdk = Path(self.vendor_path, "tuya_open_sdk")
        build = sdk / "build"
        flash = json.loads((build / "flasher_args.json").read_text())
        chip = flash["extra_esptool_args"]["chip"]
        if chip != self.package_info.chip:
            raise ValueError(f"Built {chip}, expected {self.package_info.chip}")
        for key in ("bootloader", "otadata"):
            src = build / flash[key]["file"]
            shutil.copy2(src, tools / src.name)
        # Preserve revision limits and flash frequency from the actual IDF build.
        with (build / "build.ninja").open() as f:
            recipe = next(line for line in f if f"--chip {chip} elf2image " in line)
        args = shlex.split(recipe.split(" elf2image ", 1)[1].split(" -o ", 1)[0])
        offsets = {k: int(flash[k]["offset"], 0) for k in ("bootloader", "partition-table", "app", "otadata")}
        generator = Path(self.vendor_path, "esp-idf/components/partition_table/gen_esp32part.py")
        for size in self.flash_sizes:
            table = tools / f"partitions_{size}M.bin"
            subprocess.run([sys.executable, str(generator), "--flash-size", f"{size}MB",
                            "--offset", str(offsets["partition-table"]),
                            str(sdk / f"partitions_{size}M.csv"), str(table)], check=True)
            if flash["flash_settings"]["flash_size"] == f"{size}MB":
                if table.read_bytes() != (build / flash["partition-table"]["file"]).read_bytes():
                    raise ValueError("Default partition table does not match the SDK build")
        metadata = dict(chip=chip, offsets=offsets, elf2image=args, sizes=self.flash_sizes)
        (tools / "flash.json").write_text(json.dumps(metadata, indent=2) + "\n")

    def package(self, *, compile_only=False):
        self.vendor_path = os.path.join(self.clone_path, "platform", "ESP32")
        if self.package_info.chip == "esp32":
            bundle = os.getenv("TYUTOOL_BUNDLE")
            if bundle:
                self.uploader_hosts = COMPILE_HOSTS if compile_only else RELEASE_HOSTS
                self.tyutool_dir = Path(bundle)
            else:
                self.uploader_hosts = ("linux",)
                if compile_only or os.getenv("GITHUB_ACTIONS") == "true":
                    raise ValueError("CI requires a TYUTOOL_BUNDLE")
                logging.warning("Local Linux-only TyuTool build. Set TYUTOOL_BUNDLE for distribution.")
                self.tyutool_dir = Path(self.package_info.output_path, "tyutool")
                builder = Path(__file__).resolve().parents[1] / "tyutool" / "build.py"
                subprocess.run([sys.executable, builder, self.tyutool_dir], check=True)

        if not self.git_clone():
            return False

        output = Path(self.package_info.output_path, "tmp", self.package_info.name)
        if output.exists():
            shutil.rmtree(output)
        output.mkdir(parents=True)
        # Fetch the SDK's pinned platform before editing its IDF defaults.
        ini = os.path.join(self.config_path, "app_default.config")
        if not self.set_platform_ini(ini) or not self.build_platform(prepare_only=True):
            return False
        if self.package_info.chip != "esp32s3":
            defaults = Path(self.vendor_path, "tuya_open_sdk", f"sdkconfig_{self.package_info.chip}")
            with vfs_config(defaults):
                return self.build_and_copy(output)

        # Use a generic profile as the baseline for shared headers. The OPI
        # UART profile also includes AI and is compiled exactly once.
        profiles = sorted(self.profiles, key=lambda pair: pair == ("opi", "uart"))
        for ram, console in profiles:
            logging.info("Building S3 with %s PSRAM and %s console", ram, console)
            destination = output / ram / console
            destination.mkdir(parents=True)
            with s3_config(self.clone_path, ram, console):
                if (ram, console) == ("opi", "uart"):
                    if not self.build_chat(destination):
                        return False
                elif not self.build_and_copy(destination, archive=False):
                    return False
                verify_profile(destination, ram, console)
                if console == "usb":
                    verify_usb_uart(destination / "libs/libtuyaos_adapter.a")
        share_files(output, profiles)
        return self.archive_vendor(str(output))

    def build_chat(self, output):
        original = self.build_app_path, self.staging_path
        app = Path(self.clone_path) / s3_chat.APP
        # The SDK also regenerates a tracked language header during AI builds.
        files = (app / "app_default.config", Path(self.clone_path) / "src/components/ai/assets/include/lang_config.h")
        previous = {f: f.read_bytes() if f.exists() else None for f in files}
        self.build_app_path = str(app)
        try:
            config = app / "config/ESP32S3_BREAD_COMPACT_WIFI.config"
            if not self.set_platform_ini(config):
                return False
            with s3_chat.chat_build(self.clone_path):
                if not self.build_platform() or not self.copy_assets(str(output), archive=False):
                    return False
            verify_profile(output, "opi", "uart")
            s3_chat.isolate_board(self.clone_path, output)
            # Run against the pinned sources after the temporary patches are restored.
            if not shutil.which("cc"):
                raise RuntimeError("S3 PCM regression tests require a host C compiler")
            tests = Path(__file__).resolve().parents[1] / "tests"
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(tests),
                            "-p", "test_s3_chat.py", "-v"], check=True,
                           env=dict(os.environ, TUYAOPEN_SDK_ROOT=str(Path(self.clone_path).resolve())))
            return True
        finally:
            self.build_app_path, self.staging_path = original
            for path, data in previous.items():
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(data)

    def build_and_copy(self, output, *, archive=True):
        ini = os.path.join(self.config_path, "app_default.config")
        return (self.set_platform_ini(ini) and self.build_platform()
                and self.copy_assets(str(output), archive=archive))
