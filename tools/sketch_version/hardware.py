"""Select board registrations without changing the precompiled T5 SDK ABI."""

import logging

from .options import HARDWARE

DISPLAYS = HARDWARE["display"]["enum"]
CAMERAS = [key for key in HARDWARE["camera"]["enum"] if isinstance(key, str)]


def hardware_flags(config, chip, board):
    if (chip, board) != ("T5", "TUYA_T5AI_BOARD"):
        if "hardware" in config:
            raise ValueError("hardware options require TUYA_T5AI_BOARD")
        return ""
    opts = config.get("hardware", {})
    if not isinstance(opts, dict) or opts.keys() - HARDWARE.keys():
        raise ValueError("hardware accepts only display, camera and touch")
    display = opts.get("display", HARDWARE["display"]["default"])
    if not isinstance(display, str) or display not in DISPLAYS:
        raise ValueError(f"Invalid hardware.display, expected one of {list(DISPLAYS)}")
    camera = opts.get("camera", HARDWARE["camera"]["default"])
    if isinstance(camera, bool):
        camera = "gc2145" if camera else "none"
    if camera not in CAMERAS:
        raise ValueError(f"Invalid hardware.camera, expected a boolean or one of {CAMERAS}")
    touch = opts.get("touch", display == "ili9488")
    if not isinstance(touch, bool) or (touch and display != "ili9488"):
        raise ValueError("hardware.touch must be boolean, GT1151 requires ili9488")

    # Only an explicit hardware choice constrains the layout. Legacy sketches
    # may use the OLED layout on the default panel to test their UI.
    defines = config.get("defines", {})
    if isinstance(defines, dict) and "display" in opts:
        ui = defines.get("TUYA_AI_UI")
        if display == "none" and ui is not None:
            raise ValueError("TUYA_AI_UI requires a display")
        if display == "ssd1306":
            if ui is None:
                config.setdefault("defines", {})["TUYA_AI_UI"] = "BOT_UI_OLED"
            elif ui not in ("BOT_UI_OLED", "BOT_UI_USER"):
                raise ValueError("ssd1306 requires BOT_UI_OLED or BOT_UI_USER")
        elif ui == "BOT_UI_OLED":
            raise ValueError("BOT_UI_OLED requires hardware.display ssd1306")

    logging.info("Display %s, touch %s, camera %s", display, "gt1151" if touch else "off", camera)
    panel = "st7735s" if display == "dual-st7735s" else display
    count = 0 if display == "none" else 2 if display == "dual-st7735s" else 1
    return (f"-DTUYA_DISPLAY_{panel.upper()}=1\n"
            f"-DTUYA_DISPLAY_COUNT={count}\n"
            f"-DTUYA_HAS_TOUCH={int(touch)}\n"
            f"-DTUYA_CAMERA_{camera.upper()}=1\n"
            f"-DTUYA_HAS_CAMERA={int(camera != 'none')}\n")
