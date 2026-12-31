# -*- coding: utf-8 -*-

import os
import shutil
import logging
import re
from pathlib import Path
import subprocess
import tarfile
import tempfile

from .package_handler import PackageHandler


class PackagePlatform:
    """Base class for platform-specific vendor SDK packaging."""

    def __init__(self, package_info, data_path, config_path=None):
        self.package_info = package_info
        self.clone_path = os.path.join(self.package_info.output_path, self.package_info.name)
        self.data_path = data_path
        self.config_path = config_path or data_path
        self.staging_path = data_path
        self.build_app_path = os.path.join(self.clone_path, self.package_info.build_app)
        self.handler = PackageHandler()

    def git_clone(self):
        logging.debug(f"Clone path: {self.clone_path}")
        if not self.handler.git_clone(
            self.package_info.source_repo,
            self.package_info.source_branch,
            self.clone_path,
            force_update=True,
            git_commit=getattr(self.package_info, "source_commit", None),
        ):
            return False
        logging.info(f"Clone {self.package_info.source_repo} success")
        return True

    def init_submodules(self):
        try:
            subprocess.run(
                ["git", "-C", self.clone_path, "submodule", "update", "--init", "--recursive"],
                check=True,
                capture_output=True,
                text=True,
            )
            logging.info("Submodule update completed")
            return True
        except subprocess.CalledProcessError as e:
            logging.error(f"Submodule update failed: {e.stderr}")
            return False

    def set_platform_ini(self, ini_file):
        if not os.path.exists(ini_file):
            logging.error(f"INI file not found: {ini_file}")
            return False

        app_ini_file = os.path.join(
            self.build_app_path, "app_default.config"
        )
        if os.path.exists(app_ini_file):
            os.remove(app_ini_file)
        shutil.copy2(ini_file, app_ini_file)
        logging.info(f"Copy {ini_file} to {app_ini_file}")
        return True

    def build_platform(self, *, prepare_only=False):
        tos = os.path.join(self.clone_path, "tos.py")
        if not os.path.exists(tos):
            logging.error(f"tos.py not found: {tos}")
            return False

        requirements = os.path.join(self.clone_path, "requirements.txt")
        if os.path.exists(requirements):
            subprocess.run(
                ["pip", "install", "-r", requirements],
                capture_output=True,
                text=True,
            )

        work_dir = self.build_app_path

        build_lines = []
        try:
            process = subprocess.Popen(
                [
                    "bash",
                    "-c",
                    'source "$1/export.sh" || exit $?; '
                    '"$OPEN_SDK_PYTHON" "$1/tos.py" clean -f || true; '
                    'exec "$OPEN_SDK_PYTHON" "$1/tos.py" build "${@:2}"',
                    "package-platform-build",
                    self.clone_path,
                    *(["--prepare-only"] if prepare_only else []),
                ],
                cwd=work_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            with process.stdout:
                for line in process.stdout:
                    build_lines.append(line.rstrip())
                    logging.debug(f"[BUILD] {line.rstrip()}")
            process.wait()
            logging.info("Build cache cleaned")

            if process.returncode != 0:
                logging.error(f"Build failed with return code: {process.returncode}")
                logging.error("--- Last 50 lines of build output ---")
                for line in build_lines[-50:]:
                    logging.error(f"[BUILD] {line}")
                return False
        except Exception as e:
            logging.error(f"Build error: {e}")
            return False

        return True

    def copy_libs(self, libs_list_file, output_path, prefix=None):
        if not os.path.exists(libs_list_file):
            logging.error(f"Libs list file not exists: {libs_list_file}")
            return False

        libs_list = self.handler.add_prefix_to_list(libs_list_file, prefix)
        result = True
        for lib in libs_list:
            if not os.path.exists(lib):
                logging.error(f"Lib not exists: {lib}")
                result = False
                continue
            shutil.copy2(lib, output_path)
            logging.debug(f"Copy {lib} to {output_path}")
        return result

    def copy_after_delete(self, src, dst):
        if not os.path.exists(src):
            logging.error(f"Src path not exists: {src}")
            return False

        if os.path.exists(dst):
            if os.path.isdir(src):
                shutil.rmtree(dst)
            else:
                os.remove(dst)

        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
        return True

    def copy_include_dir_from_file(self, src_file, dst, *, ignore=None):
        if not os.path.exists(src_file):
            logging.error(f"Src file not exists: {src_file}")
            return False

        chip = self.package_info.chip
        chip_case_map = {
            "t2": ("platform/t2/", "platform/T2/"),
            "t3": ("platform/t3/", "platform/T3/"),
            "ln882h": ("platform/ln882h/", "platform/LN882H/"),
            "esp32": ("platform/esp32/", "platform/ESP32/"),
        }

        with open(src_file, "r") as f:
            include_dirs = [line.rstrip() for line in f if line.strip()]

        for original_include_dir in include_dirs:
            include_dir = original_include_dir

            if chip in chip_case_map:
                old, new = chip_case_map[chip]
                if include_dir.startswith(old):
                    include_dir = include_dir.replace(old, new, 1)

            src_dir = os.path.normpath(os.path.join(self.clone_path, include_dir))
            if not os.path.exists(src_dir):
                logging.warning(f"Include dir not exists: {src_dir}")
                continue

            dst_dir = os.path.join(dst, original_include_dir)
            try:
                shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True, ignore=ignore)
                logging.debug(f"Copy {src_dir} to {dst_dir}")
            except Exception as e:
                logging.error(f"Copy {src_dir} to {dst_dir} failed: {e}")
                return False

        return True

    def copy_include_file(self, src_file, dst, prefix=None):
        if not os.path.exists(src_file):
            logging.error(f"Src file not exists: {src_file}")
            return False

        output_list = []
        with open(src_file, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    if prefix is not None:
                        line = prefix + line
                    output_list.append(line)

        with open(dst, "w") as f:
            f.write("\n".join(output_list))
        return True

    def copy_tuya_kconfig(self, output_path):
        chip = self.package_info.chip
        tuya_kconfig = os.path.join(
            self.build_app_path, ".build", "include", "tuya_kconfig.h"
        )
        if chip.startswith("esp32"):
            tuya_kconfig_output = os.path.join(
                output_path, "platform", "ESP32", "tuya_open_sdk", "tuyaos_adapter", "include", "tuya_kconfig.h"
            )
        else:
            tuya_kconfig_output = os.path.join(
                output_path, "platform", chip, "tuyaos", "tuyaos_adapter", "include", "tuya_kconfig.h"
            )

        os.makedirs(os.path.dirname(tuya_kconfig_output), exist_ok=True)

        if os.path.exists(tuya_kconfig):
            self.copy_after_delete(tuya_kconfig, tuya_kconfig_output)
        elif chip == "T5AI" or chip.startswith("esp32"):
            raise FileNotFoundError(tuya_kconfig)
        else:
            sdkconfig_path = os.path.join(
                self.clone_path, "platform", chip, "t3_os", "tuya_build", "bk7236",
                "config", "sdkconfig.h",
            )
            if os.path.exists(sdkconfig_path):
                shutil.copy2(sdkconfig_path, tuya_kconfig_output)
                logging.info(f"Copy {sdkconfig_path} to {tuya_kconfig_output}")
            else:
                logging.warning(f"tuya_kconfig.h not found")

    @staticmethod
    def strip_app_defines(output_path):
        # Run after all include copies, including platform-specific overrides.
        pattern = re.compile(
            r"^[ \t]*#[ \t]*define[ \t]+(?:PROJECT_NAME|PROJECT_VERSION|TUYA_PRODUCT_ID|TUYA_PID|PID)"
            r"(?=[ \t]|$).*?(?<!\\)$", re.MULTILINE | re.DOTALL
        )
        guards = re.compile(
            r"^[ \t]*#[ \t]*ifndef[ \t]+(?:PROJECT_NAME|PROJECT_VERSION|TUYA_PRODUCT_ID|TUYA_PID|PID)"
            r"[ \t]*\n\s*#[ \t]*endif[ \t]*$", re.MULTILINE
        )
        products = set()
        for header in Path(output_path).rglob("tuya_kconfig.h"):
            content = header.read_text(encoding="utf-8")
            products.update(re.findall(r'^\s*#\s*define\s+(?:TUYA_PRODUCT_ID|TUYA_PID)\s+"([^"]+)"', content, re.M))
            header.write_text(guards.sub("", pattern.sub("", content)), encoding="utf-8")
        return products

    @staticmethod
    def verify_vendor_archive(filename, products):
        """Check what the installer receives, including prebuilt SDK targets."""
        forbidden = re.compile(rb"(?:^[ \t]*#[ \t]*define[ \t]+|(?:^|\s)-D[ \t]*)"
                               rb"(TUYA_PRODUCT_ID|PROJECT_VERSION)\b", re.M)
        literals = [p.encode() + b"\0" for p in products]
        with tarfile.open(filename, "r:bz2") as archive:
            for member in archive:
                if not member.isfile():
                    continue
                suffix = Path(member.name).suffix.lower()
                if suffix in {".h", ".hpp", ".inc", ".txt", ".rsp", ".flags"}:
                    hit = forbidden.search(archive.extractfile(member).read())
                    if hit:
                        raise ValueError(f"Vendor defines {hit[1].decode()} in {member.name}")
                elif literals and suffix in {".a", ".o"}:
                    data = archive.extractfile(member).read()
                    if any(pid in data for pid in literals):
                        raise ValueError(f"SDK contains an application PID in {member.name}")

    def copy_tuya_open(self, output_path, *, archive=True, include_ignore=None):
        """Copy TuyaOpen SDK includes, flags, and package as tar.bz2."""
        staging = self.staging_path

        include_tuya_open_file = os.path.join(staging, "includes", "include_tuya_open.txt")
        include_tkl_file = os.path.join(staging, "includes", "include_tkl.txt")
        include_vendor_file = os.path.join(staging, "includes", "include_vendor.txt")

        if not self.copy_include_dir_from_file(include_tuya_open_file, output_path, ignore=include_ignore):
            return False
        logging.info("Copy open sdk include success")

        if not self.copy_include_dir_from_file(include_tkl_file, output_path):
            return False
        logging.info("Copy tkl include success")

        tools_adapter_src = os.path.join(self.clone_path, "tools", "porting", "adapter")
        tools_adapter_dst = os.path.join(output_path, "tools", "porting", "adapter")
        if os.path.exists(tools_adapter_src):
            self.copy_after_delete(tools_adapter_src, tools_adapter_dst)
            logging.info("Copy tools/porting/adapter success")

        if not self.copy_include_dir_from_file(include_vendor_file, output_path):
            return False
        logging.info("Copy vendor include success")

        flags_path = os.path.join(output_path, "flags")
        os.makedirs(flags_path, exist_ok=True)

        self.copy_include_file(
            include_tuya_open_file, os.path.join(flags_path, "include_tuya_open.txt"), "-iwithprefixbefore "
        )
        self.copy_include_file(
            include_tkl_file, os.path.join(flags_path, "include_tkl.txt"), "-iwithprefixbefore "
        )
        self.copy_include_file(
            include_vendor_file, os.path.join(flags_path, "include_vendor.txt"), "-iwithprefixbefore "
        )

        flag_files = ["c_flags.txt", "cpp_flags.txt", "S_flags.txt", "ld_flags.txt", "ar_flags.txt", "libs_flags.txt"]
        for flag_file in flag_files:
            src = os.path.join(staging, "flags", flag_file)
            if os.path.exists(src):
                self.copy_after_delete(src, os.path.join(flags_path, flag_file))

        self.copy_tuya_kconfig(output_path)
        return self.archive_vendor(output_path) if archive else True

    @staticmethod
    def isolate_driver_headers(root):
        """Keep private SDK headers out of Arduino's case-insensitive library discovery."""
        flags = root / "flags/include_vendor.txt"
        entries = flags.read_text(encoding="utf-8").splitlines()
        # Arduino discovers libraries by probing for missing headers. Reordering
        # -I flags alone cannot help when the driver already satisfies that probe.
        reserved = {"spi.h", "wifi.h", "crc32.h"}
        for index, entry in enumerate(entries):
            if not entry.startswith("-iwithprefixbefore "):
                continue
            directory = root / entry.split(maxsplit=1)[1]
            headers = list(directory.glob("*.h"))
            if not any(h.name.casefold() in reserved for h in headers):
                continue
            # Keep qualified SDK paths intact, e.g. modules/wifi.h and utils/crc32.h.
            # Preserve bare includes of unrelated siblings such as cJSON.h.
            public = root / "flags" / "drivers" / str(index)
            public.mkdir(parents=True)
            for header in headers:
                if header.name.casefold() not in reserved:
                    target = Path(os.path.relpath(header, public)).as_posix()
                    (public / header.name).write_text(f'#include "{target}"\n', encoding="utf-8")
            entries[index] = "-iwithprefixbefore " + public.relative_to(root).as_posix()
            # Two LN882H SDK headers reference the private Wi-Fi API by basename.
            if directory.name == "wifi_lib_export":
                components = directory.parent.parent
                for name in ("utils/system_parameter.h", "wifi/wifi_manager/wifi_manager.h"):
                    path = components / name
                    if path.is_file():
                        path.write_bytes(path.read_bytes().replace(
                            b'#include "wifi.h"', b'#include "wifi/wifi_lib_export/wifi.h"'))
        flags.write_text("\n".join(entries) + "\n", encoding="utf-8")

    def repackage_binary(self, base):
        """Retain the public SDK ABI and remove application defaults from old headers."""
        from .t5_resources import checked_input

        cache = os.environ.get("TUYA_VENDOR_CACHE")
        local = Path(cache) / Path(base["url"]).name if cache else None
        with tempfile.TemporaryDirectory(dir=self.package_info.output_path) as tmp:
            archive = Path(tmp) / "base.tar.bz2"
            archive.write_bytes(checked_input(base["url"], local, base["sha256"]))
            with tarfile.open(archive, "r:bz2") as src:
                src.extractall(tmp, filter="data")
            root = Path(tmp) / self.package_info.name
            if not (root / "flags").is_dir() or not any(root.rglob("tuya_kconfig.h")):
                raise ValueError(f"Invalid binary SDK layout: {self.package_info.name}")
            self.isolate_driver_headers(root)
            self.archive_vendor(str(root))

    def archive_vendor(self, output_path):
        # All targets reach this point, including T5's binary base and the combined S3 package.
        products = self.strip_app_defines(output_path)
        vendor_package = os.path.normpath(
            os.path.join(self.clone_path, "..", self.package_info.package_name)
        )
        self.handler.compress_package(output_path, vendor_package, "tar.bz2")

        self.verify_vendor_archive(vendor_package, products)
        self.package_info.compute_file_info(vendor_package)

        return True
