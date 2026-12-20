from __future__ import annotations

import csv
import random
import subprocess
import sys
import time
from pathlib import Path

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import (
    DATA_DIR,
    LAB2_DATA_DIR,
    RESULTS_DIR,
    RUNNER_PATH,
    VERSION_BY_NAME,
    ensure_versions,
    make_utf8_env,
    version_exec_spec,
)

if str(LAB2_DATA_DIR) not in sys.path:
    sys.path.insert(0, str(LAB2_DATA_DIR))
from generate_measurements import STATIONS_FILE, load_stations  # noqa: E402

TARGET_VERSIONS = ["v1-dict", "v5-chunks"]
STATION_COUNTS = [10, 50, 100, 200, 411]
ROWS = 10_000_000
RUNS = 5
BATCH = 100_000
RESULTS_CSV = RESULTS_DIR / "dict_size.csv"


def generate_subset_file(n_rows: int, stations: list[tuple[str, float]], out_path: Path, seed: int = 42) -> None:
    rng = random.Random(seed)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        written = 0
        while written < n_rows:
            size = min(BATCH, n_rows - written)
            lines = []
            for name, mean in rng.choices(stations, k=size):
                tenths = round(rng.gauss(mean, 10.0) * 10)
                tenths = max(-999, min(999, tenths))
                lines.append(f"{name};{tenths / 10:.1f}\n")
            f.write("".join(lines))
            written += size


def run_once(version_name: str, data_path: Path) -> tuple[float, float, float, int]:
    spec = VERSION_BY_NAME[version_name]
    mode, target, pypath = version_exec_spec(spec)
    env = make_utf8_env(pypath)
    flag = "--script" if mode == "script" else "--module"
    cmd = [sys.executable, str(RUNNER_PATH), flag, target, str(data_path)]

    t0 = time.perf_counter()
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env, timeout=600)
    wall_s = time.perf_counter() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"{version_name} k={data_path.name} failed ({proc.returncode}): {proc.stderr.strip()[:400]}")
    parts = proc.stderr.strip().split()
    return wall_s, float(parts[-3]), float(parts[-2]), int(parts[-1])


def main() -> None:
    ensure_versions()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Shuffle deterministically to eliminate alphabetical prefix bias in name lengths
    all_stations = load_stations(STATIONS_FILE)
    shuffled = list(all_stations)
    random.Random(42).shuffle(shuffled)

    print(f"=== Dictionary size experiment: {ROWS:,} rows × {STATION_COUNTS} stations (shuffled) ===", flush=True)
    with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["version", "stations", "rows", "file_bytes", "run", "wall_s", "cpu_user_s", "cpu_sys_s", "peak_rss_bytes"])

        for k in STATION_COUNTS:
            if k == len(all_stations) and (DATA_DIR / "m10m.txt").exists():
                data_path = DATA_DIR / "m10m.txt"
            else:
                data_path = DATA_DIR / f"dict10m_{k}.txt"
                if not data_path.exists() or data_path.stat().st_size == 0:
                    print(f"Generating {data_path.name} ({ROWS:,} rows, {k} shuffled stations) ...", flush=True)
                    generate_subset_file(ROWS, shuffled[:k], data_path, seed=42)

            file_bytes = data_path.stat().st_size
            avg_len = file_bytes / ROWS
            print(f"  [{data_path.name}] size={file_bytes / 1024**2:.1f} MB, avg_line={avg_len:.2f} B", flush=True)

            for vname in TARGET_VERSIONS:
                print(f"Warmup {vname} stations={k} ...", flush=True)
                run_once(vname, data_path)
                for run in range(1, RUNS + 1):
                    wall_s, cpu_user, cpu_sys, peak_rss = run_once(vname, data_path)
                    writer.writerow([vname, k, ROWS, file_bytes, run, f"{wall_s:.6f}", f"{cpu_user:.6f}", f"{cpu_sys:.6f}", peak_rss])
                    f.flush()
                    print(
                        f"  {vname:10s} stations={k:3d} run {run}/{RUNS}: "
                        f"wall={wall_s:.3f}s rss={peak_rss / 1024**2:.1f}MB",
                        flush=True,
                    )

    print(f"\nSaved {RESULTS_CSV}", flush=True)


if __name__ == "__main__":
    main()
