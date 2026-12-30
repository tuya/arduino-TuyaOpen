"""Build the ESP uploader for this host from a clean, pinned TyuTool checkout."""
import argparse
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

VERSION = "3.2.10"
COMMIT = "b355c18fbb707c9351f355340b54dee89662186f"
SOURCE = "https://github.com/tuya/tyutool.git"
HOSTS = {("Linux", "x86_64"): "linux", ("Windows", "amd64"): "windows",
         ("Darwin", "arm64"): "mac/arm64", ("Darwin", "x86_64"): "mac/x86_64"}


def build(output):
    host = HOSTS[platform.system(), platform.machine().lower()]
    name = "tyutool_cli.exe" if host == "windows" else "tyutool_cli"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def run(*args):
            return subprocess.run(args, cwd=root, check=True, stdout=subprocess.PIPE).stdout.strip()

        run("git", "-c", "core.autocrlf=false", "clone", "--depth=1", "--branch", "v" + VERSION, SOURCE, ".")
        if run("git", "rev-parse", "HEAD").decode() != COMMIT:
            raise ValueError("Unexpected TyuTool revision")
        # Normalize Git for Windows checkouts before applying to the LF source tree.
        patch = Path(__file__).with_name("arduino.patch").read_text(encoding="utf-8")
        subprocess.run(["git", "apply", "-"], cwd=root, input=patch.encode("utf-8"), check=True)
        run("cargo", "build", "--locked", "--release", "-p", "tyutool-cli")
        run("cargo", "test", "--locked", "--release", "-p", "tyutool-core", "--lib", "plugins::esp::common")
        target = Path(os.environ.get("CARGO_TARGET_DIR", "target"))
        binary = root / target / "release" / name
        if run(binary, "--version") != f"tyutool {VERSION}".encode():
            raise ValueError("Unexpected TyuTool version")
        # Exercise the real parser and plugin registry without using a serial port.
        for chip in ("esp32", "esp32c2", "esp32c3", "esp32c6", "esp32s3"):
            result = subprocess.run([binary, "--plain", "write", "-d", chip, "-p", root / "missing-port",
                                     "-b", "460800", "-s", "0x10000", "-f", root / "LICENSE.txt"],
                                    capture_output=True)
            if not result.returncode or b"cannot open port" not in result.stderr:
                raise RuntimeError(f"TyuTool failed the {chip} dispatch test: {result.stderr!r}")
        folder = output / host
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(binary, folder / name)
        shutil.copy2(root / "LICENSE.txt", folder / "tyutool-LICENSE.txt")
        (folder / "tyutool-NOTICE.txt").write_text(
            f"TyuTool {VERSION} ({SOURCE} @ {COMMIT})\n"
            "Arduino-TuyaOpen adds ESP32-C2 registration, distinguishes CDC UART bridges "
            "from native USB and enables ESP write verification.\n",
            encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
