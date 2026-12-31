"""CI-only Arduino SDK target for the T5 binary platform.

The platform exports the WeChat UI. Compile the other UI translation units
against that exact public ABI. Never link a TuyaOpen sample application.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

from ..t5_resources import checked_input, generate_resources

# Newer TuyaOpen moved the UI to a different two-stage registration API.
UI_COMMIT = "40159c9651e83d7f4a1189dce2d8e4688d88c6a2"
CAMERA_SOURCES = {
    "tdl_camera/src/tdl_camera_manage.c": "654a41ecba7ea40761e67218ccae2086780e52aca6e234604d67051b9c50b812",
    "tdd_camera/src/dvp/tdd_camera_dvp.c": "d416ba395f72fc1346ae7ba7f8945fca172ae43c7f68a8cddab8515119421ccb",
}
MCP_SOURCE = "1fd8ef5c51da0bc438a0d0313398a73526e25f4ed8ad5ae370f8fe9b6ad72f14"
UI_HEADER = "713656495b247a83084ba053c341e61202cec443002464fe479568d0c0728b9c"
UI_SOURCES = {
    "chatbot": "3e7622c8f14da8ade51a1009dfb462b324056cf10c0b0fe9082cfac728bb8176",
    "oled": "c2290924d5d51aa9554a2a43e62c174724a8ef2a26311c506597fa0781e41c2f",
}
TOOLCHAIN_URL = ("https://github.com/tuya/arduino-tuyaopen/releases/download/0.0.1/"
                 "gcc-arm-none-eabi-10.3-2021.10-x86_64-linux.tar.bz2")
TOOLCHAIN_SHA = "97dbb4f019ad1650b732faffcc881689cedc14e2b7ee863d390e0a41ef16c9a3"


def tool_prefix(work):
    directory = os.environ.get("TUYA_T5_TOOLCHAIN")
    if not directory:
        archive = work / "gcc.tar.bz2"
        archive.write_bytes(checked_input(TOOLCHAIN_URL, None, TOOLCHAIN_SHA))
        with tarfile.open(archive) as tar:
            tar.extractall(work, filter="data")
        directory = work / "gcc-arm-none-eabi-10.3-2021.10/bin"
    prefix = str(Path(directory).resolve() / "arm-none-eabi-")
    if subprocess.check_output([prefix + "gcc", "-dumpfullversion"], text=True).strip() != "10.3.1":
        raise ValueError("T5 requires Arm GNU 10.3.1")
    return prefix


def check_platform(root):
    header = root / "src/ai_components/ai_ui/include/ai_ui_manage.h"
    if hashlib.sha256(header.read_bytes()).hexdigest() != UI_HEADER:
        raise ValueError("T5 UI interface changed, check the callback ABI")
    config = root / "platform/T5AI/tuyaos/tuyaos_adapter/include/tuya_kconfig.h"
    lines = config.read_text().splitlines()
    if ("#define ENABLE_COMP_AI_AUDIO_CODEC_OPUS 1" not in lines or
            "#define ENABLE_COMP_AI_PICTURE 1" in lines):
        raise ValueError("T5 requires fixed Opus uplink and the base UI callback layout")


def compile_ui(name, root, work, prefix):
    filename = f"ai_ui_chat_{name}.c"
    local = os.environ.get("TUYA_T5_UI_SRC")
    url = f"https://raw.githubusercontent.com/tuya/TuyaOpen/{UI_COMMIT}/apps/tuya.ai/ai_components/ai_ui/src/{filename}"
    source = checked_input(url, Path(local) / filename if local else None, UI_SOURCES[name]).decode()
    # The pinned UI code assumes LVGL initialization always succeeds.
    anchor = "    __ui_font_init();"
    if source.count(anchor) != 1:
        raise ValueError(f"Unexpected T5 UI initialization in {name}")
    source = source.replace(anchor, anchor + """
    if (!lv_screen_active() || !sg_font.text || !sg_font.icon || !sg_font.emoji || !sg_font.emoji_list) {
        lv_vendor_disp_unlock();
        return OPRT_COM_ERROR;
    }""")
    (work / filename).write_text(source)
    # Limit the SDK choice to this translation unit. The shared config remains immutable.
    header = work / f"{name}.h"
    options = ['#include "tuya_kconfig.h"', "#undef ENABLE_AI_CHAT_GUI_WECHAT",
               f"#define ENABLE_AI_CHAT_GUI_{name.upper()} 1"]
    if name == "oled":
        options.append("#define AI_CHAT_GUI_OLED_SIZE_128_64 1")
    header.write_text("\n".join(options) + "\n")
    flags = root / "flags"
    library = root / "libs" / f"libtuya_ui_{name}.a"
    includes = [f"@{flags}/include_{key}.txt" for key in ("tuya_open", "tkl", "vendor")]
    language = Path(__file__).resolve().parents[4] / "libraries/AIcomponents/src"
    subprocess.run([prefix + "gcc", f"@{flags}/c_flags.txt", "-iprefix", f"{root}/", *includes,
                    "-I", language, "-include", header, "-Werror=implicit-function-declaration",
                    "-Werror=incompatible-pointer-types", "-g0", filename, "-o", name + ".o"],
                   cwd=work, check=True)
    subprocess.run([prefix + "ar", "rcs", library, name + ".o"], cwd=work, check=True)
    return library


def rebuild_mcp(root, work, prefix):
    """Keep the optional C MCP tools, with device identity resolved by the Arduino core."""
    filename = "ai_mcp_tools.c"
    url = f"https://raw.githubusercontent.com/tuya/TuyaOpen/{UI_COMMIT}/apps/tuya.ai/ai_components/ai_mcp/src/{filename}"
    source = checked_input(url, os.environ.get("TUYA_T5_MCP_SRC"), MCP_SOURCE).decode()
    for macro, symbol in (("PROJECT_NAME", "tuya_arduino_board_name"), ("PROJECT_VERSION", "tuya_arduino_version")):
        if source.count(macro) != 1:
            raise ValueError(f"Check T5 MCP identity reference {macro}")
        source = f"extern const char {symbol}[];\n" + source.replace(macro, symbol)
    (work / filename).write_text(source, encoding="utf-8")
    flags = root / "flags"
    includes = [f"@{flags}/include_{key}.txt" for key in ("tuya_open", "tkl", "vendor")]
    obj = filename + ".o"
    subprocess.run([prefix + "gcc", f"@{flags}/c_flags.txt", "-iprefix", f"{root}/", *includes,
                    "-Werror=implicit-function-declaration", "-Werror=incompatible-pointer-types",
                    "-g0", filename, "-o", obj], cwd=work, check=True)
    library = root / "libs/libtuyaos.a"
    members = subprocess.check_output([prefix + "ar", "t", library], text=True).splitlines()
    if members.count(obj) != 1:
        raise ValueError("Expected one T5 MCP tools object")
    subprocess.run([prefix + "ar", "rcs", library, obj], cwd=work, check=True)


def rebuild_camera(root, work, prefix):
    """Backport close to the T5 ABI with tkl_dvp_deinit, before tkl_dvp_stop existed."""
    local = os.environ.get("TUYA_T5_CAMERA_SRC")
    library = root / "libs/libtuyaos.a"
    members = subprocess.check_output([prefix + "ar", "t", library], text=True).splitlines()
    for path, digest in CAMERA_SOURCES.items():
        filename = Path(path).name
        if members.count(filename + ".o") != 1:
            raise ValueError(f"Unexpected T5 camera archive member: {filename}")
        url = f"https://raw.githubusercontent.com/tuya/TuyaOpen/{UI_COMMIT}/src/peripherals/camera/{path}"
        (work / filename).write_bytes(checked_input(url, Path(local) / filename if local else None, digest))
    patch = Path(__file__).with_name("t5_camera.patch")
    subprocess.run(["patch", "--batch", "--fuzz=0", "-l", "-p1"], cwd=work, check=True,
                   input=patch.read_bytes().replace(b"\r\n", b"\n"))
    flags = root / "flags"
    includes = [f"@{flags}/include_{key}.txt" for key in ("tuya_open", "tkl", "vendor")]
    # Run the actual patched sources against the same headers before archiving.
    fixture = Path(__file__).resolve().parents[2] / "tests/fixtures/t5_camera_driver.c"
    subprocess.run(["gcc", "-std=gnu11", "-I", work, "-iprefix", f"{root}/", *includes,
                    fixture, "-o", "camera-test"], cwd=work, check=True)
    subprocess.run([work / "camera-test"], cwd=work, check=True, timeout=10)
    objects = []
    for path in CAMERA_SOURCES:
        filename = Path(path).name
        objects.append(filename + ".o")
        subprocess.run([prefix + "gcc", f"@{flags}/c_flags.txt", "-iprefix", f"{root}/", *includes,
                        "-Werror=implicit-function-declaration", "-Werror=incompatible-pointer-types",
                        "-g0", filename, "-o", objects[-1]], cwd=work, check=True)
    subprocess.run([prefix + "ar", "rcs", library, *objects], cwd=work, check=True)
    header = root / "src/peripherals/camera/tdl_camera/include/tdl_camera_manage.h"
    header.write_text(header.read_text().replace("OPRT_NOT_SUPPORTED (function not implemented)",
                                                 "OPRT_OK after stop and frame drain, or an error to retry"))


def build_components(root, work):
    check_platform(root)
    prefix = tool_prefix(work)
    rebuild_mcp(root, work, prefix)
    rebuild_camera(root, work, prefix)
    choices = {"wechat": root / "libs/libtuyaos.a"}
    imports = subprocess.check_output([prefix + "nm", "-u", choices["wechat"]], text=True)
    for symbol in ("tuya_arduino_board_name", "tuya_arduino_version", "tkl_dvp_deinit"):
        if f" U {symbol}\n" not in imports:
            raise ValueError(f"T5 SDK did not import {symbol}")
    for name in UI_SOURCES:
        choices[name] = compile_ui(name, root, work, prefix)
    for name, library in choices.items():
        symbols = subprocess.check_output([prefix + "nm", "-g", "--defined-only", library], text=True)
        if not any(line.endswith(f" T ai_ui_chat_{name}_register") for line in symbols.splitlines()):
            raise ValueError(f"T5 UI {name} is missing its registration function")
    manifest = {"format": 1, "target": "t5", "uiSourceCommit": UI_COMMIT,
                "components": {"TUYA_AI_UI": {f"BOT_UI_{k.upper()}": v.name for k, v in choices.items()}}}
    (root / "capabilities.json").write_text(json.dumps(manifest, indent=2) + "\n")


def package_sdk(packager, base):
    info = packager.package_info
    with tempfile.TemporaryDirectory(dir=info.output_path) as tmp:
        work = Path(tmp).resolve()
        archive = work / "base.tar.bz2"
        archive.write_bytes(checked_input(base["url"], os.environ.get("TUYA_T5_BASE"), base["sha256"]))
        with tarfile.open(archive, "r:bz2") as tar:
            tar.extractall(work, filter="data")
        root = work / info.name
        build_components(root, work)
        generate_resources(root / "resources", info.source_commit)
        packager.archive_vendor(str(root))
