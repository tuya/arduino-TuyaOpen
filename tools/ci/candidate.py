"""Stage an unpublished Boards Manager candidate and test it on clean workers."""
import argparse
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


def stage(directory, version):
    config = json.loads((CI / "package-config.json").read_text(encoding="utf-8"))
    package = config["package"]
    owner, repo = package["githubOwner"], package["githubRepo"]
    base = json.loads((directory / "base.json").read_text(encoding="utf-8"))
    dest = directory / "candidate"
    stage_release(directory / "artifacts", dest, version, config, candidate=True)
    manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    index = generate_index(base, manifest, config, version, owner, repo)
    errors, warnings = validate_index_data(index, version, manifest, base, config, owner, repo)
    for warning in warnings:
        print(warning)
    if errors:
        raise ValueError("\n".join(errors))
    (dest / INDEX).write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


def targets(job, installed):
    fqbn = "tuya_open:tuya_open:" + job["board"]
    for sketch in job["sketches"].split(";"):
        yield fqbn, (ROOT if sketch.startswith("tools/ci/") else installed) / sketch
    for options in filter(None, job["extra_options"].split(";")):
        yield fqbn + ":" + options, installed / BASE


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
    check = sub.add_parser("compile")
    check.add_argument("board")
    check.add_argument("installed", type=Path)
    check.add_argument("logs", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.directory, args.version)
    else:
        raise SystemExit(compile_board(args.board, args.installed, args.logs))
