import csv
import os
import subprocess
import sys
import time

import psutil

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)

POLL_INTERVAL = 0.05


def main() -> None:
    if len(sys.argv) < 3:
        print(
            "Usage: python resources.py <version_main.py> <input_file.txt> [output_csv]",
            file=sys.stderr,
        )
        sys.exit(1)

    script = (
        os.path.join(LAB3_ROOT, sys.argv[1])
        if not os.path.isabs(sys.argv[1])
        else sys.argv[1]
    )
    input_file = sys.argv[2]
    output_csv = sys.argv[3] if len(sys.argv) > 3 else None

    if output_csv is None:
        vname = os.path.basename(os.path.dirname(script))
        fname = os.path.splitext(os.path.basename(input_file))[0]
        results_dir = os.path.join(LAB3_ROOT, "bench", "results")
        os.makedirs(results_dir, exist_ok=True)
        output_csv = os.path.join(results_dir, f"resources_{vname}_{fname}.csv")

    proc = psutil.Popen(
        [sys.executable, script, input_file],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "PYTHONPATH": LAB3_ROOT},
    )

    trace_rows = []
    t0 = time.perf_counter()

    try:
        proc.cpu_percent(interval=None)
    except psutil.NoSuchProcess:
        pass

    while proc.poll() is None:
        try:
            cpu_percent = proc.cpu_percent(interval=None)
            mem_info = proc.memory_info()
            trace_rows.append(
                {
                    "t_s": time.perf_counter() - t0,
                    "cpu_percent": cpu_percent,
                    "rss_bytes": mem_info.rss,
                }
            )
        except psutil.NoSuchProcess:
            break
        time.sleep(POLL_INTERVAL)

    try:
        cpu_percent = proc.cpu_percent(interval=None)
        mem_info = proc.memory_info()
        trace_rows.append(
            {
                "t_s": time.perf_counter() - t0,
                "cpu_percent": cpu_percent,
                "rss_bytes": mem_info.rss,
            }
        )
    except psutil.NoSuchProcess:
        pass

    proc.wait()

    os.makedirs(os.path.dirname(output_csv), exist_ok=True)
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["t_s", "cpu_percent", "rss_bytes"])
        writer.writeheader()
        writer.writerows(trace_rows)

    total_t = trace_rows[-1]["t_s"] if trace_rows else 0.0
    print(
        f"Resources trace -> {output_csv} "
        f"({len(trace_rows)} samples, {total_t:.3f}s total)",
        flush=True,
    )


if __name__ == "__main__":
    main()
