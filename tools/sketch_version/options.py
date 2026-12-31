"""Read the same public options as the editor and the packaged example guide."""
import json
from pathlib import Path

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "appConfig.schema.json").read_text(encoding="utf-8"))
OPTIONS = SCHEMA["properties"]
HARDWARE = OPTIONS["hardware"]["properties"]
RESOURCES = OPTIONS["resources"]["properties"]


def reference(groups=None):
    def describe(name, field):
        yield name + "  " + field["description"]
        values = field.get("items", field)
        if "$ref" in values:
            values = SCHEMA["definitions"][values["$ref"].split("/")[-1]]
        if "enum" in values:
            yield "  Choices  " + ", ".join(json.dumps(v) for v in values["enum"])
        if "default" in field:
            yield "  Default  " + json.dumps(field["default"])

    yield "Edit appConfig.json next to the .ino file and rebuild."
    yield "On ESP32 choose Flash Size and PSRAM in Tools when available."
    yield "Fixed boards use their own settings. No SDK edits are needed."
    for name, field in OPTIONS.items():
        if name == "$schema" or ("properties" in field and groups is not None and name not in groups):
            continue
        yield ""
        yield from describe(name, field)
        for key, child in field.get("properties", {}).items():
            yield from describe(f"{name}.{key}", child)


if __name__ == "__main__":
    print("\n".join(reference()))
