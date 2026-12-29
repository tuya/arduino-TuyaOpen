"""Compile unmodified Library Manager examples and a combined client sketch."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from compile_matrix import compile_matrix

ROOT = Path(__file__).resolve().parent
LIBRARIES = {
    "PubSubClient": "2.8.0", "ArduinoJson": "7.4.2", "Bounce2": "2.71.0",
    "OneButton": "2.6.1", "TinyGPSPlus": "1.0.3", "NTPClient": "3.2.1",
    "Adafruit Unified Sensor": "1.1.15", "CRC32": "2.0.1",
    "ArduinoHttpClient": "0.6.1", "StreamUtils": "1.9.2",
}
ESP_LIBRARIES = {"Adafruit BusIO": "1.17.4", "RTClib": "2.1.4"}
# Exercise a different upstream sketch on each platform in addition to the
# shared integration sketch. BusIO's ARM fast GPIO path requires port registers.
EXAMPLES = {
    "t2": ("Bounce2", "bounce_basic"),
    "t3": ("OneButton", "FunctionalButton"),
    "ln882h": ("CRC32", "CRC32"),
    "TUYA_T5AI_BOARD": ("ArduinoJson", "JsonParserExample"),
    "esp32": ("TinyGPSPlus", "BasicExample"),
    "esp32c2": ("StreamUtils", "StringPrint"),
    "esp32c3": ("ArduinoJson", "JsonParserExample"),
    "esp32c6": ("Bounce2", "bounce_basic"),
    "esp32s3": ("RTClib", "ds3231"),
}


def version_key(value):
    # Library Manager indexes 2.8 as 2.8.0, but reports library.properties verbatim.
    fields = value.split(".")
    return fields + ["0"] * (3 - len(fields))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", help="install pins in the selected CLI user directory")
    parser.add_argument("--config-file")
    parser.add_argument("--board", choices=EXAMPLES, action="append")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--jobs", default=4, type=int)
    args = parser.parse_args()
    boards = args.board or [j["board"] for j in compile_matrix()["include"] if j["ecosystem"]]
    cli = ["arduino-cli"]
    if args.config_file:
        cli += ["--config-file", args.config_file]
    pins = dict(LIBRARIES)
    if any(b.startswith("esp32") for b in boards):
        pins.update(ESP_LIBRARIES)
    if args.install:
        subprocess.run(cli + ["lib", "update-index"], check=True)
        subprocess.run(cli + ["lib", "install"] + [f"{n}@{v}" for n, v in pins.items()], check=True)
    data = json.loads(subprocess.check_output(cli + ["lib", "list", "--json"]))
    installed = {item["library"]["name"]: item["library"] for item in data["installed_libraries"]}
    for name, version in pins.items():
        if name not in installed or version_key(installed[name]["version"]) != version_key(version):
            parser.error(f"Expected {name}@{version}. Use --install in an isolated CLI environment.")
    results = []
    for board in boards:
        examples = [EXAMPLES[board]]
        if board.startswith("esp32"):
            examples.append(("Adafruit BusIO", "i2c_readwrite"))
        sketches = [ROOT / "sketches/Ecosystem"]
        sketches += [Path(installed[n]["install_dir"]) / "examples" / example for n, example in examples]
        for sketch in sketches:
            print(f"Compiling {board} / {sketch.name}", flush=True)
            with TemporaryDirectory(prefix="Tuya Test ") as build:
                proc = subprocess.run(cli + ["compile", "--jobs", str(args.jobs), "--build-path", build,
                                              "-b", f"tuya_open:tuya_open:{board}", str(sketch)])
                binary = Path(build) / f"{sketch.name}.ino_QIO.bin"
                size = binary.stat().st_size if binary.is_file() else 0
                passed = proc.returncode == 0 and size > 0
            results.append({"board": board, "sketch": sketch.name, "bytes": size, "passed": passed})
            args.report.write_text(json.dumps({"versions": pins, "results": results}, indent=2) + "\n",
                                   encoding="utf-8")
    return int(not all(r["passed"] for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
