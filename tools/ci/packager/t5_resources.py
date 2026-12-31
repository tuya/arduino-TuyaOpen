"""Add selectable AI resources to an immutable, ABI-compatible T5 release."""
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.request import urlopen


# Pin inputs independently of GitHub branch heads and local SDK checkouts.
DIGESTS = {
    "language/zh-CN/language.json": "492952f0a76d59714f049243957d4ad3bcc13d93a6933d0f4fe27e8b3b1ca86b",
    "language/en-US/language.json": "399caa34f100fae7ed56142282cbca0c74344b667d57ceefa976970776f88568",
    "src/local_alert_src_zh.c": "c2902c852dde550bdab08cbede4250707c241af7c83ea549b1c1b6e3f29164af",
    "src/local_alert_src_en.c": "dfb54d62a8d2a7467f073c502ab6c1d8de93e7dff6c8a67f91b7f7382ef5857c",
}


def checked_input(url, local, digest):
    if local:
        data = Path(local).read_bytes()
    else:
        with urlopen(url, timeout=120) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"T5 resource checksum mismatch: {local or url}")
    return data


def generate_resources(dest, commit):
    dest.mkdir()
    src = os.environ.get("TUYA_T5_ASSETS")

    def read(name):
        url = f"https://raw.githubusercontent.com/tuya/TuyaOpen/{commit}/src/components/ai/assets/{name}"
        return checked_input(url, Path(src) / name if src else None, DIGESTS[name]).decode()

    keys = None
    for locale in ("zh-CN", "en-US"):
        short = locale[:2]
        strings = json.loads(read(f"language/{locale}/language.json"))["strings"]
        if keys is None:
            keys = sorted(strings)
        if sorted(strings) != keys or not all(isinstance(s, str) for s in strings.values()):
            raise ValueError(f"Inconsistent T5 dictionary: {locale}")
        lines = [f'{{{json.dumps(k)}, {json.dumps(strings[k], ensure_ascii=False)}}},' for k in keys]
        (dest / f"text_{short}.inc").write_text("\n".join(lines) + "\n", encoding="utf-8")

        # Keep only the speech arrays. The upstream Kconfig guards select one
        # locale globally, whereas the sketch can select either or both.
        audio = read(f"src/local_alert_src_{short}.c")
        arrays = re.findall(r"const char (media_src_\w+)\[(\d+)\]\s*=\s*\{([^}]+)\};", audio)
        if len(arrays) < 13:
            raise ValueError(f"Incomplete T5 alerts: {locale}")
        with (dest / f"alerts_{short}.inc").open("w") as out:
            for name, size, data in arrays:
                if len(re.findall(r"0x[0-9a-fA-F]{2}", data)) != int(size):
                    raise ValueError(f"Unexpected audio length for {name}")
                # T5.ld aligns the final FLASH section to 64 KiB. Put the two
                # startup prompts in its existing read-only area to keep a full
                # bilingual chatbot from losing the last page to padding.
                if name == f"media_src_prologue_{short}":
                    out.write("#if defined(TUYA_AUDIO_ZH) && defined(TUYA_AUDIO_EN)\n"
                              '__attribute__((section(".ts2.rodata.tuya_alerts")))\n#endif\n')
                out.write(f"static const uint8_t {name}[{size}] = {{{data}}};\n")
    (dest / "resources.json").write_text(json.dumps({
        "format": 1, "sourceCommit": commit, "languages": ["zh-CN", "en-US"], "keys": keys,
        "fonts": ["puhui_14_1", "puhui_16_2", "puhui_16_4", "puhui_18_2",
                  "puhui_20_2", "puhui_20_4", "puhui_30_4"],
    }, indent=2) + "\n")
