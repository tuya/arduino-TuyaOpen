"""Release tests derived from the boards actually shipped in the core."""

from itertools import product
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "libraries/AIcomponents/examples/00_IoT_SimpleExample/00_IoT_SimpleExample.ino"
ESP_LIBRARIES = {"BLE", "DNSServer", "HTTPClient", "Log", "MQTTClient", "SPI",
                 "Ticker", "TuyaIoT", "WiFi", "Wire"}


def compile_matrix():
    boards = (ROOT / "boards.txt").read_text(encoding="utf-8")
    sketches = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "libraries").rglob("*.ino"))
    settings = dict(row.split("=", 1) for row in boards.splitlines() if "=" in row)
    jobs = []
    for board, chip in re.findall(r"^(\w+)\.build\.chip=(\w+)$", boards, re.M):
        features = settings[board + ".build.capabilities"].split(",")
        selected = [BASE]
        if chip == "T5":
            selected = [path for path in sketches if board == "TUYA_T5AI_BOARD"
                        or not path.endswith("/T5AI_Expansion/T5AI_Expansion.ino")]
        elif chip.startswith("esp32") and board == chip:
            # boards/ESP32/TKL_Kconfig disables BT on C2 to leave heap for Wi-Fi.
            libraries = ESP_LIBRARIES - {"BLE"} if chip == "esp32c2" else ESP_LIBRARIES
            selected += [path for path in sketches if path.split("/")[1] in libraries]
        elif chip.startswith("esp32"):
            selected += ["libraries/SPI/examples/spiDemo/spiDemo.ino",
                         "libraries/Wire/examples/masterWriter/masterWriter.ino"]
        if "pcm_chat" in features:
            selected.append("libraries/AIcomponents/examples/YourChatBot/YourChatBot.ino")
        if chip != "T5":
            selected.append("libraries/Peripherals/examples/BoardCheck/BoardCheck.ino")
        sizes = re.findall(rf"^{board}\.menu\.FlashSize\.(\w+)=", boards, re.M)
        # Exercise every supported S3 combination with the IoT sketch.
        # Fixed boards have no memory/console menu and need no extra builds.
        ram = re.findall(rf"^{board}\.menu\.PSRAM\.(\w+)=", boards, re.M)
        console = re.findall(rf"^{board}\.menu\.USBMode\.(\w+)=", boards, re.M)
        options = [f"FlashSize={n}" for n in sizes]
        if ram or console:
            if not (ram and console and sizes):
                raise ValueError(f"{board}: incomplete S3 menu")
            options = [f"FlashSize={n},PSRAM={r},USBMode={c}" for n, r, c in product(sizes, ram, console)]
        # All boards support Tuya IoT. Compile the hardware acceptance firmware even
        # for boards that do not have an attached runner in CI.
        if BASE not in selected:
            raise ValueError(f"{board}: missing IoT coverage")
        selected.append("tools/ci/sketches/BoardSelfTest/BoardSelfTest.ino")
        representative = board == chip or board == "TUYA_T5AI_BOARD"
        jobs.append({"board": board, "ecosystem": representative, "sketches": ";".join(selected), "extra_options": ";".join(options[1:])})
    if not jobs:
        raise ValueError("No boards found")
    return {"include": jobs}


if __name__ == "__main__":
    print(json.dumps(compile_matrix(), separators=(",", ":")))
