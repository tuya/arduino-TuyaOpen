"""Resolve supported application macros against the installed vendor manifest."""
import json
from pathlib import Path
import re


def component_flags(defines, chip, vendor):
    if not isinstance(defines, dict):
        raise ValueError("appConfig.defines must be an object")
    if not defines:
        return "", ""
    if chip != "T5" or not vendor:
        raise ValueError("Component selection requires T5/T5AI and vendor-T5 0.0.14")
    # Custom LVGL is implemented by Arduino and needs no vendor UI archive.
    if defines == {"TUYA_AI_UI": "BOT_UI_USER"}:
        return "-DTUYA_AI_UI=BOT_UI_USER\n", ""
    root = Path(vendor)
    path = root / "capabilities.json"
    if not path.is_file():
        raise ValueError("Install vendor-T5 0.0.14 with the matching Arduino core")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("format") != 1 or manifest.get("target") != "t5":
        raise ValueError("Incompatible T5 component manifest")
    available = manifest.get("components", {})
    flags, link = [], []
    for key, value in defines.items():
        choices = available.get(key)
        if key != "TUYA_AI_UI" or not isinstance(choices, dict):
            raise ValueError(f"Unsupported application macro: {key}")
        if not isinstance(value, str) or not re.fullmatch(r"BOT_UI_[A-Z0-9_]+", value) or value not in choices:
            raise ValueError(f"Invalid {key}, expected one of {[*choices, 'BOT_UI_USER']}")
        library = choices[value]
        if (not isinstance(library, str) or not re.fullmatch(r"lib[a-z0-9_]+\.a", library)
                or not (root / "libs" / library).is_file()):
            raise ValueError(f"Missing or invalid vendor library for {value}")
        flags.append(f"-D{key}={value}\n")
        if library != "libtuyaos.a":  # Already included by the platform.
            link.append(f"-l{library[3:-2]}\n")
    return "".join(flags), "".join(link)
