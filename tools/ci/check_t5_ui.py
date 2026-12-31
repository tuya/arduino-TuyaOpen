"""Compile the installed SDK with UI and expansion board configurations and check final firmware symbols."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def verify_symbols(symbols, choice):
    expected = "ai_ui_chat_" + choice.lower() + "_register"
    found = re.findall(r"\bT (ai_ui_chat_\w+_register)$", symbols, re.MULTILINE)
    if choice == "USER":
        if found:
            raise ValueError(f"Custom UI linked built-in layouts: {found}")
        return
    if found != [expected]:
        raise ValueError(f"Expected only {expected}, linked {found}")
    if not re.search(r"\b[DR] g_tuya_ai_encoder_opus$", symbols, re.MULTILINE):
        raise ValueError("Missing fixed Opus uplink encoder")


DRIVERS = {
    "ili9488": "tdd_disp_rgb_ili9488_register",
    "gt1151": "tdd_tp_i2c_gt1151_register",
    "st7735s": "tdd_disp_spi_st7735s_register",
    "ssd1306": "tdd_disp_i2c_oled_ssd1306_register",
    "gc2145": "tdd_camera_dvp_gc2145_register",
    "ov2640": "tdd_camera_dvp_ov2640_register",
}


def verify_hardware(symbols, expected):
    linked = set(re.findall(r"\bT (tdd_\w+_register)$", symbols, re.MULTILINE))
    found = {key for key, symbol in DRIVERS.items() if symbol in linked}
    if found != expected:
        raise ValueError(f"Expected drivers {expected}, linked {found}")


def build_example(cli, nm, dest, config):
    build = dest.parent / f"build-{dest.name}"
    if config is not None:
        (dest / "appConfig.json").write_text(json.dumps(config))
    subprocess.run([cli, "compile", "-j", "4", "--fqbn", "tuya_open:tuya_open:TUYA_T5AI_BOARD",
                    "--build-path", build, dest], check=True)
    elf = build / f"{dest.name}.ino.elf"
    return subprocess.check_output([nm, "-g", "--defined-only", elf], text=True), elf


def check_mcp_identity(root, cli, nm):
    # Force the legacy C tools into the ELF. Arduino examples normally use TuyaMCP directly.
    sketch = root / "McpIdentity"
    sketch.mkdir()
    (sketch / "McpIdentity.ino").write_text(
        '#include <Arduino.h>\n#include "ai_mcp.h"\nvoid setup() { ai_mcp_init(); }\nvoid loop() {}\n')
    symbols, elf = build_example(cli, nm, sketch, {"PROJECT_VERSION": "8.7.61"})
    for name in ("ai_mcp_init", "tuya_arduino_board_name", "tuya_arduino_version"):
        if not re.search(rf"\b[TRD] {name}$", symbols, re.MULTILINE):
            raise ValueError(f"MCP did not link {name}")
    if b"8.7.61\0" not in elf.read_bytes():
        raise ValueError("Sketch version missing from MCP firmware")


def verify_options(core, tools):
    # Installation checks cover discoverability as well as binary compatibility.
    config_path = Path(__file__).with_name("package-config.json")
    t5 = json.loads(config_path.read_text())["platforms"]["t5"]
    vendor = tools / t5["toolName"] / t5["version"]
    schema = json.loads((core / "tools/appConfig.schema.json").read_text())
    caps = json.loads((vendor / "capabilities.json").read_text())
    resources = json.loads((vendor / "resources/resources.json").read_text())
    for key, actual in (("font", "fonts"), ("locale", "languages")):
        if set(schema["definitions"][key]["enum"]) != set(resources[actual]):
            raise ValueError(f"Editor choices disagree with installed {actual}")
    choices = schema["properties"]["defines"]["properties"]["TUYA_AI_UI"]["enum"]
    if set(choices) != set(caps["components"]["TUYA_AI_UI"]) | {"BOT_UI_USER"}:
        raise ValueError("Editor choices disagree with installed UI components")
    examples = core / "libraries/AIcomponents/examples"
    guide = (examples / "YourChatBot/TuyaOptions.h").read_text(encoding="utf-8")
    if not all(name in guide for name in [*choices, "hardware.display", "resources.languages"]):
        raise ValueError("Installed TuyaOptions.h is incomplete")


def check(package, version, cli):
    tools = package / "tools"
    nm = tools / "gcc-arm-none-eabi/10.3/bin/arm-none-eabi-nm"
    core = package / "hardware/tuya_open" / version
    if (core / "tools/ci").exists():
        raise ValueError("Build-only sources included in Arduino core")
    verify_options(core, tools)
    examples = core / "libraries/AIcomponents/examples"
    config = json.loads((examples / "07_Resources/appConfig.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        check_mcp_identity(root, cli, nm)
        # Reuse the build path to catch stale flags and cached objects.
        for sketch, choices in (("YourChatBot", ("WECHAT", "CHATBOT")),
                                ("07_Resources", ("OLED",)), ("06_AI_TuyaUI", ("USER",))):
            dest = root / sketch
            shutil.copytree(examples / sketch, dest)
            for choice in choices:
                print(f"Checking {sketch} with BOT_UI_{choice}", flush=True)
                options = None
                expected = {"ili9488", "gt1151", "gc2145"}
                if choice == "OLED":
                    # The panel should select its layout without a separate UI flag.
                    options = {"resources": config["resources"], "hardware": {"display": "ssd1306", "camera": False}}
                    expected = {"ssd1306"}
                elif choice != "USER":
                    options = dict(config, defines={"TUYA_AI_UI": f"BOT_UI_{choice}"})
                symbols, _ = build_example(cli, nm, dest, options)
                verify_symbols(symbols, choice)
                verify_hardware(symbols, expected)

        dest = root / "T5AI_Expansion"
        shutil.copytree(core / "libraries/Peripherals/examples" / dest.name, dest)
        for options, expected in [
            ({"display": "ili9488"}, {"ili9488", "gt1151", "gc2145"}),
            ({"display": "st7735s", "camera": False}, {"st7735s"}),
            ({"display": "dual-st7735s", "camera": "ov2640"}, {"st7735s", "ov2640"}),
            ({"display": "ili9488", "touch": False}, {"ili9488", "gc2145"}),
            ({"display": "none", "camera": False}, set()),
        ]:
            print(f"Checking expansion {options}", flush=True)
            symbols, elf = build_example(cli, nm, dest, {"hardware": options})
            verify_hardware(symbols, expected)
            if (b"display2\0" in elf.read_bytes()) != (options["display"] == "dual-st7735s"):
                raise ValueError("Unexpected secondary display registration")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--cli", default="arduino-cli")
    args = parser.parse_args()
    check(args.package, args.version, args.cli)
