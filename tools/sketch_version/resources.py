"""Generate a sketch-local selection of the T5 AI resources shipped in vendor-T5."""
import json
import logging
from pathlib import Path

from .options import RESOURCES

LOCALES = {"zh-CN": "ZH", "en-US": "EN"}
FIELDS = RESOURCES.keys()


def selection(opts, chip, vendor):
    if chip != "T5":
        raise ValueError("resources requires a T5/T5AI board")
    if not isinstance(opts, dict) or opts.keys() - FIELDS:
        raise ValueError(f"resources must be an object with keys {sorted(FIELDS)}")
    root = Path(vendor) / "resources"
    if not (root / "resources.json").is_file():
        raise ValueError("Install vendor-T5 0.0.14 with the matching Arduino core")
    manifest = json.loads((root / "resources.json").read_text())
    if manifest.get("format") != 1:
        raise ValueError("Incompatible vendor-T5 resources")

    def choices(key, default, allowed):
        items = opts.get(key, default)
        if (not isinstance(items, list) or not items and key != "audio"
                or any(not isinstance(i, str) or i not in allowed for i in items)
                or len(set(items)) != len(items)):
            raise ValueError(f"Invalid resources.{key}, expected unique selections from {list(allowed)}")
        return items

    languages = choices("languages", RESOURCES["languages"]["default"], [k for k in LOCALES if k in manifest["languages"]])
    fonts = choices("fonts", RESOURCES["fonts"]["default"], manifest["fonts"])
    audio = choices("audio", languages, languages)
    lang = opts.get("defaultLanguage", languages[0])
    font = opts.get("defaultFont", fonts[0])
    if lang not in languages or font not in fonts:
        raise ValueError("Resource defaults must be included in languages and fonts")
    return dict(languages=languages, defaultLanguage=lang, fonts=fonts, defaultFont=font, audio=audio)


def write_resources(config, output, chip, vendor, libraries=""):
    flags = ""
    link = ""
    header = ""
    if "resources" in config:
        opts = selection(config["resources"], chip, vendor)
        logging.info("Resources %s, default %s, fonts %s, default %s, prompts %s",
                     opts["languages"], opts["defaultLanguage"], opts["fonts"], opts["defaultFont"], opts["audio"])
        flags = "-DTUYA_T5_RESOURCES=1\n"
        link = "-Wl,--wrap=ai_ui_get_text_font\n-Wl,--wrap=ai_audio_player_alert\n"
        header = "#pragma once\n"
        for key in ("languages", "audio"):
            for lang in opts[key]:
                header += f"#define TUYA_{key.upper()}_{LOCALES[lang]} 1\n"
        locale_order = [k for k in LOCALES if k in opts["languages"]]
        header += f'#define TUYA_DEFAULT_LOCALE_INDEX {locale_order.index(opts["defaultLanguage"])}\n'
        header += f'#define TUYA_DEFAULT_FONT_INDEX {opts["fonts"].index(opts["defaultFont"])}\n'
        header += "#define TUYA_TEXT_FONTS(X) " + " ".join(f"X({f})" for f in opts["fonts"]) + "\n"
    for filename, text in (("tuya_resource_selection.h", header), ("resourceLink.txt", libraries + link)):
        (output / filename).write_text(text, encoding="utf-8")
    return flags
