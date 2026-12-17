import csv
import os
import subprocess
import sys
import time

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)


VERSIONS = [
    ("v1-dict", "versions/v1_dict/main.py"),
    ("v2-class", "versions/v2_class/main.py"),
    ("v3-slots", "versions/v3_slots/main.py"),
    ("v4-chunks", "versions/v4_chunks/main.py"),
]


FILES = [
    ("m1m", 1_000_000, 411),
    ("m10m", 10_000_000, 411),
    ("m100m", 100_000_000, 411),
]


RUNS = {
    "m1m": 5,
    "m10m": 5,
    "m100m": 3,
}

RESULTS_CSV = os.path.join(LAB3_ROOT, "bench", "results", "bench.csv")
DATA_DIR = os.path.join(LAB3_ROOT, "data")
RUNNER = os.path.join(LAB3_ROOT, "bench", "runner.py")


def ensure_data_files() -> None:
    from bench.data_gen import generate

    os.makedirs(DATA_DIR, exist_ok=True)
    for name, rows, stations in FILES:
        path = os.path.join(DATA_DIR, f"{name}.txt")
        if not os.path.exists(path):
            print(f"Generating {path} ...", file=sys.stderr)
            generate(rows, stations, out_path=path)


def run_once(version_name: str, version_script: str, data_path: str):
    script = os.path.join(LAB3_ROOT, version_script)
    env = {**os.environ, "PYTHONPATH": LAB3_ROOT}

    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, RUNNER, script, data_path],
        capture_output=True,
        text=True,
        timeout=600,
        env=env,
    )
    wall_s = time.perf_counter() - start

    if result.returncode != 0:
        print(f"  ERROR: {version_name} exit code {result.returncode}", file=sys.stderr)
        if result.stderr.strip():
            print(f"  stderr: {result.stderr.strip()[:500]}", file=sys.stderr)
        return None

    try:
        parts = result.stderr.strip().split()
        cpu_user_s = float(parts[0])
        cpu_sys_s = float(parts[1])
        peak_rss_bytes = int(parts[2])
    except (ValueError, IndexError):
        print(
            f"  ERROR: could not parse runner output: {result.stderr!r}",
            file=sys.stderr,
        )
        return None

    return wall_s, cpu_user_s, cpu_sys_s, peak_rss_bytes


def main() -> None:
    os.makedirs(os.path.dirname(RESULTS_CSV), exist_ok=True)
    ensure_data_files()

    write_header = not os.path.exists(RESULTS_CSV)

    with open(RESULTS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(
                [
                    "version",
                    "file",
                    "rows",
                    "stations",
                    "run",
                    "wall_s",
                    "cpu_user_s",
                    "cpu_sys_s",
                    "peak_rss_bytes",
                ]
            )

        for version_name, version_script in VERSIONS:
            for file_name, rows, stations in FILES:
                data_path = os.path.join(DATA_DIR, f"{file_name}.txt")
                n_runs = RUNS[file_name]

                print(f"Warmup: {version_name} on {file_name} ...", file=sys.stderr)
                run_once(version_name, version_script, data_path)

                for run in range(1, n_runs + 1):
                    print(
                        f"  {version_name} {file_name} run {run}/{n_runs} ...",
                        file=sys.stderr,
                    )
                    metrics = run_once(version_name, version_script, data_path)
                    if metrics is None:
                        continue
                    wall_s, cpu_user_s, cpu_sys_s, peak_rss_bytes = metrics
                    writer.writerow(
                        [
                            version_name,
                            file_name,
                            rows,
                            stations,
                            run,
                            f"{wall_s:.6f}",
                            f"{cpu_user_s:.6f}",
                            f"{cpu_sys_s:.6f}",
                            peak_rss_bytes,
                        ]
                    )
                    f.flush()

    print(f"\nResults written to {RESULTS_CSV}", file=sys.stderr)


if __name__ == "__main__":
    main()
