"""Plan vendor builds from an immutable Boards Manager index snapshot."""
import argparse
import json
from pathlib import Path
import re

if __package__:
    from .generate_index_json import HOSTS
else:
    from generate_index_json import HOSTS


def plan_vendors(config, base):
    existing = {}
    for tool in base["packages"][0]["tools"]:
        key = tool["name"].lower(), tool["version"]
        if key in existing:
            raise ValueError(f"Duplicate published tool: {key}")
        existing[key] = tool

    builds = {}
    for name, vendor in config["platforms"].items():
        if not vendor.get("enabled"):
            continue
        tool, version = vendor["toolName"], vendor["version"]
        published = existing.get((tool.lower(), version))
        if published is None:
            builds[name] = vendor
            continue
        filename = f"{tool}-{version}.{vendor.get('archiveType', 'tar.bz2')}"
        systems = published.get("systems", [])
        hosts = [system.get("host") for system in systems]
        if published["name"] != tool or set(hosts) != set(HOSTS) or len(hosts) != len(HOSTS):
            raise ValueError(f"Invalid published vendor {filename}")
        # Vendor archives bundle all supported hosts in one file.
        if len({(s.get("size"), s.get("checksum"), s.get("url")) for s in systems}) != 1:
            raise ValueError(f"Inconsistent host archives for {filename}")
        for system in systems:
            if (system.get("archiveFileName") != filename or not system.get("url", "").startswith("https://")
                    or not re.fullmatch(r"SHA-256:[0-9a-fA-F]{64}", system.get("checksum", ""))
                    or int(system.get("size", 0)) <= 0):
                raise ValueError(f"Invalid published archive for {filename}")
    return builds


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    config = json.loads(Path(__file__).with_name("package-config.json").read_text())
    base = json.loads(args.index.read_text())
    if any(p["version"] == args.version for p in base["packages"][0]["platforms"]):
        raise ValueError(f"Core {args.version} already published. Choose a new version.")
    builds = plan_vendors(config, base)
    matrix = [dict(platform=name, toolName=v["toolName"], sourceBranch=v["sourceBranch"],
                   sourceCommit=v.get("sourceCommit", "")) for name, v in builds.items()]
    print("vendor_matrix=" + json.dumps({"include": matrix}))
    print("has_vendors=" + str(bool(matrix)).lower())
    print("build_esp32=" + str("esp32" in builds).lower())
    print("packages=" + json.dumps(["arduino"] + [name for name in builds if name != "esp32"]))
