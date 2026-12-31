"""Use the packaged ESP-IDF flash recipe and the selected TuyaOpen table."""

import hashlib
import json
import logging
import platform
import shutil
import struct
import subprocess
from pathlib import Path


def host_tool(root, name):
    host = {"Windows": "windows", "Linux": "linux", "Darwin": "mac"}[platform.system()]
    folder = Path(root, host)
    if host == "mac":
        folder /= platform.machine()
    return str(folder / (name + ".exe" if host == "windows" else name))


def esptool(root):
    return host_tool(root, "esptool")


def upload_manifest(image, chip, board, flash_mb, tools, console=None):
    result = dict(chip=chip, board=board, flash_mb=int(flash_mb),
                  sha256=hashlib.sha256(image).hexdigest())
    if chip == "esp32s3":
        ram = Path(tools).parent.name
        if ram not in ("opi", "qspi", "none") or console not in ("uart", "usb"):
            raise ValueError("Invalid ESP32-S3 PSRAM or Serial selection")
        result.update(psram=ram, console=console)
    return result


def flash_profile(info):
    root = Path(info.tools_path)
    recipe = json.loads((root / "flash.json").read_text())
    size = info.flash_mb
    if recipe["chip"] != info.chip or size not in recipe["sizes"]:
        raise ValueError(f"Unsupported vendor/flash combination: {info.chip}, {size} MB")
    args = recipe["elf2image"]
    args[args.index("--flash_size") + 1] = f"{size}MB"
    return recipe


def ota_layout(table, offsets, flash_mb):
    # ESP-IDF binary partition entries are 32 bytes, followed by MD5 / padding.
    partitions = {}
    tuya_size = None
    end = offsets["partition-table"] + 0x1000
    if len(table) % 32 or len(table) > 0x1000:
        raise ValueError("Invalid ESP partition table size")
    for magic, kind, subtype, offset, length, label, flags in struct.iter_unpack("<HBBII16sI", table):
        if magic in (0xEBEB, 0xFFFF):
            break
        if magic != 0x50AA or offset < end or not length or offset + length > flash_mb * 1024**2:
            raise ValueError("Invalid, overlapping or oversized ESP partition")
        end = offset + length
        # tkl_flash.c looks up this partition by label, then uses offsets
        # for a key sector, 32 KiB KV, 96 KiB user files and a protected sector.
        if kind == 1 and label.rstrip(b"\0") == b"tuya":
            if tuya_size is not None:
                raise ValueError("Duplicate tuya data partition")
            tuya_size = length
        if (kind, subtype) in ((0, 0x10), (0, 0x11), (1, 0)):
            if (kind, subtype) in partitions:
                raise ValueError("Duplicate OTA partition")
            partitions[kind, subtype] = (offset, length)
    if len(partitions) != 3:
        raise ValueError("Missing OTA slot or OTA data partition")
    if not tuya_size or tuya_size < 0x22000:
        raise ValueError("Missing or undersized tuya data partition")
    ota0, ota1 = partitions[0, 0x10], partitions[0, 0x11]
    if ota0[0] != offsets["app"] or partitions[1, 0][0] != offsets["otadata"]:
        raise ValueError("Partition offsets disagree with ESP-IDF")
    if partitions[1, 0][1] != 8192 or any(start % 65536 or size % 4096 for start, size in (ota0, ota1)):
        raise ValueError("Invalid OTA data size or OTA slot alignment")
    return (ota0, ota1), partitions[1, 0]


def app_limit(table, offsets, flash_mb, otadata_size=0):
    slots, data = ota_layout(table, offsets, flash_mb)
    if otadata_size > data[1]:
        raise ValueError("OTA data image exceeds partition")
    return min(length for _, length in slots)


def verify_image(info, offsets, table):
    # ESP-IDF puts esp_app_desc_t after the 24-byte image and 8-byte segment headers.
    with open(info.bin_file_QIO, "rb") as image:
        for name in ("bootloader", "app"):
            image.seek(offsets[name])
            header = image.read(4)
            if len(header) != 4 or header[0] != 0xE9 or 1 << (header[3] >> 4) != info.flash_mb:
                raise ValueError(f"Unexpected {name} image header or flash size")
        image.seek(offsets["partition-table"])
        if image.read(len(table)) != table:
            raise ValueError("Merged partition table differs from selected layout")
        image.seek(offsets["app"] + 32)
        magic, version, board = struct.unpack("<I12x32s32s", image.read(80))
        if (magic != 0xABCD5432 or version.rstrip(b"\0") != info.sketch_version.encode()
                or board.rstrip(b"\0") != info.board.encode()):
            raise ValueError("ESP application descriptor does not match sketch version and board")


def get_qio_binary_esp32(info):
    offsets = flash_profile(info)["offsets"]
    root = Path(info.tools_path)
    table = root / f"partitions_{info.flash_mb}M.bin"
    app = Path(info.bin_file)
    otadata = root / "ota_data_initial.bin"
    partition_data = table.read_bytes()
    limit = app_limit(partition_data, offsets, info.flash_mb, otadata.stat().st_size)
    if app.stat().st_size > limit:
        raise ValueError(f"Application exceeds OTA slot: {app.stat().st_size} > {limit} bytes")

    def output(suffix):
        return str(Path(info.output_path, f"{info.sketch_name}_{suffix}_{info.sketch_version}.bin"))

    info.bin_file_QIO = output("QIO")
    command = [esptool(info.esp_tools), "--chip", info.chip, "merge_bin",
               "--flash_size", f"{info.flash_mb}MB", "-o", info.bin_file_QIO]
    files = {"bootloader": root / "bootloader.bin", "partition-table": table,
             "otadata": otadata, "app": app}
    end = 0
    for name, path in sorted(files.items(), key=lambda item: offsets[item[0]]):
        offset = offsets[name]
        if offset < end or not path.stat().st_size:
            raise ValueError(f"Empty or overlapping image: {name}")
        command.extend([hex(offset), str(path)])
        end = offset + path.stat().st_size
    subprocess.run(command, check=True)
    verify_image(info, offsets, partition_data)
    if Path(info.bin_file_QIO).read_bytes()[offsets["app"]:] != app.read_bytes():
        raise ValueError("Merged ESP application differs from the original image")
    info.bin_file_UA, info.bin_file_UG = output("UA"), output("UG")
    shutil.copy2(app, info.bin_file_UA)
    app.replace(info.bin_file_UG)
    logging.info("%s (%s, %d MB) app %d/%d bytes", info.board, info.chip, info.flash_mb,
                 Path(info.bin_file_UA).stat().st_size, limit)
    return True
