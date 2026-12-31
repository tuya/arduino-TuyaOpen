"""ESP uploads default to a single application slot. Never retry as full flash."""

import binascii
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from .packager.packager_esp32 import esptool, host_tool, ota_layout, upload_manifest
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from packager.packager_esp32 import esptool, host_tool, ota_layout, upload_manifest


def selected_slot(data):
    # ESP-IDF 5.4 bootloader_common_loader.c and app_update/otatool.py.
    # Require stable OTA state before replacing the boot-selected application.
    if len(data) != 8192:
        raise ValueError("Expected two OTA data sectors")
    sequences = []
    for offset in (0, 4096):
        entry = data[offset:offset + 32]
        if entry == b"\xff" * 32:
            continue
        seq, state, crc = struct.unpack("<I20xII", entry)
        if seq in (0, 0xffffffff) or crc != binascii.crc32(entry[:4], 0xffffffff):
            raise ValueError("Damaged OTA data, upload stopped")
        if state in (3, 4):  # invalid or aborted
            continue
        if state not in (2, 0xffffffff):
            raise ValueError("OTA update pending or unknown state, upload stopped")
        sequences.append(seq)
    if not sequences:
        if data == b"\xff" * len(data):
            return 0
        raise ValueError("Cannot determine the boot slot")
    return (max(sequences) - 1) % 2


def check_device_capacity(command, flash_mb):
    # A short merged image can fit even when its second OTA slot cannot.
    probe = subprocess.run(command + ["--after", "no_reset", "flash_id"],
                           stdout=subprocess.PIPE, check=True)
    match = re.search(rb"Detected flash size:\s*(\d+)\s*MB\b", probe.stdout, re.I)
    if not match:
        raise ValueError("Cannot determine physical Flash size, no data written")
    detected = int(match[1])
    if detected < flash_mb:
        raise ValueError(f"Board has {detected} MB Flash, selected layout requires {flash_mb} MB. "
                         "Check Tools > Flash Size and board model, then recompile.")
    print(f"Flash: device {detected} MB, selected OTA layout {flash_mb} MB", flush=True)


def upload(root, chip, port, baud, binary, mode, tools, flash_mb, board, console=None):
    if mode not in ("app", "full"):
        raise ValueError("Choose app or full upload mode")
    # esptool is restricted to read-only probes. Never retry a TyuTool write.
    command = [esptool(root), "--chip", chip, "--port", port, "--baud", baud]
    writer = host_tool(root, "tyutool_cli")
    recipe = json.loads(Path(tools, "flash.json").read_text())
    if chip != recipe["chip"] or int(flash_mb) not in recipe["sizes"]:
        raise ValueError("Unexpected chip or flash capacity")
    offsets = recipe["offsets"]
    table = Path(tools, f"partitions_{flash_mb}M.bin").read_bytes()
    slots, (ota_offset, ota_size) = ota_layout(table, offsets, int(flash_mb))
    image = Path(binary).read_bytes()
    manifest = Path(binary).with_suffix(".json")
    if not manifest.is_file() or json.loads(manifest.read_text(encoding="utf-8")) != upload_manifest(
            image, chip, board, flash_mb, tools, console):
        raise ValueError("Firmware or board layout changed (Flash/PSRAM/console). Recompile before uploading.")
    pt = offsets["partition-table"]
    boot = offsets["bootloader"]
    app = image[offsets["app"]:]
    if (image[pt:pt + len(table)] != table or len(app) < 112 or app[0] != 0xe9
            or image[boot] != 0xe9 or image[boot + 3] >> 4 != app[3] >> 4
            or image[boot + 12:boot + 14] != app[12:14] or 1 << (app[3] >> 4) != int(flash_mb)
            or len(app) > min(length for _, length in slots)):
        raise ValueError("Image does not match the selected board layout, recompile first")
    if not Path(writer).is_file():
        raise ValueError("Missing ESP TyuTool. Install the matching vendor-esp32 package.")
    check_device_capacity(command, int(flash_mb))

    with tempfile.TemporaryDirectory(prefix="tuya-upload-") as temp:
        def write(address, data):
            # Use exactly the validated bytes, even if another compile replaces the QIO.
            payload = Path(temp, "firmware.bin")
            payload.write_bytes(data)
            subprocess.run([writer, "--plain", "write", "-d", chip, "-p", port, "-b", baud,
                            "-s", hex(address), "-f", str(payload)], check=True)

        if mode == "full":
            print("Full upload overwrites NVS and OTA state!", flush=True)
            write(0, image)
            return

        def read_flash(offset, size):
            path = Path(temp, f"{offset:x}.bin")
            subprocess.run(command + ["--after", "no_reset", "read_flash",
                                      hex(offset), hex(size), str(path)], check=True)
            result = path.read_bytes()
            if len(result) != size:
                raise ValueError("Incomplete flash read")
            return result

        # Read bootloader and partition table only. Never copy NVS to the host.
        installed = read_flash(0, pt + len(table))
        if (installed[pt:] != table or installed[boot:boot + 4] != image[boot:boot + 4]
                or installed[boot + 12:boot + 14] != app[12:14]):
            raise ValueError("Bootloader or layout differs. Back up data before selecting Full image.")
        slot = selected_slot(read_flash(ota_offset, ota_size))
        address, length = slots[slot]
        if address % 4096 or (len(app) + 4095) // 4096 * 4096 > length:
            raise ValueError("Application erase range exceeds OTA slot")
        print(f"Application only: OTA_{slot} at {address:#x}", flush=True)
        write(address, app)


if __name__ == "__main__":
    try:
        upload(*sys.argv[1:])
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"ESP upload failed: {exc}")
