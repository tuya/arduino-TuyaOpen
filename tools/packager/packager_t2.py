#coding=utf-8
# packager/packager.py

import os
import logging
import subprocess
import json
import platform

from pathlib import Path
import shutil
import tempfile


APP_OFFSET = 0x11000
APP_SIZE = 1150832


def _has_application(image, app):
    # Each 32-byte payload block is followed by a two-byte CRC.
    if not app or len(image) != APP_OFFSET + APP_SIZE:
        return False
    for index in range(0, len(app), 32):
        offset = APP_OFFSET + (index // 32) * 34
        block = app[index:index + 32]
        if image[offset:offset + len(block)] != block:
            return False
    return True


def t2_combine_qio_ate(outfile, size, files):
        if len(files) < 2 or len(files) % 2 != 0:
            logging.error("Files and offsets must be provided in pairs.")
            return False

        sorted_files = [(files[i], int(files[i + 1])) for i in range(0, len(files), 2)]

        total_size = 0
        occupied = 0

        for file_path, ofs in sorted_files:
            if not os.path.exists(file_path):
                logging.error(f"File not found: {file_path}")
                return False

            file_size = os.path.getsize(file_path)
            logging.debug(f"file: {file_path} ofs: {ofs} size: {file_size}")

            if ofs + file_size > size:
                logging.error(f"{file_path} is too big or its offset is incorrect.")
                return False

            if ofs < occupied:
                logging.error("Address conflicts.")
                logging.error(f"{ofs} --- {occupied}")
                return False

            occupied = ofs + file_size
            total_size += file_size

        if total_size > size:
            logging.error("Error: total file size is greater than output file size")
            return False

        if os.path.exists(outfile):
            os.remove(outfile)

        logging.debug("--- start -----------------")
        with open(outfile, 'wb') as fout:
            for file_path, ofs in sorted_files:
                with open(file_path, 'rb') as fin:
                    file_data = fin.read()
                    fout.seek(ofs)
                    fout.write(file_data)
                    logging.debug(f"write {file_path}, seek {ofs}, write {len(file_data)}")
                    logging.debug("--------------------")
        logging.debug("--- end -----------------")
        return True

def get_qio_binary_t2(chip_info):
    if platform.system() == 'Windows':
        encrypt_tool = os.path.join(chip_info.tools_path, 'windows', 'encrypt.exe')
        t2_packager_tool = os.path.join(chip_info.tools_path, 'windows', 'beken_packager.exe')
    elif platform.system() == 'Linux':
        encrypt_tool = os.path.join(chip_info.tools_path, 'linux', 'encrypt')
        t2_packager_tool = os.path.join(chip_info.tools_path, 'linux', 'beken_packager')
    else:
        logging.error(f"Unsupported platform: {platform.system()}")
        return False
    
    t2_bootloader = os.path.join(chip_info.tools_path, "t2_bootloader_enc.bin")
    t2_ate_file = os.path.join(chip_info.tools_path, "t2_ate")

    logging.debug(f"encrypt_tool: {encrypt_tool}")
    logging.debug(f"t2_packager_tool: {t2_packager_tool}")
    logging.debug(f"t2_bootloader: {t2_bootloader}")
    logging.debug(f"t2_ate_file: {t2_ate_file}")

    if not os.path.exists(encrypt_tool) or not os.path.exists(t2_packager_tool):
        logging.error("encrypt tool or beken packager tool not exists")
        return False
    
    if not os.path.exists(t2_bootloader) or not os.path.exists(t2_ate_file):
        logging.error("t2_bootloader or t2_ate not found")
        return False

    # Beken passes filenames through an unquoted shell command internally.
    # Keep even sketch names and absolute Windows paths out of that command.
    chip_info.bin_file_QIO = None
    with tempfile.TemporaryDirectory(prefix="t2-", dir=chip_info.output_path) as tmp:
        work = Path(tmp)
        shutil.copyfile(chip_info.bin_file, work / "app.bin")
        shutil.copyfile(t2_bootloader, work / "boot_enc.bin")
        encrypt_command = [
            encrypt_tool, "app.bin", '510fb093', 'a3cbeadc', '5993a17e', 'c7adeb03', '10000'
        ]
        encrypted = work / "app_enc.bin"
        if (subprocess.run(encrypt_command, cwd=tmp).returncode != 0 or
                not encrypted.is_file() or not encrypted.stat().st_size):
            logging.error("T2 encryption failed")
            return False

        config = {
            "count": 4,
            "magic": "RT-Thread",
            "section": [
                {"firmware": "boot_enc.bin", "partition": "bootloader", "size": "68K",
                 "start_addr": "0x00000000", "version": "1.00"},
                {"firmware": "app_enc.bin", "partition": "app", "size": str(APP_SIZE),
                 "start_addr": f"0x{APP_OFFSET:08x}", "version": "1.00"},
            ],
            "version": "0.1",
        }
        (work / "config.json").write_text(json.dumps(config), encoding="ascii")
        result = subprocess.run([t2_packager_tool, "config.json"], cwd=tmp, stdin=subprocess.DEVNULL)
        image = work / "all_1.00.bin"
        if result.returncode != 0 or not image.is_file():
            logging.error("T2 firmware packaging failed")
            return False

        # The packer can leave a fully sized, blank app partition on failure.
        if not _has_application(image.read_bytes(), encrypted.read_bytes()):
            logging.error("T2 application partition is missing or incomplete")
            return False

        target = os.path.join(chip_info.output_path, f"{chip_info.sketch_name}_QIO_{chip_info.sketch_version}.bin")
        if not t2_combine_qio_ate(target, 2097152, [str(image), "0", t2_ate_file, "1253376"]):
            return False
        chip_info.bin_file_QIO = target

    # Print build success information
    qio_bin_name = os.path.basename(chip_info.bin_file_QIO)
    
    logging.info("")
    logging.info("[NOTE]:")
    logging.info("====================[ BUILD SUCCESS ]====================")
    logging.info(f" Target    : {qio_bin_name}")
    logging.info(f" Output    : {chip_info.output_path}")
    logging.info(f" Chip      : {chip_info.chip}")
    logging.info(f" Board     : {chip_info.board}")
    logging.info(f" Framework : Arduino")
    logging.info("========================================================")

    return True


