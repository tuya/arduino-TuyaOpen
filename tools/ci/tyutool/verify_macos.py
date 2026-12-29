"""Run the ESP tools from the release directory layout without touching serial ports."""
import argparse
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory

from .build import VERSION
from ..packager.package_platform_esp32 import install_esp_tools
from ...upload_esp32 import esptool, host_tool

ARCH = {"macos-15": "arm64", "macos-15-intel": "x86_64"}


def verify(bundle, arch):
    if platform.system() != "Darwin" or platform.machine() != arch:
        raise RuntimeError(f"Expected a native macOS {arch} worker")
    with TemporaryDirectory(prefix="Arduino ESP ") as tmp:
        tools = Path(tmp, "packager-tools")
        host = f"mac/{arch}"
        install_esp_tools(Path(__file__).resolve().parents[1] / "data/esp32/packager-tools",
                          bundle, tools, hosts=(host,))
        writer = host_tool(tools, "tyutool_cli")
        reader = esptool(tools)
        for binary in (writer, reader):
            if Path(binary).parent != tools / host:
                raise ValueError(f"Wrong platform directory: {binary}")
            subprocess.run(["lipo", binary, "-verify_arch", arch], check=True)
        if subprocess.check_output([writer, "--version"], text=True).strip() != f"tyutool {VERSION}":
            raise ValueError("Unexpected installed TyuTool version")
        subprocess.run([reader, "version"], check=True)
        print(f"Verified macOS {arch} TyuTool {VERSION} and esptool")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("runner", choices=ARCH)
    args = parser.parse_args()
    verify(args.bundle, ARCH[args.runner])
