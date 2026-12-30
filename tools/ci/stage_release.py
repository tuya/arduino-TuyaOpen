"""Verify downloaded CI artifacts before making any changes to a Release."""

import hashlib
import json
from pathlib import Path
import shutil
import sys

if __package__:
    from .vendor_plan import plan_vendors
else:
    from vendor_plan import plan_vendors


def stage_release(artifacts, output, version, config, *, candidate=False, base=None):
    expected = {f"arduino_tuya_open-{version}.zip"}
    vendors = plan_vendors(config, base) if base is not None else config["platforms"]
    for platform in vendors.values():
        if platform.get("enabled"):
            expected.add(f"{platform['toolName']}-{platform['version']}.{platform['archiveType']}")

    files = {}
    for manifest in sorted(artifacts.glob("*/manifest.json")):
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if data.get("compile_only") and not candidate:
            raise ValueError(f"Cannot publish compile-only artifact: {manifest}")
        if data["version"] != version:
            raise ValueError(f"Wrong release version in {manifest}")
        for item in data["artifacts"]:
            name = item["name"]
            if name not in expected or name in files:
                raise ValueError(f"Unexpected or duplicate release artifact: {name}")
            path = manifest.parent / name
            if not path.is_file() or not path.stat().st_size or str(path.stat().st_size) != item["size"]:
                raise ValueError(f"Missing or wrong size: {name}")
            with path.open("rb") as stream:
                checksum = "SHA-256:" + hashlib.file_digest(stream, "sha256").hexdigest()
            if checksum != item["checksum"]:
                raise ValueError(f"Checksum mismatch: {name}")
            files[name] = (path, dict(item, path=name))

    missing = expected - files.keys()
    if missing:
        raise ValueError(f"Missing release artifacts: {sorted(missing)}")

    # Use a fresh directory. Never upload unrelated archives from other jobs.
    output.mkdir()
    for name, (source, _) in files.items():
        shutil.copyfile(source, output / name)
    merged = dict(version=version, artifacts=[entry for _, entry in files.values()])
    if candidate:
        merged["compile_only"] = True
    (output / "manifest.json").write_text(json.dumps(merged, indent=2), encoding="utf-8")


if __name__ == "__main__":
    config = json.loads(Path(__file__).with_name("package-config.json").read_text(encoding="utf-8"))
    stage_release(Path("artifacts"), Path("upload"), sys.argv[1], config,
                  base=json.loads(Path("global_index.json").read_text()))
