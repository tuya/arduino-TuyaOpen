"""Build independent S3 SDKs in the packager's private TuyaOpen checkout."""

from contextlib import contextmanager
from pathlib import Path
import re


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected upstream S3 configuration: {old!r}")
    return text.replace(old, new)


@contextmanager
def s3_config(checkout, ram):
    """Build one UART0 SDK per memory bus. Arduino selects the Serial transport."""
    if ram not in ("opi", "qspi", "none"):
        raise ValueError(f"Unknown S3 profile: {ram}")
    root = Path(checkout)
    sdk = root / "platform/ESP32/tuya_open_sdk"
    # A cached header prevents build_setup.py from applying new IDF defaults.
    (sdk / "build/config/sdkconfig.h").unlink(missing_ok=True)
    board = root / "boards/ESP32/ESP32S3_BREAD_COMPACT_WIFI/Kconfig"
    defaults = sdk / "sdkconfig_esp32s3_uart"
    base = sdk / "sdkconfig_esp32s3"
    original = {file: file.read_bytes() for file in (defaults, base)}
    idf = original[defaults].decode()
    if ram == "none":
        original[board] = board.read_bytes()
        kconfig = replace_once(original[board].decode(), "    select ENABLE_EXT_RAM\n", "")
        idf = replace_once(idf, "CONFIG_SPIRAM=y", "# CONFIG_SPIRAM is not set")
        idf = replace_once(idf, "CONFIG_ESP32S3_SPIRAM_SUPPORT=y", "# CONFIG_ESP32S3_SPIRAM_SUPPORT is not set")
    elif ram == "qspi":
        idf = replace_once(idf, "# CONFIG_SPIRAM_MODE_QUAD is not set", "CONFIG_SPIRAM_MODE_QUAD=y")
        idf = replace_once(idf, "CONFIG_SPIRAM_MODE_OCT=y", "# CONFIG_SPIRAM_MODE_OCT is not set")
    try:
        if ram == "none":
            board.write_text(kconfig)
        # TuyaOpen and ESP-IDF read different files during a clean build.
        base.write_text(idf)
        defaults.write_text(idf)
        yield
    finally:
        for file, data in original.items():
            file.write_bytes(data)


def verify_profile(path, ram):
    base = Path(path) / "platform/ESP32/tuya_open_sdk"
    idf = (base / "build/config/sdkconfig.h").read_text()
    tuya = (base / "tuyaos_adapter/include/tuya_kconfig.h").read_text()
    for header, key, expected in (
        (idf, "CONFIG_SPIRAM", ram != "none"),
        (idf, "CONFIG_SPIRAM_MODE_OCT", ram == "opi"),
        (idf, "CONFIG_SPIRAM_MODE_QUAD", ram == "qspi"),
        (idf, "CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG", False),
        (idf, "CONFIG_ESP_CONSOLE_UART", True),
        (idf, "CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG", True),
        (tuya, "ENABLE_EXT_RAM", ram != "none"),
        (tuya, "ENABLE_ESP32S3_USB_JTAG_ONLY", False),
    ):
        if bool(re.search(rf"^#define\s+{key}\s+1\b", header, re.M)) != expected:
            raise ValueError(f"S3 SDK mismatch for {ram}: {key} must be {expected}")


def share_files(root, profiles):
    """Share only identical headers and archives, without symlinks on Windows."""
    import hashlib
    import os
    import shutil

    def contents(path):
        return {f.relative_to(path): hashlib.sha256(f.read_bytes()).digest()
                for f in path.rglob("*") if f.is_file()}

    paths = [root / ram for ram in profiles]
    shared = root / "shared"
    (shared / "libs").mkdir(parents=True)
    # Do not pool generated sdkconfig, tuya_kconfig, bootloaders or linker scripts.
    for folder in ("platform/ESP32/esp-idf", "src", "tuyaopen-core", "boards/ESP32/common"):
        baseline = contents(paths[0] / folder)
        matching = [paths[0]] + [p for p in paths[1:] if baseline and contents(p / folder) == baseline]
        if len(matching) < 2:
            continue
        (shared / folder).parent.mkdir(parents=True, exist_ok=True)
        (paths[0] / folder).rename(shared / folder)
        for other in matching[1:]:
            shutil.rmtree(other / folder)
        for path in matching:
            relative = Path(os.path.relpath(shared, path)).as_posix()
            for flags in (path / "flags").glob("include_*.txt"):
                prefix = "-iwithprefixbefore "
                flags.write_text(re.sub(rf"^{prefix}{re.escape(folder)}(?=/|$)", f"{prefix}{relative}/{folder}",
                                        flags.read_text(), flags=re.M))

    for lib in (paths[0] / "libs").glob("*.a"):
        copies = [p / "libs" / lib.name for p in paths[1:]]
        original = lib.read_bytes()
        if all(f.is_file() and f.read_bytes() == original for f in copies):
            lib.rename(shared / "libs" / lib.name)
            for f in copies:
                f.unlink()
