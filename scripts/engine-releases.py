#!/usr/bin/env python3
"""Resolve, apply, and verify upstream releases for wasm.fyi adapters."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

import engine_releases


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_bytes())


def write_report(report, path=None):
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


def revision(source):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()


def inventory(source):
    for manifest in sorted((source / "engines").glob("*/manifest.json")):
        engine = read(manifest)
        if not engine.get("enabled", True):
            continue
        for path in engine["backends"]:
            backend = read(manifest.parent / path)
            yield engine["id"], f"{engine['id']}-{backend['id']}", backend.get("platforms", engine.get("platforms", []))


def resolve_lock(args):
    targets = {
        (engine, host)
        for engine, _, hosts in inventory(args.source)
        for host in hosts
        if (not args.engine or engine == args.engine) and (not args.platform or host == args.platform)
    }
    if args.target:
        requested = {tuple(target.split(":", 1)) for target in args.target}
        if not requested <= targets:
            raise ValueError(f"Unknown or disabled engine/platform selection: {sorted(requested - targets)}")
        targets = requested
    if not targets:
        raise ValueError("No enabled targets match the selection")
    write_report({
        "schema": 1,
        "source_revision": revision(args.source),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "releases": engine_releases.resolve_many(targets, args.source.resolve()),
    }, args.output)


def planned_target(plan, key):
    target = next((target for target in plan["targets"] if target["key"] == key), None)
    if target is None or "release" not in target:
        raise ValueError("Target has no release policy in the plan")
    return target


def apply_planned_release(args):
    plan = read(args.plan)
    if revision(args.source) != plan["source_revision"]:
        raise ValueError("Registry revision does not match the release plan")
    target = planned_target(plan, args.key)
    env = engine_releases.apply(target["runtime"], target["release"], args.source)
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as output:
        for name, value in env.items():
            if "\n" in value or "\r" in value:
                raise ValueError(f"Invalid environment value for {name}")
            print(f"{name}={value}", file=output)


def check_planned_report(args):
    plan = read(args.plan)
    target = planned_target(plan, args.key)
    report, counts = engine_releases.check_report(
        read(args.report), target["target"], target["key"], plan["cases"], target["release"],
        os.getenv("WASMFYI_TRACKER_RUNTIME_VERSION"),
    )
    write_report({"report": report, "counts": counts})



def host_platform():
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine(), platform.machine())
    return f"{platform.system().lower()}/{arch}"


def run_bounded(command, env, timeout, *, capture=False):
    stdout = subprocess.PIPE if capture else sys.stderr
    with subprocess.Popen(command, env=env, stdout=stdout, start_new_session=True) as child:
        try:
            output, _ = child.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.communicate()
            raise
        if child.returncode:
            raise subprocess.CalledProcessError(child.returncode, command)
        return output


def prepare_environment(root, env, source, backend, platform_id):
    sdk = root / "sdk"
    sdk.mkdir()
    output_env = root / "environment"
    output_path = root / "path"
    output_env.touch()
    output_path.touch()
    env.update(RUNNER_TEMP=str(sdk), GITHUB_ENV=str(output_env), GITHUB_PATH=str(output_path))
    run_bounded(["bash", str(source / "scripts/prepare-engine.sh"), backend, platform_id], env, 500)
    for line in output_env.read_text(encoding="utf-8").splitlines():
        key, value = line.split("=", 1)
        env[key] = value
    additions = output_path.read_text(encoding="utf-8").splitlines()
    if additions:
        env["PATH"] = os.pathsep.join([*reversed(additions), env.get("PATH", "")])


def verify_release(args):
    source = args.source.resolve()
    platform_id = host_platform()
    engine = next((engine for engine, backend, hosts in inventory(source)
                   if backend == args.backend and platform_id in hosts), None)
    if engine is None:
        raise ValueError(f"{args.backend!r} is not enabled on {platform_id}")
    source_revision = revision(source)
    if args.lock:
        lock = read(args.lock)
        if lock["schema"] != 1 or lock["source_revision"] != source_revision:
            raise ValueError("Registry revision does not match the release lock")
        release = lock["releases"][f"{engine}:{platform_id}"]
    else:
        release = engine_releases.resolve(engine, platform_id, source)

    corpora = source / "corpora"
    cases = [case["id"] for case in read(corpora / "features/manifest.json")["tests"]]
    cli = args.wasmfyi.resolve()
    machine = f"release-{platform_id.replace('/', '-')}"
    with TemporaryDirectory(prefix="wasmfyi-adapter-") as temp:
        root = Path(temp)
        adapters = root / "engines"
        shutil.copytree(source / "engines" / engine, adapters / engine,
                        ignore=shutil.ignore_patterns("bin", "target", ".src", ".d8", ".build", "lib"))
        catalog = source / "engines/features-catalog.json"
        shutil.copy2(catalog, adapters / catalog.name)
        env = {**os.environ, **engine_releases.apply(engine, release, root)}
        prepare_environment(root, env, source, args.backend, platform_id)
        run_bounded([str(cli), "adapters", "--adapters", str(adapters), "build", args.backend], env, 690)
        output = run_bounded(
            [str(cli), "features", "run", "-e", args.backend, "--adapters", str(adapters),
             "--corpora-dir", str(corpora), "--machine-id", machine, "--no-save", "--json"],
            env, 180, capture=True,
        )
        actual = env.get("WASMFYI_TRACKER_RUNTIME_VERSION")
        report, counts = engine_releases.check_report(json.loads(output), args.backend, machine, cases, release, actual)
    write_report({
        "schema": 1, "source_revision": source_revision, "platform": platform_id,
        "release": release, "runtime_version": actual or report["version"], "counts": counts, "report": report,
    }, args.output)
    return 1 if counts.get("fail") or counts.get("error") else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    planning = commands.add_parser("plan", help="Resolve releases for enabled engines")
    planning.add_argument("--engine")
    planning.add_argument("--platform")
    planning.add_argument("--target", action="append", help="An exact engine:os/arch selection")
    planning.add_argument("--output", type=Path)
    planning.set_defaults(func=resolve_lock)
    applying = commands.add_parser("apply", help="Apply one Tracker target to a disposable checkout")
    applying.add_argument("--plan", type=Path, required=True)
    applying.add_argument("--key", required=True)
    applying.set_defaults(func=apply_planned_release)
    verifying = commands.add_parser("verify", help="Build and probe one native backend from its selected release")
    verifying.add_argument("backend")
    verifying.add_argument("--lock", type=Path)
    verifying.add_argument("--output", type=Path)
    verifying.add_argument("--wasmfyi", type=Path, default=ROOT / "bin/wasmfyi")
    verifying.set_defaults(func=verify_release)
    checking = commands.add_parser("check-report", help="Check a report against the selected Tracker release")
    checking.add_argument("--plan", type=Path, required=True)
    checking.add_argument("--key", required=True)
    checking.add_argument("--report", type=Path, required=True)
    checking.set_defaults(func=check_planned_report)
    for command in (planning, applying, verifying):
        command.add_argument("--source", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        return args.func(args) or 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f"engine-releases: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
