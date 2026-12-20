from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import time
from pathlib import Path

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import (
    CHECK_SCRIPT,
    DATA_DIR,
    GENERATOR_SCRIPT,
    RESULTS_DIR,
    RUNNER_PATH,
    VERSIONS,
    VersionSpec,
    ensure_versions,
    make_utf8_env,
    version_exec_spec,
)

FILES: list[tuple[str, int, int]] = [
    ("m1m", 1_000_000, 411),
    ("m10m", 10_000_000, 411),
    ("m100m", 100_000_000, 411),
]

RUNS: dict[str, int] = {
    "m1m": 5,
    "m10m": 5,
    "m100m": 3,
}

RESULTS_CSV = RESULTS_DIR / "bench.csv"


def ensure_data_files(only: list[str] | None = None) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    env = make_utf8_env()
    for name, rows, _stations in FILES:
        if only is not None and name not in only:
            continue
        path = DATA_DIR / f"{name}.txt"
        if path.exists() and path.stat().st_size > 0:
            continue
        print(f"Generating {path} ({rows:,} rows) via {GENERATOR_SCRIPT} ...", file=sys.stderr, flush=True)
        subprocess.run(
            [sys.executable, str(GENERATOR_SCRIPT), str(rows), "-o", str(path), "--seed", "42"],
            check=True,
            env=env,
        )


def run_version_capture(spec: VersionSpec, data_path: Path) -> str:
    mode, target, pypath = version_exec_spec(spec)
    env = make_utf8_env(pypath)
    cmd = [sys.executable, target, str(data_path)] if mode == "script" else [sys.executable, "-m", target, str(data_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"{spec.name} failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout


def verify_all_versions(data_file: str = "m1m") -> None:
    ensure_versions()
    ensure_data_files(only=[data_file])
    data_path = DATA_DIR / f"{data_file}.txt"
    expected_path = DATA_DIR / f"{data_file}.out"

    print(f"Verifying all {len(VERSIONS)} versions on {data_path.name} using {CHECK_SCRIPT.name} ...", flush=True)
    v1_spec = VERSIONS[0]
    ref_out = run_version_capture(v1_spec, data_path)
    # Sanity check reference output format using check.py self-consistency + line count
    expected_path.write_text(ref_out, encoding="utf-8", newline="\n")
    non_empty_lines = [line for line in ref_out.splitlines() if line]
    if len(non_empty_lines) != 411:
        raise RuntimeError(f"Expected 411 stations in reference output, got {len(non_empty_lines)}")

    env = make_utf8_env()
    for spec in VERSIONS:
        actual_out = ref_out if spec.name == v1_spec.name else run_version_capture(spec, data_path)
        chk = subprocess.run(
            [sys.executable, str(CHECK_SCRIPT), str(expected_path)],
            input=actual_out,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=60,
        )
        msg = (chk.stdout or chk.stderr).strip()
        if chk.returncode != 0:
            raise RuntimeError(f"FAIL {spec.name} ({spec.commit}): {msg}")
        print(f"  PASS {spec.name:10s} ({spec.commit}): {msg}", flush=True)


def run_once(spec: VersionSpec, data_path: Path) -> tuple[float, float, float, int]:
    mode, target, pypath = version_exec_spec(spec)
    env = make_utf8_env(pypath)
    flag = "--script" if mode == "script" else "--module"
    cmd = [sys.executable, str(RUNNER_PATH), flag, target, str(data_path)]

    start = time.perf_counter()
    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        timeout=600,
        env=env,
    )
    wall_s = time.perf_counter() - start

    if proc.returncode != 0:
        raise RuntimeError(f"{spec.name} ({data_path.name}) exit {proc.returncode}: {proc.stderr.strip()[:500]}")

    parts = proc.stderr.strip().split()
    if len(parts) < 3:
        raise RuntimeError(f"Unexpected runner stderr for {spec.name}: {proc.stderr!r}")

    cpu_user_s = float(parts[-3])
    cpu_sys_s = float(parts[-2])
    peak_rss_bytes = int(parts[-1])
    return wall_s, cpu_user_s, cpu_sys_s, peak_rss_bytes


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark git-archived 1BRC versions")
    parser.add_argument("--verify", action="store_true", help="Only verify all versions via lab2/data/check.py")
    parser.add_argument("--skip-verify", action="store_true", help="Skip verification before benchmarking")
    parser.add_argument("--files", nargs="*", choices=[f[0] for f in FILES], default=None, help="Subset of files to run")
    parser.add_argument("--append", action="store_true", help="Append to existing bench.csv instead of overwriting")
    args = parser.parse_args()

    if args.verify:
        verify_all_versions()
        return

    ensure_versions()
    ensure_data_files(only=args.files)
    if not args.skip_verify:
        verify_all_versions()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    mode = "a" if args.append and RESULTS_CSV.exists() else "w"
    write_header = mode == "w"

    selected_files = [f for f in FILES if args.files is None or f[0] in args.files]

    with open(RESULTS_CSV, mode, newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(
                [
                    "version",
                    "commit",
                    "file",
                    "rows",
                    "file_bytes",
                    "stations",
                    "run",
                    "wall_s",
                    "cpu_user_s",
                    "cpu_sys_s",
                    "peak_rss_bytes",
                ]
            )

        for file_name, rows, stations in selected_files:
            data_path = DATA_DIR / f"{file_name}.txt"
            file_bytes = data_path.stat().st_size
            n_runs = RUNS[file_name]
            for spec in VERSIONS:
                print(f"Warmup: {spec.name} ({spec.commit}) on {file_name} ...", flush=True)
                run_once(spec, data_path)

                for run in range(1, n_runs + 1):
                    wall_s, cpu_user_s, cpu_sys_s, peak_rss_bytes = run_once(spec, data_path)
                    writer.writerow(
                        [
                            spec.name,
                            spec.commit,
                            file_name,
                            rows,
                            file_bytes,
                            stations,
                            run,
                            f"{wall_s:.6f}",
                            f"{cpu_user_s:.6f}",
                            f"{cpu_sys_s:.6f}",
                            peak_rss_bytes,
                        ]
                    )
                    f.flush()
                    print(
                        f"  {spec.name:10s} {file_name:5s} run {run}/{n_runs}: "
                        f"wall={wall_s:.3f}s user={cpu_user_s:.3f}s sys={cpu_sys_s:.3f}s "
                        f"rss={peak_rss_bytes / 1024**2:.1f}MB",
                        flush=True,
                    )

    print(f"\nResults written to {RESULTS_CSV}", flush=True)


if __name__ == "__main__":
    main()
