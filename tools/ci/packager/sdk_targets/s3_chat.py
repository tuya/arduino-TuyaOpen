"""Build-time fixes for the AI-capable ESP32-S3 OPI/UART SDK.

Run only in the private, pinned TuyaOpen checkout. The generic switch_demo
profiles and the released T5 SDK have different audio and memory layouts.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import shlex
import subprocess
import tempfile

from ..s3_profiles import replace_once

APP = Path("apps/tuya.ai/your_chat_bot")
MODES = ("hold", "oneshot", "wakeup", "free")
INPUT = Path("tuyaopen-core/agent-core/svc_ai_agent/src/tuya_ai_input.c")


def mode_source(source):
    # The Arduino mode task already polls every 20 ms. A per-mode deadline
    # avoids both allocating a timer per switch and deleting a timer whose
    # callback is running outside the core timer manager's lock.
    source = replace_once(source, "static TIMER_ID        sg_enter_idle_timer = NULL;",
                          "static uint32_t sg_idle_since;\nstatic bool sg_idle_armed;")
    arm = "tal_sw_timer_start(sg_enter_idle_timer, sg_wakeup_time_ms, TAL_TIMER_ONCE);"
    stop = "tal_sw_timer_stop(sg_enter_idle_timer);"
    if source.count(arm) != 2 or source.count(stop) != 2:
        raise ValueError("Unexpected idle timer lifecycle")
    source = source.replace(arm, "sg_idle_since = (uint32_t)tal_system_get_millisecond();\n    sg_idle_armed = true;")
    source = source.replace(stop, "sg_idle_armed = false;")
    source = replace_once(source, "static void __ai_mode_enter_idle_time_cb(TIMER_ID timer_id, void *arg)",
                          "static void __ai_mode_check_idle(void)")
    source = replace_once(source, "tal_sw_timer_start(timer_id, sg_wakeup_time_ms, TAL_TIMER_ONCE);",
                          "sg_idle_since = (uint32_t)tal_system_get_millisecond();")
    source = replace_once(source, """    //create idle timer
    TUYA_CALL_ERR_RETURN(tal_sw_timer_create(__ai_mode_enter_idle_time_cb, NULL, &sg_enter_idle_timer));""",
                          "    sg_idle_armed = false;")
    source = replace_once(source, "    sg_mode_cur_state = AI_MODE_STATE_INVALID;",
                          "    sg_idle_armed = false;\n    sg_mode_cur_state = AI_MODE_STATE_INVALID;")
    return replace_once(source, "    if(sg_mode_cur_state == sg_mode_set_state) {", """    if(sg_mode_cur_state == sg_mode_set_state) {
        if (sg_idle_armed &&
            (uint32_t)(tal_system_get_millisecond() - sg_idle_since) >= sg_wakeup_time_ms) {
            __ai_mode_check_idle();
        }""")


def pcm_source(source):
    # Work on a copy so an SDK revision mismatch never leaves a half-applied patch.
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / INPUT
        target.parent.mkdir(parents=True)
        target.write_bytes(source)
        subprocess.run(["git", "apply", "--whitespace=error",
                        Path(__file__).resolve().with_name("s3_pcm.patch")], cwd=folder, check=True)
        patched = target.read_bytes()
        if patched == source:
            raise ValueError("PCM input patch was skipped")
        return patched


def tcp_config(text):
    # 16 MSS, about 720 ms at 32 kB/s. lwIP allocates payloads on demand.
    if not {"CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP=y", "CONFIG_LWIP_TCP_MSS=1440"} <= set(text.splitlines()):
        raise ValueError("Unexpected ESP32-S3 memory or TCP profile")
    for name in ("CONFIG_LWIP_TCP_SND_BUF_DEFAULT", "CONFIG_TCP_SND_BUF_DEFAULT"):
        text = replace_once(text, f"{name}=5760\n", f"{name}=23040\n")
    return text


@contextmanager
def pcm_profile(checkout):
    root = Path(checkout)
    app = root / APP / "app_default.config"
    if "CONFIG_BOARD_CHOICE_BREAD_COMPACT_WIFI=y" not in app.read_text().splitlines():
        raise ValueError("Select ESP32S3_BREAD_COMPACT_WIFI.config first")
    ai = root / "src/components/ai"
    recorder = ai / "ai_audio/src/ai_audio_input.c"
    edited = {root / INPUT: pcm_source((root / INPUT).read_bytes())}
    for mode in MODES:
        path = ai / f"ai_mode/src/ai_mode_{mode}.c"
        edited[path] = mode_source(path.read_text()).encode()
    call = "        __audio_slice_check_and_send(&more_data);"
    edited[recorder] = replace_once(recorder.read_text(), call, call + """
        if (!more_data) {
            tal_system_sleep(10);
        }""").encode()
    original = {p: p.read_bytes() for p in edited}
    try:
        for path, data in edited.items():
            path.write_bytes(data)
        yield
    finally:
        for path, data in original.items():
            path.write_bytes(data)


@contextmanager
def chat_build(checkout):
    """Apply the TCP setting before the clean IDF build, not to an existing binary."""
    root = Path(checkout)
    # build_setup.py uses the base defaults for TuyaOpen, then build_example.py
    # selects UART for IDF. Both compilation stages must see the same limits.
    sdk = root / "platform/ESP32/tuya_open_sdk"
    original = {sdk / name: (sdk / name).read_bytes() for name in ("sdkconfig_esp32s3", "sdkconfig_esp32s3_uart")}
    with pcm_profile(root):
        try:
            for path, data in original.items():
                path.write_text(tcp_config(data.decode()))
            yield
        finally:
            for path, data in original.items():
                path.write_bytes(data)


def add_chat_headers(checkout, staging):
    """Ship the SDK and board headers in compiler order. Exclude the demo application."""
    checkout = Path(checkout).resolve()
    build = checkout / APP / ".build"
    config = (build / "include/tuya_kconfig.h").read_text().splitlines()
    if ("#define BOARD_CHOICE_BREAD_COMPACT_WIFI 1" not in config or
            "#define ENABLE_COMP_AI_AUDIO_CODEC_PCM 1" not in config or
            "#define ENABLE_COMP_AI_AUDIO_CODEC_OPUS 1" in config):
        raise ValueError("Expected the ESP32-S3 breadboard PCM SDK")
    idf = Path(checkout) / "platform/ESP32/tuya_open_sdk/build/config/sdkconfig.h"
    if "#define CONFIG_LWIP_TCP_SND_BUF_DEFAULT 23040" not in idf.read_text().splitlines():
        raise ValueError("IDF did not apply the PCM send buffer")
    commands = json.loads((build / "compile_commands.json").read_text())
    args = shlex.split(commands[0]["command"])
    headers = Path(staging) / "includes/include_tuya_open.txt"
    includes = []
    for arg in args:
        if not arg.startswith("-I"):
            continue
        path = Path(arg[2:]).resolve()
        if not path.is_relative_to(checkout):
            continue
        relative = path.relative_to(checkout)
        if relative.parts and relative.parts[0] in ("boards", "src", "tuyaopen-core"):
            includes.append(relative.as_posix())
    if not any(item.startswith("src/components/ai/") for item in includes):
        raise ValueError("Missing S3 AI headers")
    includes.extend(headers.read_text().splitlines())
    headers.write_text("\n".join(dict.fromkeys(includes)) + "\n")


def isolate_board(checkout, output):
    """Only the Bread Compact variant links the fixed-pin hardware driver."""
    cache = Path(checkout) / "platform/ESP32/tuya_open_sdk/build/CMakeCache.txt"
    ar, = [line.split("=", 1)[1] for line in cache.read_text().splitlines()
           if line.startswith("CMAKE_AR:FILEPATH=")]
    libs = Path(output).resolve() / "libs"
    sdk = libs / "libtuyaopen.a"
    member = "esp32s3_bread_compact_wifi.c.o"
    if subprocess.check_output([ar, "t", sdk], text=True).splitlines().count(member) != 1:
        raise ValueError(f"Expected a single {member} in {sdk}")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([ar, "x", sdk, member], cwd=tmp, check=True)
        subprocess.run([ar, "rcs", libs / "libtuya_bread_compact.a", member], cwd=tmp, check=True)
        subprocess.run([ar, "d", sdk, member], check=True)

    # Keep the actual SDK features, but expose the selected board identity
    # when these headers are included by an Arduino sketch.
    header = Path(output) / "platform/ESP32/tuya_open_sdk/tuyaos_adapter/include/tuya_kconfig.h"
    text = header.read_text()
    for key, value, fallback in (
        ("PLATFORM_BOARD", '"ESP32S3_BREAD_COMPACT_WIFI"', '#define PLATFORM_BOARD "ESP32-S3"'),
        ("BOARD_CHOICE", '"ESP32S3_BREAD_COMPACT_WIFI"', '#define BOARD_CHOICE "ESP32-S3"'),
        ("BOARD_CHOICE_BREAD_COMPACT_WIFI", "1",
         "#define BOARD_CHOICE_ESP32_S3 1\n#define UART_NUM0_TX_PIN 43\n#define UART_NUM0_RX_PIN 44"),
    ):
        original = f"#define {key} {value}"
        text = replace_once(text, original, f"#if defined(ARDUINO_ESP32S3_BREAD_COMPACT_WIFI)\n"
                                           f"{original}\n#else\n{fallback}\n#endif")
    header.write_text(text)
