#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import platform
import logging
import argparse
from pathlib import Path
from types import SimpleNamespace

toolspath = os.path.dirname(os.path.realpath(__file__))
toolspath = os.path.normpath(toolspath)

sys.path.insert(0, os.path.join(toolspath))
import sketch_version

sketch_config_json_name = 'appConfig.json'

def log_config(level=logging.INFO):
    FORMAT = '[%(levelname)-8s][%(asctime)s][%(filename)s:%(lineno)d]%(message)s'
    logging.basicConfig(
        level=level,
        format=FORMAT,
        datefmt='%H:%M:%S'
    )

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sketch-path", type=str, required=True, help="path to sketch")
    parser.add_argument("--build-path", type=str, required=True, help="path to build")
    parser.add_argument("--flash-mb", type=int)
    parser.add_argument("--psram", choices=["opi", "qspi", "none"])
    parser.add_argument("--console", choices=["uart", "usb"])
    parser.add_argument("--vendor-path", default="")
    parser.add_argument("--board", default="")
    parser.add_argument("--chip", type=str, required=True, help="chip type")
    parser.add_argument("-v", "--verbose", action='store_true', help="verbose output")
    return parser.parse_args()

def storage_flags(args):
    if not args.chip.startswith("esp32"):
        return ""
    from packager.packager_esp32 import app_limit, flash_profile, ota_layout
    vendor = Path(args.vendor_path)
    tools = vendor / "packager-tools"
    profile = flash_profile(SimpleNamespace(chip=args.chip, flash_mb=args.flash_mb, tools_path=tools))
    table = (tools / f"partitions_{args.flash_mb}M.bin").read_bytes()
    limit = app_limit(table, profile["offsets"], args.flash_mb, (tools / "ota_data_initial.bin").stat().st_size)
    detail = ""
    if args.chip == "esp32s3":
        if (vendor.parent.name, vendor.name) != (args.psram, args.console):
            raise ValueError("Selected PSRAM or console does not match the ESP32-S3 SDK")
        detail = f", PSRAM {args.psram}, console {args.console}"
    logging.info("%s | Flash %d MB, dual OTA, max sketch %d bytes%s", args.board, args.flash_mb, limit, detail)
    slots, _ = ota_layout(table, profile["offsets"], args.flash_mb)
    return f"-DTUYA_OTA_SLOT_BYTES={limit}\n" + "".join(
        f"-DTUYA_OTA{i}_OFFSET={start}\n-DTUYA_OTA{i}_BYTES={size}\n"
        for i, (start, size) in enumerate(slots))


if __name__ == "__main__":
    args = parse_args()
    if args.verbose:
        log_config(logging.DEBUG)
    else:
        log_config()

    logging.debug(f"platform system: {platform.system()}")

    if platform.system() == "Darwin" and args.chip == "t2":
        logging.error("t2 not support Darwin")
        sys.exit(1)

    logging.debug(f"Toolspath: {toolspath}")

    # Copy sketch/appConfig.json -> /tmp/.../tuyaTmp/appConfig/appConfig.json
    app_config_json = os.path.join(args.sketch_path, sketch_config_json_name)
    app_config_dir = os.path.join(args.build_path, "tuyaTmp", 'appConfig')
    try:
        storage = storage_flags(args)
    except (OSError, KeyError, ValueError) as exc:
        logging.error("Cannot prepare storage for %s: %s", args.board, exc)
        sys.exit(1)
    if not sketch_version.sketch_version_write(app_config_json, app_config_dir, args.chip, args.vendor_path, args.board, storage):
        sys.exit(1)

    sys.exit(0)
