import csv
import os
import subprocess
import sys

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)

CHUNK_SIZES = [
    (1 << 20, "1MB"),
    (4 << 20, "4MB"),
    (8 << 20, "8MB"),
    (16 << 20, "16MB"),
    (32 << 20, "32MB"),
]
DATA_PATH = os.path.join(LAB3_ROOT, "data", "m10m.txt")
SCRIPT = os.path.join(LAB3_ROOT, "versions", "v4_chunks", "main.py")
RESULTS_CSV = os.path.join(LAB3_ROOT, "bench", "results", "optimize.csv")
RUNS = 5


def main() -> None:
    os.makedirs(os.path.dirname(RESULTS_CSV), exist_ok=True)

    env = {**os.environ, "PYTHONPATH": LAB3_ROOT, "PHASE_TIMING": "1"}

    with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "chunk_size_mb",
                "chunk_size_bytes",
                "run",
                "phase_read_s",
                "phase_parse_s",
                "phase_agg_s",
                "phase_out_s",
                "wall_s",
            ]
        )

        for chunk_bytes, chunk_label in CHUNK_SIZES:
            env["CHUNK_SIZE"] = str(chunk_bytes)

            subprocess.run(
                [sys.executable, SCRIPT, DATA_PATH],
                capture_output=True,
                text=True,
                timeout=600,
                env=env,
            )

            for run in range(1, RUNS + 1):
                r = subprocess.run(
                    [sys.executable, SCRIPT, DATA_PATH],
                    capture_output=True,
                    text=True,
                    timeout=600,
                    env=env,
                )
                if r.returncode != 0:
                    print(
                        f"ERROR chunk={chunk_label} run {run}: exit {r.returncode}",
                        flush=True,
                    )
                    continue

                phases = {}
                for token in r.stderr.strip().split():
                    if "=" in token:
                        k, v = token.split("=", 1)
                        try:
                            phases[k] = float(v)
                        except ValueError:
                            pass

                writer.writerow(
                    [
                        chunk_label,
                        chunk_bytes,
                        run,
                        phases.get("phase_read", ""),
                        phases.get("phase_parse", ""),
                        phases.get("phase_agg", ""),
                        phases.get("phase_out", ""),
                        phases.get("wall", ""),
                    ]
                )
                f.flush()
                print(
                    f"chunk={chunk_label} run={run}: "
                    f"wall={phases.get('wall', 0.0):.3f}s "
                    f"read={phases.get('phase_read', 0.0):.3f}s "
                    f"parse={phases.get('phase_parse', 0.0):.3f}s "
                    f"agg={phases.get('phase_agg', 0.0):.3f}s",
                    flush=True,
                )

    print(f"\nOptimization results -> {RESULTS_CSV}")


if __name__ == "__main__":
    main()
