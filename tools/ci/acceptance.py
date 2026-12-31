"""Read one BoardSelfTest run. No automatic port discovery, flashing or credentials."""
import argparse
import json
from pathlib import Path
import secrets
import time


def collect(lines, token, board, required, expected=None, measurements=None):
    storage = None
    prefix = f"@test {token} "
    started = False
    results = {}
    for line in lines:
        if not line.startswith(prefix):
            continue
        event = line[len(prefix):].strip()
        if not started:
            if event != f"BEGIN {board}":
                raise ValueError(f"Unexpected start for {board}")
            started = True
        elif event == "END":
            if set(results) != set(required):
                raise ValueError("Missing tests: " + ", ".join(sorted(set(required) - results.keys())))
            if expected is not None and storage is None:
                raise ValueError("Missing storage measurements")
            return results
        elif event.startswith("layout "):
            fields = event.split()
            if ("storage" not in required or storage is not None or len(fields) != 8
                    or any(not f.isdecimal() or int(f) > 0xffffffff for f in fields[1:])):
                raise ValueError("Invalid or repeated layout")
            storage = dict(zip(("flash_mb", "physical_bytes", "ota0_offset", "ota0_bytes",
                                "ota1_offset", "ota1_bytes", "psram_bytes"), map(int, fields[1:])))
            if measurements is not None:
                measurements.update(storage)
            for key, value in (expected or {}).items():
                if storage[key] != value:
                    raise ValueError(f"Unexpected {key}: expected {value}, got {storage[key]}")
        else:
            fields = event.split()
            if len(fields) != 2 or fields[0] not in required or fields[0] in results:
                raise ValueError(f"Unexpected or repeated test event {event!r}, expected {required}")
            name, status = fields
            if status != "PASS":
                raise ValueError(f"{name} did not pass")
            results[name] = status
    raise TimeoutError("No complete response from BoardSelfTest")


def serial_lines(port, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        raw = port.readline(512)
        if raw.endswith(b"\n"):
            yield raw.decode("ascii", errors="replace").strip()


def expectations(args, settings):
    board = args.board
    chip = settings.get(board + ".build.chip")
    if not chip or args.timeout <= 0:
        raise ValueError("Unknown board or invalid timeout")
    features = settings[board + ".build.capabilities"].split(",")
    if args.i2c is not None and not 8 <= args.i2c <= 119:
        raise ValueError("Invalid 7-bit I2C address")
    if args.spi and "spi_loopback" not in features:
        raise ValueError(f"{board} has no available SPI loopback fixture")
    if args.i2c and "i2c" not in features:
        raise ValueError(f"{board} has no default I2C bus")
    required = ["clock", "memory"]
    expected = None
    if chip.startswith("esp32"):
        required.append("storage")
        prefix = board + ".menu.FlashSize."
        sizes = [int(v) for k, v in settings.items() if k.startswith(prefix) and k.endswith(".build.flash_mb")]
        if not sizes:
            sizes = [int(settings[board + ".build.flash_mb"])]
        selected = sizes[0] if args.flash_mb is None else args.flash_mb
        if selected not in sizes:
            raise ValueError(f"Unsupported layout for {board}, choose from {sizes} MB")
        expected = {"flash_mb": selected}
        if args.physical_flash_mb is not None:
            if args.physical_flash_mb < selected:
                raise ValueError("Physical flash cannot be smaller than the layout")
            expected["physical_bytes"] = args.physical_flash_mb * 1024**2
    elif args.flash_mb is not None or args.physical_flash_mb is not None:
        raise ValueError("Flash checks require an ESP board")
    if args.psram and board != "esp32s3":
        raise ValueError("Only generic esp32s3 offers a PSRAM menu")
    if chip == "esp32s3":
        mode = args.psram or settings.get(board + ".build.psram", "opi")
        required.append("psram_" + mode)
        if args.psram_mb is not None:
            if args.psram_mb < 0 or (mode == "none") != (args.psram_mb == 0):
                raise ValueError("PSRAM capacity disagrees with the mode")
            expected["psram_bytes"] = args.psram_mb * 1024**2
    elif args.psram_mb is not None:
        raise ValueError("PSRAM checks require ESP32-S3")
    required.extend(k for k in ("license", "wifi", "spi", "i2c") if getattr(args, k))
    return required, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", help="Board ID, e.g. esp32s3 or TUYA_T5AI_BOARD")
    parser.add_argument("--port", required=True)
    parser.add_argument("--wifi", action="store_true", help="require at least one visible AP")
    parser.add_argument("--license", action="store_true", help="require a provisioned test board")
    parser.add_argument("--spi", action="store_true", help="requires MOSI to MISO jumper")
    parser.add_argument("--i2c", type=lambda s: int(s, 0), help="known 7-bit fixture address")
    parser.add_argument("--psram", choices=["none", "qspi", "opi"], help="generic S3, defaults to opi")
    parser.add_argument("--flash-mb", type=int, help="expected Arduino flash layout, default first menu entry")
    parser.add_argument("--physical-flash-mb", type=int, help="exact chip capacity, may exceed the layout")
    parser.add_argument("--psram-mb", type=int, help="exact initialized S3 PSRAM capacity")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rows = (Path(__file__).resolve().parents[2] / "boards.txt").read_text().splitlines()
    settings = dict(row.split("=", 1) for row in rows if "=" in row)
    try:
        required, expected = expectations(args, settings)
    except ValueError as exc:
        parser.error(str(exc))
    flags = int(args.license) | (int(args.wifi) << 1) | (int(args.spi) << 2)
    board_name = settings[args.board + ".build.board"]
    token = secrets.token_hex(8)
    report = {"board": args.board, "tests": required, "status": "FAIL", "run": token}
    if expected is not None:
        report.update(expected=expected, measured={})
    try:
        import serial
        with serial.Serial(args.port, 115200, timeout=1, write_timeout=2) as port:
            time.sleep(2)
            port.reset_input_buffer()
            port.write(f"TEST {board_name} {token} {flags} {args.i2c or 0}\n".encode("ascii"))
            report["results"] = collect(serial_lines(port, args.timeout), token,
                                        board_name, required, expected, report.get("measured"))
        report["status"] = "PASS"
    except (ImportError, ValueError, OSError) as exc:
        report["error"] = str(exc)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
