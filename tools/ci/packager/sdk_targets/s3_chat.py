"""Build-time fixes for the dedicated ESP32-S3 breadboard PCM vendor.

Run only in the private, pinned TuyaOpen checkout. The generic switch_demo
profiles and the released T5 SDK have different audio and memory layouts.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from ..package_platform import PackagePlatform
from ..package_platform_esp32 import verify_vfs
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


def build_chat_vendor(checkout, base, out):
    """Stage a local Arduino overlay. Never write through links to the base vendor."""
    build = checkout / APP / ".build"
    sdk = checkout / "platform/ESP32/tuya_open_sdk"
    config = (build / "include/tuya_kconfig.h").read_text().splitlines()
    if ("#define BOARD_CHOICE_BREAD_COMPACT_WIFI 1" not in config or
            "#define ENABLE_COMP_AI_AUDIO_CODEC_PCM 1" not in config or
            "#define ENABLE_COMP_AI_AUDIO_CODEC_OPUS 1" in config):
        raise ValueError("Expected the ESP32-S3 breadboard PCM SDK")
    idf_config = (sdk / "sdkconfig").read_text()
    if not {'CONFIG_IDF_TARGET="esp32s3"', 'CONFIG_SPIRAM_MODE_OCT=y',
            'CONFIG_ESP_CONSOLE_UART_DEFAULT=y'} <= set(idf_config.splitlines()):
        raise ValueError("Expected ESP32-S3 OPI RAM and UART console")
    idf_libs = sdk / "build/esp-idf"
    verify_vfs(sdk / "build/config/sdkconfig.h", idf_libs / "vfs/libvfs.a")
    profile = Path("opi/uart")
    original = base / profile
    dest = out / "vendor" / profile
    dest.mkdir(parents=True)
    # Reconfigure in isolation. IDF otherwise reuses its cached 4-MSS send buffer.
    (out / "sdkconfig").write_text(tcp_config(idf_config))
    idf = out / "idf"
    python = Path(os.environ["IDF_PYTHON_ENV_PATH"]) / "bin/python"
    env = dict(os.environ, BUILD_PARAM_DIR=str(build / "build"))
    subprocess.run(["cmake", "-G", "Ninja", "-S", sdk, "-B", idf,
                    f"-DSDKCONFIG={out / 'sdkconfig'}", f"-DPYTHON={python}",
                    "-DESP_PLATFORM=1", "-DIDF_TARGET=esp32s3", "-DCCACHE_ENABLE=0"],
                   check=True, env=env)
    if "#define CONFIG_LWIP_TCP_SND_BUF_DEFAULT 23040" not in (idf / "config/sdkconfig.h").read_text().splitlines():
        raise ValueError("IDF did not apply the PCM send buffer")
    subprocess.run(["ninja", "-C", idf, "__idf_lwip"], check=True, env=env)
    libs = dest / "libs"
    libs.mkdir()
    with pcm_profile(checkout):
        subprocess.run(["ninja", "-C", build, "tuyaopen"], check=True, env=env)
        shutil.copy2(build / "lib/libtuyaopen.a", libs)
    shutil.copy2(idf / "esp-idf/lwip/liblwip.a", libs)
    # Use this board's IDF libraries, plus the platform's prebuilt libraries.
    overrides = {p.name: p for p in idf_libs.glob("*/*.a")}
    for path in (original / "libs").iterdir():
        if path.name not in ("libtuyaopen.a", "liblwip.a"):
            (libs / path.name).symlink_to(overrides.get(path.name, path))
    for name in ("platform", "packager-tools", "tools"):
        (dest / name).symlink_to(original / name)
    (out / "vendor/shared").symlink_to(base / "shared")
    headers = out / "include"
    headers.mkdir()
    shutil.copy2(build / "include/tuya_kconfig.h", headers)
    PackagePlatform.strip_app_defines(headers)
    commands = json.loads((build / "compile_commands.json").read_text())
    args = shlex.split(commands[0]["command"])
    roots = tuple(str(checkout / name) + "/" for name in ("boards", "src", "tuyaopen-core"))
    includes = [idf / "config", headers]
    includes.extend(a[2:] for a in args if a.startswith("-I") and a[2:].startswith(roots))
    flags = "-DTUYA_AI_UI=BOT_UI_OLED\n-DTUYA_HAS_CAMERA=0\n-DTUYA_DISPLAY_COUNT=1\n"
    flags += "".join(f'-I"{path}"\n' for path in includes)
    shutil.copytree(original / "flags", dest / "flags")
    for kind in ("c", "cpp"):
        path = dest / "flags" / f"{kind}_flags.txt"
        path.write_text(flags + path.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="private TuyaOpen checkout with your_chat_bot built")
    parser.add_argument("base", type=Path, help="unpacked vendor-esp32s3")
    parser.add_argument("out", type=Path, help="new local staging directory")
    args = parser.parse_args()
    build_chat_vendor(args.checkout.resolve(), args.base.resolve(), args.out.resolve())
