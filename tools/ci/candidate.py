"""Stage an unpublished Boards Manager candidate and test it on clean workers."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from compile_matrix import BASE, ROOT, compile_matrix
from generate_index_json import generate_index
from stage_release import stage_release
from validate_index import validate_index_data

CI = Path(__file__).resolve().parent
INDEX = "package_tuya_open_index.json"


def stage(directory, version, *, release=False):
    config = json.loads((CI / "package-config.json").read_text(encoding="utf-8"))
    package = config["package"]
    owner, repo = package["githubOwner"], package["githubRepo"]
    base = json.loads((directory / "base.json").read_text(encoding="utf-8"))
    dest = directory / "candidate"
    stage_release(directory / "artifacts", dest, version, config, candidate=not release, base=base)
    manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    index = generate_index(base, manifest, config, version, owner, repo)
    if not index:
        raise ValueError("Failed to generate candidate index")
    errors, warnings = validate_index_data(index, version, manifest, base, config, owner, repo)
    for warning in warnings:
        print(warning)
    if errors:
        raise ValueError("\n".join(errors))
    (dest / INDEX).write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


def verify_release(directory, version, base_file):
    """Fail closed before the first upload, even if a staged archive was replaced."""
    config = json.loads((CI / "package-config.json").read_text(encoding="utf-8"))
    package = config["package"]
    base = json.loads(base_file.read_text(encoding="utf-8"))
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("compile_only") or manifest["version"] != version:
        raise ValueError("Cannot promote a compile-only or different version")
    index = json.loads((directory / INDEX).read_text(encoding="utf-8"))
    errors, _ = validate_index_data(index, version, manifest, base, config,
                                    package["githubOwner"], package["githubRepo"])
    if errors:
        raise ValueError("\n".join(errors))
    if index != generate_index(base, manifest, config, version, package["githubOwner"], package["githubRepo"]):
        raise ValueError("Index changed after staging")
    for entry in manifest["artifacts"]:
        archive = directory / entry["name"]
        if archive.parent != directory or not archive.is_file() or archive.is_symlink():
            raise ValueError(f"Unexpected archive: {archive}")
        with archive.open("rb") as stream:
            checksum = "SHA-256:" + hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != entry["checksum"] or str(archive.stat().st_size) != entry["size"]:
            raise ValueError(f"Archive changed after staging: {archive}")


def targets(job, installed):
    fqbn = "tuya_open:tuya_open:" + job["board"]
    for sketch in job["sketches"].split(";"):
        yield fqbn, (ROOT if sketch.startswith("tools/ci/") else installed) / sketch
    for options in filter(None, job["extra_options"].split(";")):
        yield fqbn + ":" + options, installed / BASE


def check_s3_link(installed, elf, chat):
    """Check that the installed SDK links board drivers only when requested."""
    config = json.loads((CI / "package-config.json").read_text(encoding="utf-8"))
    tool = next(t for t in config["toolchains"] if t["name"] == "xtensa-esp-elf")
    nm = installed.parents[2] / "tools" / tool["name"] / tool["version"] / "bin/xtensa-esp32s3-elf-nm"
    output = subprocess.check_output([nm, "-g", "--defined-only", elf], text=True)
    symbols = {line.split()[-1] for line in output.splitlines() if line.split()}
    drivers = {"board_register_hardware", "ai_audio_input_init", "tdd_audio_no_codec_register",
               "tdd_disp_esp_ssd1306_register"}
    unexpected = drivers - symbols if chat else drivers & symbols
    if unexpected:
        raise ValueError(f"S3 linkage mismatch in {elf.name}: {sorted(unexpected)}")


def check_variant_link(installed, board, elf):
    """The linker's cross reference table names the defining object first."""
    with elf.with_suffix(".map").open(encoding="utf-8", errors="replace") as link_map:
        owner = next((line.strip() for line in link_map if line.startswith("board_register_hardware ")), "")
    objects = [p.name + ".o" for p in (installed / "variants" / board).iterdir() if p.suffix in (".c", ".cpp")]
    owner = owner.replace("\\", "/")
    if not any(owner.endswith((f"/core/{obj}", f"core.a({obj})")) for obj in objects):
        raise ValueError(f"Expected {board} variant to register hardware, got {owner!r}")


def compile_board(board, installed, logs):
    if not (installed / "boards.txt").is_file() or (installed / "tools/ci").exists():
        raise ValueError(f"Invalid installed Arduino core at {installed}")
    jobs = {job["board"]: job for job in compile_matrix()["include"]}
    logs.mkdir(parents=True, exist_ok=True)
    results = []
    tasks = list(targets(jobs[board], installed))
    for i, (fqbn, source) in enumerate(tasks, 1):
        print(f"[{i}/{len(tasks)}] {fqbn} {source.name}", flush=True)
        with tempfile.TemporaryDirectory(prefix="Tuya Build ") as build:
            log = logs / f"{i:03d}-{source.stem}.log"
            with log.open("wb") as stream:
                proc = subprocess.run(["arduino-cli", "compile", "--clean", "--build-path", build,
                                       "--fqbn", fqbn, str(source)], stdout=stream, stderr=subprocess.STDOUT)
            binary = Path(build) / (source.name + "_QIO.bin")
            size = binary.stat().st_size if binary.is_file() else 0
            passed = proc.returncode == 0 and size > 0
            if passed:
                elf = Path(build) / (source.name + ".elf")
                try:
                    if source.name == "BoardCheck.ino":
                        check_variant_link(installed, board, elf)
                    if (board in ("esp32s3", "ESP32S3_BREAD_COMPACT_WIFI")
                            and source.name in ("00_IoT_SimpleExample.ino", "YourChatBot.ino")):
                        check_s3_link(installed, elf, source.name == "YourChatBot.ino")
                except (OSError, subprocess.CalledProcessError, ValueError) as exc:
                    with log.open("a", encoding="utf-8") as stream:
                        print(exc, file=stream)
                    passed = False
        results.append(dict(fqbn=fqbn, sketch=source.name, passed=passed, bytes=size, log=log.name))
        (logs / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        if not passed:
            print(f"::error::{fqbn} {source.name} failed, see {log.name}")
            print(log.read_text(encoding="utf-8", errors="replace")[-3000:])
    return int(not results or not all(item["passed"] for item in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prepare = sub.add_parser("stage")
    prepare.add_argument("directory", type=Path)
    prepare.add_argument("version")
    prepare.add_argument("--release", action="store_true", help="reject compile-only packages")
    verify = sub.add_parser("verify")
    verify.add_argument("directory", type=Path)
    verify.add_argument("version")
    verify.add_argument("base_file", type=Path)
    check = sub.add_parser("compile")
    check.add_argument("board")
    check.add_argument("installed", type=Path)
    check.add_argument("logs", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.directory, args.version, release=args.release)
    elif args.action == "verify":
        verify_release(args.directory, args.version, args.base_file)
    else:
        raise SystemExit(compile_board(args.board, args.installed, args.logs))
