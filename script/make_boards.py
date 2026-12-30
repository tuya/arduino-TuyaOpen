#coding=utf-8

import json
import os
import sys

current_path = os.path.dirname(os.path.abspath(__file__))
current_path = os.path.normpath(current_path)

compiler_path = "{runtime.tools.gcc-arm-none-eabi.path}"

class board_info_class():
    def __init__(self, name, chip, vendor_name, product_name, variant, upload_baud_rate_list, toolchain=compiler_path, toolchain_pre="arm-none-eabi-", core="tuya_open"):
        self.name = name # board name in boards.txt
        self.chip = chip # chip name
        self.vendor_name = vendor_name # board manufacturer name
        self.product_name = product_name # board name
        self.variant = variant # variant name
        self.toolchain = toolchain # toolchain
        self.toolchain_pre = toolchain_pre # toolchain prefix
        self.core = core

        # upload baud rate
        self.upload_baud_rate_list = upload_baud_rate_list

        # arduino ide display name
        self.board_name_ide = ""
        if self.vendor_name == "" :
            self.board_name_ide = product_name
        else:
            self.board_name_ide = vendor_name + " " + product_name

        # arduino ide board name
        # code use define in arduino
        self.board = ""
        if self.vendor_name == "":
            self.board = product_name.replace(" ", "_")
        else:
            self.board = vendor_name.replace(" ", "_") + "_" + product_name.replace(" ", "_")

def build_header(bi):
    print()
    print(f"# --------------------------------------------------")
    print(f"# {bi.board_name_ide.center(50).rstrip()}")
    print(f"# --------------------------------------------------")
    print(f"{bi.name}.name={bi.board_name_ide}")
    print(f"{bi.name}.build.chip={bi.chip}")
    print(f"{bi.name}.build.board={bi.board}")
    print(f"{bi.name}.build.core={bi.core}")
    print(f"{bi.name}.build.variant={bi.variant}")

def build_toolchain(bi):
    print()
    print(f"{bi.name}.compiler.path={bi.toolchain}")
    print(f"{bi.name}.compiler.cmd.S={{compiler.path}}/bin/{bi.toolchain_pre}gcc")
    print(f"{bi.name}.compiler.cmd.c={{compiler.path}}/bin/{bi.toolchain_pre}gcc")
    print(f"{bi.name}.compiler.cmd.cpp={{compiler.path}}/bin/{bi.toolchain_pre}g++")
    print(f"{bi.name}.compiler.cmd.ar={{compiler.path}}/bin/{bi.toolchain_pre}ar")
    if bi.chip == "t2" or bi.chip == "t3":
        print(f"{bi.name}.compiler.cmd.ld={{compiler.path}}/bin/{bi.toolchain_pre}gcc")
    else:
        print(f"{bi.name}.compiler.cmd.ld={{compiler.path}}/bin/{bi.toolchain_pre}g++")

with open(os.path.join(current_path, "../variants/capabilities.json"), encoding="utf-8") as src:
    capabilities = json.load(src)


def board_features(name):
    features = {key: name in capabilities[key] for key in ("display", "audio", "touch", "pcm_chat")}
    features["i2c"] = name not in capabilities["no_default_i2c"]
    features["spi_loopback"] = name not in capabilities["no_spi_loopback"]
    return features


def build_flags(bi):
    print()
    features = board_features(bi.name)
    # vendor path
    vendor_path = "{runtime.tools.vendor-" + bi.chip + ".path}"
    if bi.chip == "esp32s3":
        vendor_path += "/{build.psram}/{build.console}"
    print(f"{bi.name}.vendor.path={vendor_path}")
    # build flags
    for kind in ("S", "c", "cpp", "ar"):
        print(f'{bi.name}.compiler.flags.{kind}="@{vendor_path}/flags/{kind}_flags.txt"')

    # sketch define flags(such as sketch version)
    print()
    extra = ""
    if bi.chip in ("t2", "t3", "ln882h"):
        extra = " -DARDUINO_CHIP_" + bi.chip.upper()
    if bi.chip == "T5":
        extra = ' -include "{runtime.platform.path}/cores/tuya_open/tuya_sketch_config.h"'
        extra += ' "-I{build.path}/tuyaTmp/appConfig" "-I{vendor.path}/resources"'
    if bi.chip.startswith("esp32"):
        extra = ' -DTUYA_FLASH_MB={build.flash_mb} -include "{runtime.platform.path}/variants/esp_common/flash.h"'
        if bi.chip == "esp32s3":
            extra += " -DTUYA_PSRAM_{build.psram}=1 -DTUYA_CONSOLE_{build.console}=1"
            if features["pcm_chat"]:
                extra += " -DTUYA_AI_UI=BOT_UI_OLED -DTUYA_HAS_CAMERA=0 -DTUYA_DISPLAY_COUNT=1"
        if bi.chip != "esp32":
            extra += " -DARDUINO_CHIP_esp32"
        storage = "--flash-mb {build.flash_mb}"
        if bi.chip == "esp32s3":
            storage += " --psram {build.psram} --console {build.console}"
        print(f"{bi.name}.build.storage_args={storage}")
        print(f'{bi.name}.build.image_args=--esp-tools "{{esp.tools}}" --flash-mb {{build.flash_mb}}')
    print(f"{bi.name}.build.capabilities=" + ",".join(k for k, enabled in features.items() if enabled))
    extra += "".join(f" -DTUYA_BOARD_HAS_{k.upper()}={int(enabled)}" for k, enabled in features.items())
    print(f'{bi.name}.appBuild.flags="@{{build.path}}/tuyaTmp/appConfig/appBuildDefine.txt"{extra}')

    print()
    for group in ("tuya_open", "tkl", "vendor"):
        print(f'{bi.name}.compiler.includes.{group}=-iprefix "{vendor_path}/" "@{vendor_path}/flags/include_{group}.txt"')
    print(f"{bi.name}.compiler.includes={{compiler.includes.tuya_open}} {{compiler.includes.tkl}} {{compiler.includes.vendor}}")

    print()
    # platform.txt quotes compiler.flags.ld as a single argument.
    print(f"{bi.name}.compiler.flags.ld=@{vendor_path}/flags/ld_flags.txt")
    shared = ' "-L{runtime.tools.vendor-esp32s3.path}/shared/libs"' if bi.chip == "esp32s3" else ""
    resource_link = ' "@{build.path}/tuyaTmp/appConfig/resourceLink.txt"' if bi.chip == "T5" else ""
    if features["pcm_chat"]:
        resource_link += " -ltuya_bread_compact"
    print(f'{bi.name}.compiler.flags.libs="-L{vendor_path}/libs"{shared} "@{vendor_path}/flags/libs_flags.txt"{resource_link}')
    script = "" if bi.chip.startswith("esp32") else f' "-T{vendor_path}/packager-tools/{bi.chip}.ld"'
    print(f'{bi.name}.compiler.flags.ld_scripts=-Wl,--cref -Xlinker "-Map={{build.path}}/{{build.project_name}}.map"{script} -o "{{build.path}}/{{build.project_name}}.elf"')

def build_upload(bi):
    print()
    tool = "tyutool_esp" if bi.chip.startswith("esp32") else "tyutool"
    print(f"{bi.name}.upload.tool={tool}")
    print(f"{bi.name}.upload.tool.default={tool}")

def build_monitor(bi):
    print()
    print(f"{bi.name}.monitor_port.serial.baudrate=115200")

def build_menu_head():
    print("menu.UploadSpeed=Upload Speed")
    print("menu.FlashSize=Flash Size / TuyaOpen OTA Layout")

    print("menu.UploadMode=Upload Mode")
    print("menu.PSRAM=PSRAM")
    print("menu.USBMode=Console / Serial")

def s3_options(board, config):
    name = board.name
    if name != board.chip:
        console = "usb" if name in config["usbBoards"] else "uart"
        print(f"{name}.build.psram=opi")
        print(f"{name}.build.console={console}")
        return
    for menu, prop, modes, labels in [
        ("PSRAM", "psram", config["psramModes"], {"opi": "Octal (OPI)", "qspi": "Quad (QSPI)", "none": "Disabled"}),
        ("USBMode", "console", config["consoleModes"], {"uart": "UART0", "usb": "USB Serial/JTAG"}),
    ]:
        for mode in modes:
            key = f"{name}.menu.{menu}.{mode}"
            print(f"{key}={labels[mode]}")
            print(f"{key}.build.{prop}={mode}")

def build_menu(bi):
    if bi.chip.startswith("esp32"):
        for mode, label in [("app", "Application only (keep data)"), ("full", "Full image (overwrites NVS and OTA state)")]:
            key = f"{bi.name}.menu.UploadMode.{mode}"
            print(f"{key}={label}")
            print(f"{key}.upload.mode={mode}")
    print()
    for baud_rate in bi.upload_baud_rate_list:
        print(f"{bi.name}.menu.UploadSpeed.{baud_rate}={baud_rate}")
        print(f"{bi.name}.menu.UploadSpeed.{baud_rate}.upload.speed={baud_rate}")

def make_board(board_info, sizes=None, config=None):

    build_header(board_info)
    build_menu(board_info)
    if board_info.chip == "esp32s3":
        s3_options(board_info, config)
    if sizes:
        if len(sizes) == 1:
            print(f"{board_info.name}.build.flash_mb={sizes[0]}")
        else:
            for size in sizes:
                key = f"{board_info.name}.menu.FlashSize.{size}M"
                print(f"{key}={size} MB (dual OTA)")
                print(f"{key}.build.flash_mb={size}")
    build_toolchain(board_info)
    build_flags(board_info)
    build_upload(board_info)
    build_monitor(board_info)

    return True

if __name__ == "__main__":
    # print() redirect to a file
    board_file = os.path.join(current_path, "../" "boards.txt")
    board_file = os.path.normpath(board_file)
    sys.stdout = open(board_file, "w", newline='\n')

    build_menu_head()

    t2_upload_speed_list = [921600, 115200, 230400, 460800, 1500000, 2000000]
    t2_bi = board_info_class("t2", "t2", "", "T2", "t2", t2_upload_speed_list, compiler_path, "arm-none-eabi-", "tuya_open")
    make_board(t2_bi)

    t3_upload_speed_list = [921600, 115200, 230400, 460800, 1500000, 2000000]
    t3_bi = board_info_class("t3", "t3", "", "T3", "t3", t3_upload_speed_list, compiler_path, "arm-none-eabi-", "tuya_open")
    make_board(t3_bi)

    t5_upload_speed_list = [921600, 115200, 230400, 460800, 1500000, 2000000]
    t5_bi = board_info_class("t5", "T5", "", "T5", "t5", t5_upload_speed_list, compiler_path, "arm-none-eabi-", "tuya_open")
    make_board(t5_bi)

    config = os.path.join(current_path, "../tools/ci/package-config.json")
    with open(config, encoding="utf-8") as src:
        platforms = json.load(src)["platforms"]
    for name, variant in platforms["t3"]["boardAliases"].items():
        make_board(board_info_class(name, "t3", "", name, variant, t3_upload_speed_list))
    for name, variant in platforms["t5"]["boardAliases"].items():
        board = board_info_class(name, "T5", "", name, variant, t5_upload_speed_list, compiler_path, "arm-none-eabi-")
        if name == "XH_WB5E":
            board.board_name_ide = "XH WB5E"
        make_board(board)

    ln882h_upload_speed_list = [921600, 115200, 230400, 460800, 1500000, 2000000]
    ln882h_bi = board_info_class("ln882h", "ln882h", "", "LN882H", "ln882h", ln882h_upload_speed_list, compiler_path, "arm-none-eabi-", "tuya_open")
    make_board(ln882h_bi)

    for chip, platform in platforms.items():
        if not chip.startswith("esp32"):
            continue
        riscv = chip.startswith("esp32c")
        compiler = "riscv32-esp-elf" if riscv else "xtensa-esp-elf"
        prefix = "riscv32-esp-elf-" if riscv else f"xtensa-{chip}-elf-"
        boards = {chip: platform["flashSizes"]}
        boards.update({name: [size] for name, size in platform["fixedBoards"].items()})
        for name, sizes in boards.items():
            if not set(sizes).issubset(platform["flashSizes"]):
                raise ValueError(f"{name}: unsupported flash size")
            # Prefer a board's own pin map and peripheral drivers when available.
            pins = os.path.join(current_path, "..", "variants", name, "pins_arduino.h")
            variant = name if os.path.isfile(pins) else chip
            board = board_info_class(name, chip, "", name.upper(), variant,
                                     [921600, 115200, 230400, 460800, 1500000, 2000000],
                                     "{runtime.tools." + compiler + ".path}", prefix)
            if name == chip and chip != "esp32":
                board.board_name_ide = "ESP32-" + chip[5:].upper()
            if len(board.board) > 31:
                raise ValueError("ESP application descriptor board name exceeds 31 bytes")
            make_board(board, sizes, platform)
