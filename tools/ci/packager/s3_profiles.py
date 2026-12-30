"""Build independent S3 SDKs in the packager's private TuyaOpen checkout."""

from contextlib import contextmanager
from pathlib import Path
import re
import subprocess


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected upstream S3 configuration: {old!r}")
    return text.replace(old, new)


def usb_uart_source(source):
    # ESP-IDF's USB console outlives a Serial session. TKL deinit releases the
    # RX task and buffer but leaves this shared driver installed.
    source = replace_once(source,
        "ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb_serial_jtag_config));",
        """if (!usb_serial_jtag_is_driver_installed() &&
        usb_serial_jtag_driver_install(&usb_serial_jtag_config) != ESP_OK) {
        return OPRT_COM_ERROR;
    }""")
    log = 'ESP_LOGI(DBG_TAG, "%s: xTaskCreate failed", __func__);'
    return replace_once(source, log, log + "\n        free(read_data);\n        read_data = NULL;")


def verify_usb_uart(library):
    # Inspect the TKL object itself, not another IDF user of the same API.
    symbols = subprocess.check_output(["nm", "-A", "-u", library], text=True)
    calls = {line.split()[-1] for line in symbols.splitlines() if ":tkl_uart.c.obj:" in line}
    if not {"usb_serial_jtag_is_driver_installed", "usb_serial_jtag_driver_install"} <= calls:
        raise ValueError(f"Missing USB driver reuse guard in {library}")


@contextmanager
def s3_config(checkout, ram, console):
    if ram not in ("opi", "qspi", "none") or console not in ("uart", "usb"):
        raise ValueError(f"Unknown S3 profile: {ram}/{console}")
    root = Path(checkout)
    sdk = root / "platform/ESP32/tuya_open_sdk"
    # ESP32 build_setup.py skips set-target whenever this generated header
    # exists, including when tos.py clean switches to a different application.
    (sdk / "build/config/sdkconfig.h").unlink(missing_ok=True)
    if (ram, console) == ("opi", "uart"):
        yield
        return
    board = root / "boards/ESP32/ESP32-S3/Kconfig"
    suffix = "usb_jtag" if console == "usb" else "uart"
    defaults = sdk / f"sdkconfig_esp32s3_{suffix}"
    base = sdk / "sdkconfig_esp32s3"
    original = {file: file.read_bytes() for file in (board, defaults)}
    kconfig, idf = (data.decode() for data in original.values())
    original[base] = base.read_bytes()
    selections = []
    if ram != "none":
        selections.append("select ENABLE_EXT_RAM")
    if console == "usb":
        selections.append("select ENABLE_ESP32S3_USB_JTAG_ONLY")
    kconfig = replace_once(kconfig, "select ENABLE_EXT_RAM", "\n    ".join(selections))
    if ram == "none":
        idf = replace_once(idf, "CONFIG_SPIRAM=y", "# CONFIG_SPIRAM is not set")
        idf = replace_once(idf, "CONFIG_ESP32S3_SPIRAM_SUPPORT=y", "# CONFIG_ESP32S3_SPIRAM_SUPPORT is not set")
    elif ram == "qspi":
        idf = replace_once(idf, "# CONFIG_SPIRAM_MODE_QUAD is not set", "CONFIG_SPIRAM_MODE_QUAD=y")
        idf = replace_once(idf, "CONFIG_SPIRAM_MODE_OCT=y", "# CONFIG_SPIRAM_MODE_OCT is not set")
    if console == "usb":
        uart = defaults.parent / "tuyaos_adapter/src/drivers/tkl_uart.c"
        original[uart] = uart.read_bytes()
        patched = usb_uart_source(original[uart].decode())
    try:
        if console == "usb":
            uart.write_text(patched)
        board.write_text(kconfig)
        # TuyaOpen compiles against the base config before IDF selects the
        # console-specific one. Both stages must see the same PSRAM settings.
        base.write_text(idf)
        defaults.write_text(idf)
        yield
    finally:
        for file, data in original.items():
            file.write_bytes(data)


def verify_profile(path, ram, console):
    base = Path(path) / "platform/ESP32/tuya_open_sdk"
    idf = (base / "build/config/sdkconfig.h").read_text()
    tuya = (base / "tuyaos_adapter/include/tuya_kconfig.h").read_text()
    for header, key, expected in (
        (idf, "CONFIG_SPIRAM", ram != "none"),
        (idf, "CONFIG_SPIRAM_MODE_OCT", ram == "opi"),
        (idf, "CONFIG_SPIRAM_MODE_QUAD", ram == "qspi"),
        (idf, "CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG", console == "usb"),
        (idf, "CONFIG_ESP_CONSOLE_UART", console == "uart"),
        (tuya, "ENABLE_EXT_RAM", ram != "none"),
        (tuya, "ENABLE_ESP32S3_USB_JTAG_ONLY", console == "usb"),
    ):
        if bool(re.search(rf"^#define\s+{key}\s+1\b", header, re.M)) != expected:
            raise ValueError(f"S3 SDK mismatch for {ram}/{console}: {key} must be {expected}")


def share_files(root, profiles):
    """Share only identical headers and archives, without symlinks on Windows."""
    import hashlib
    import os
    import shutil

    def contents(path):
        return {f.relative_to(path): hashlib.sha256(f.read_bytes()).digest()
                for f in path.rglob("*") if f.is_file()}

    paths = [root / ram / console for ram, console in profiles]
    shared = root / "shared"
    (shared / "libs").mkdir(parents=True)
    # Do not pool generated sdkconfig, tuya_kconfig, bootloaders or linker scripts.
    for folder in ("platform/ESP32/esp-idf", "src", "tuyaopen-core"):
        baseline = contents(paths[0] / folder)
        # OPI/UART has additional AI headers. Share the other matching trees.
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
                flags.write_text(flags.read_text().replace(f"{prefix}{folder}/", f"{prefix}{relative}/{folder}/"))

    for lib in (paths[0] / "libs").glob("*.a"):
        copies = [p / "libs" / lib.name for p in paths[1:]]
        original = lib.read_bytes()
        if all(f.is_file() and f.read_bytes() == original for f in copies):
            lib.rename(shared / "libs" / lib.name)
            for f in copies:
                f.unlink()
