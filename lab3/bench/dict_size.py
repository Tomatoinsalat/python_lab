import csv
import os
import subprocess
import sys
import time

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)

from bench.data_gen import generate

VERSIONS = [
    ("v1-dict", "versions/v1_dict/main.py"),
    ("v2-class", "versions/v2_class/main.py"),
]
STATION_COUNTS = [10, 50, 100, 200, 411]
ROWS = 1_000_000
DATA_DIR = os.path.join(LAB3_ROOT, "data")
RESULTS_CSV = os.path.join(LAB3_ROOT, "bench", "results", "dict_size.csv")
RUNNER = os.path.join(LAB3_ROOT, "bench", "runner.py")


def main() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(RESULTS_CSV), exist_ok=True)

    env = {**os.environ, "PYTHONPATH": LAB3_ROOT}

    with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "version",
                "stations",
                "rows",
                "run",
                "wall_s",
                "cpu_user_s",
                "cpu_sys_s",
                "peak_rss_bytes",
            ]
        )

        for stations in STATION_COUNTS:
            data_path = os.path.join(DATA_DIR, f"dict_{stations}.txt")
            if not os.path.exists(data_path):
                print(f"Generating {data_path} ...", flush=True)
                generate(ROWS, stations, out_path=data_path)

            for version_name, version_script in VERSIONS:
                script = os.path.join(LAB3_ROOT, version_script)

                subprocess.run(
                    [sys.executable, RUNNER, script, data_path],
                    capture_output=True,
                    text=True,
                    timeout=600,
                    env=env,
                )

                for run in range(1, 6):
                    start = time.perf_counter()
                    r = subprocess.run(
                        [sys.executable, RUNNER, script, data_path],
                        capture_output=True,
                        text=True,
                        timeout=600,
                        env=env,
                    )
                    wall = time.perf_counter() - start
                    parts = r.stderr.strip().split()
                    writer.writerow(
                        [
                            version_name,
                            stations,
                            ROWS,
                            run,
                            f"{wall:.6f}",
                            parts[0],
                            parts[1],
                            parts[2],
                        ]
                    )
                    f.flush()
                    print(
                        f"{version_name} stations={stations} run={run}: wall={wall:.3f}s",
                        flush=True,
                    )

    print(f"\nResults -> {RESULTS_CSV}")


if __name__ == "__main__":
    main()
