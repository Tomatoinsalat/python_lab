from __future__ import annotations

import csv
import subprocess
import sys
import time
from pathlib import Path

import psutil

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import (
    DATA_DIR,
    RESULTS_DIR,
    VERSION_BY_NAME,
    ensure_versions,
    make_utf8_env,
    version_exec_spec,
)

POLL_INTERVAL = 0.025
TARGET_VERSIONS = ["v1-dict", "v5-chunks"]
DATA_PATH = DATA_DIR / "m10m.txt"


def trace_version(version_name: str, data_path: Path) -> None:
    spec = VERSION_BY_NAME[version_name]
    mode, target, pypath = version_exec_spec(spec)
    env = make_utf8_env(pypath)
    cmd = [sys.executable, target, str(data_path)] if mode == "script" else [sys.executable, "-m", target, str(data_path)]

    # Warmup run so OS page cache is hot
    print(f"Warmup {version_name} on {data_path.name} ...", flush=True)
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, check=True, timeout=600)

    out_csv = RESULTS_DIR / f"resources_{version_name}_m10m.csv"
    rows: list[dict[str, float | int]] = []
    t0 = time.perf_counter()
    proc = psutil.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)

    while proc.poll() is None:
        try:
            try:
                children = proc.children(recursive=True)
            except psutil.Error:
                children = []
            # Exclude Windows uv/venv launcher stub when real Python runs as a child process
            targets = children if children else [proc]
            cpu_user = 0.0
            cpu_sys = 0.0
            rss = 0
            for p in targets:
                try:
                    c = p.cpu_times()
                    cpu_user += c.user
                    cpu_sys += c.system
                    rss += p.memory_info().rss
                except psutil.Error:
                    continue
            if rss == 0:
                time.sleep(POLL_INTERVAL)
                continue
            rows.append(
                {
                    "t_s": time.perf_counter() - t0,
                    "cpu_user_s": cpu_user,
                    "cpu_sys_s": cpu_sys,
                    "cpu_s": cpu_user + cpu_sys,
                    "rss_bytes": rss,
                }
            )
        except psutil.Error:
            break
        time.sleep(POLL_INTERVAL)

    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"{version_name} exited with code {rc}")

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["t_s", "cpu_user_s", "cpu_sys_s", "cpu_s", "rss_bytes"])
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "t_s": f"{r['t_s']:.6f}",
                    "cpu_user_s": f"{r['cpu_user_s']:.6f}",
                    "cpu_sys_s": f"{r['cpu_sys_s']:.6f}",
                    "cpu_s": f"{r['cpu_s']:.6f}",
                    "rss_bytes": int(r["rss_bytes"]),
                }
            )

    total_t = rows[-1]["t_s"] if rows else 0.0
    max_rss_mb = max((r["rss_bytes"] for r in rows), default=0) / (1024 * 1024)
    print(f"  {out_csv.name}: {len(rows)} samples, {total_t:.3f}s, peak_rss={max_rss_mb:.1f} MB", flush=True)


def main() -> None:
    ensure_versions()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Missing {DATA_PATH}. Run bench/bench.py first.")

    for vname in TARGET_VERSIONS:
        trace_version(vname, DATA_PATH)


if __name__ == "__main__":
    main()
