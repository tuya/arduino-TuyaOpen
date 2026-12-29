"""Read one BoardSelfTest run. No automatic port discovery, flashing or credentials."""
import argparse
import json
from pathlib import Path
import secrets
import time


def collect(lines, token, board, required):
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
            return results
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", help="Board ID, e.g. esp32s3 or TUYA_T5AI_BOARD")
    parser.add_argument("--port", required=True)
    parser.add_argument("--wifi", action="store_true", help="require at least one visible AP")
    parser.add_argument("--license", action="store_true", help="require a provisioned test board")
    parser.add_argument("--spi", action="store_true", help="requires MOSI to MISO jumper")
    parser.add_argument("--i2c", type=lambda s: int(s, 0), help="known 7-bit fixture address")
    parser.add_argument("--psram", choices=["none", "qspi", "opi"], help="generic S3, defaults to opi")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rows = (Path(__file__).resolve().parents[2] / "boards.txt").read_text().splitlines()
    settings = dict(row.split("=", 1) for row in rows if "=" in row)
    chip = settings.get(args.board + ".build.chip")
    if not chip or args.timeout <= 0:
        parser.error("Unknown board or invalid timeout")
    if args.i2c is not None and not 8 <= args.i2c <= 119:
        parser.error("Invalid 7-bit I2C address")
    if args.psram and args.board != "esp32s3":
        parser.error("Only generic esp32s3 offers a PSRAM menu")
    if args.spi and args.board in ("ln882h", "XH_WB5E"):
        parser.error("Board lacks full duplex or a known SCK")
    required = ["clock", "memory"]
    if chip.startswith("esp32"):
        required.append("storage")
    if chip == "esp32s3":
        mode = args.psram or settings.get(args.board + ".build.psram", "opi")
        required.append("psram_" + mode)
    required.extend(k for k in ("license", "wifi", "spi", "i2c") if getattr(args, k))
    flags = int(args.license) | (int(args.wifi) << 1) | (int(args.spi) << 2)
    board_name = settings[args.board + ".build.board"]
    token = secrets.token_hex(8)
    report = {"board": args.board, "tests": required, "status": "FAIL", "run": token}
    try:
        import serial
        with serial.Serial(args.port, 115200, timeout=1, write_timeout=2) as port:
            time.sleep(2)
            port.reset_input_buffer()
            port.write(f"TEST {board_name} {token} {flags} {args.i2c or 0}\n".encode("ascii"))
            report["results"] = collect(serial_lines(port, args.timeout), token,
                                        board_name, required)
        report["status"] = "PASS"
    except (ImportError, ValueError, OSError) as exc:
        report["error"] = str(exc)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
