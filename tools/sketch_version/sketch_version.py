"""Sketch-owned firmware metadata shared by prebuild and binary export."""

import json
import logging
import re
from pathlib import Path

from .components import component_flags
from .hardware import hardware_flags
from .options import OPTIONS
from .resources import write_resources

DEFAULT_VERSION = OPTIONS["PROJECT_VERSION"]["default"]


def read_config(path):
    if not path.exists():
        return {}
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("appConfig.json must be an object")
    for key in config.keys() - OPTIONS.keys():
        if key.lower() in {"flash", "flashsize", "flash_mb", "psram", "storage", "usbmode", "partition"}:
            raise ValueError(f"{key} belongs in the Arduino Tools menu. Fixed boards use their board layout.")
        logging.warning("Ignoring unknown appConfig key %s. Available keys: %s", key, sorted(OPTIONS))
    version = config.get("PROJECT_VERSION", DEFAULT_VERSION)
    if not isinstance(version, str) or not re.fullmatch(OPTIONS["PROJECT_VERSION"]["pattern"], version):
        raise ValueError("PROJECT_VERSION must be a string in X.Y.Z format")
    if "TUYA_PRODUCT_ID" in config:
        pid = config["TUYA_PRODUCT_ID"]
        if not isinstance(pid, str) or not re.fullmatch(OPTIONS["TUYA_PRODUCT_ID"]["pattern"], pid):
            raise ValueError("Invalid TUYA_PRODUCT_ID")
    return config


def sketch_version_parse(filePath):
    return read_config(Path(filePath)).get("PROJECT_VERSION", DEFAULT_VERSION)


def sketch_version_write(jsonFile, outputDir, chip=None, vendor=None, board=None, storage=""):
    try:
        config = read_config(Path(jsonFile))
        output = Path(outputDir)
        output.mkdir(parents=True, exist_ok=True)
        # Replace both files even if the sketch has just removed appConfig.json.
        values = {"PROJECT_VERSION": config.get("PROJECT_VERSION", DEFAULT_VERSION)}
        if "TUYA_PRODUCT_ID" in config:
            values["TUYA_PRODUCT_ID"] = config["TUYA_PRODUCT_ID"]
        flags = "".join(f'-D{key}=\\"{value}\\"\n' for key, value in values.items())
        flags += storage + hardware_flags(config, chip, board)
        if "hardware" in config:
            values["hardware"] = config["hardware"]
        extra, libraries = component_flags(config.get("defines", {}), chip, vendor)
        logging.info("%s firmware %s, PID %s", board or chip, values["PROJECT_VERSION"],
                     "configured" if "TUYA_PRODUCT_ID" in values else "not supplied by JSON")
        if chip == "T5" and config.get("hardware", {}).get("display") != "none":
            logging.info("AI layout selection %s", config.get("defines", {}).get("TUYA_AI_UI", "BOT_UI_WECHAT"))
        flags += extra + write_resources(config, output, chip, vendor, libraries)
        if "defines" in config:
            values["defines"] = config["defines"]
        if "resources" in config:
            values["resources"] = config["resources"]
        (output / "appConfig.json").write_text(json.dumps(values), encoding="utf-8")
        (output / "appBuildDefine.txt").write_text(flags, encoding="utf-8")
        return True
    except (OSError, ValueError) as exc:
        logging.error("Cannot prepare %s: %s", jsonFile, exc)
        return False
