from __future__ import annotations

import csv
import mmap
import sys
import time
import subprocess
from collections.abc import Callable
from pathlib import Path

LAB3_ROOT = Path(__file__).resolve().parent.parent

CHUNK_SIZES_MB = [0.0625, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0]
RUNS = 5
DATA_PATH = LAB3_ROOT / "data" / "m10m.txt"
RESULTS_DIR = LAB3_ROOT / "bench" / "results"
CHUNKS_CSV = RESULTS_DIR / "optimize_chunks.csv"
VARIANTS_CSV = RESULTS_DIR / "optimize_variants.csv"


def _parse_runner_output(proc: subprocess.CompletedProcess[str], label: str) -> tuple[float, float, int]:
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed ({proc.returncode}): {proc.stderr.strip()[:500]}")
    parts = proc.stderr.strip().split()
    if len(parts) < 3:
        raise RuntimeError(f"Unexpected runner output for {label}: {proc.stderr!r}")
    return float(parts[-3]), float(parts[-2]), int(parts[-1])


def _run_chunk_worker(chunk_bytes: int, file_path: str) -> None:
    """Monkey-patch CHUNK_BYTES on unmodified git-archived v5-chunks and execute main()."""
    import importlib

    m = importlib.import_module("lab2.main")
    m.CHUNK_BYTES = chunk_bytes
    sys.argv = ["lab2.main", file_path]
    m.main()


def _build_temp_map_float() -> dict[bytes, float]:
    temp_map: dict[bytes, float] = {b"-0.0\n": 0.0, b"-0.0": 0.0}
    for t in range(-999, 1000):
        val = t / 10
        key = f"{val:.1f}".encode("ascii")
        temp_map[key + b"\n"] = val
        temp_map[key] = val
    return temp_map


def _build_temp_map_int() -> dict[bytes, int]:
    temp_map: dict[bytes, int] = {b"-0.0\n": 0, b"-0.0": 0}
    for t in range(-999, 1000):
        key = f"{t / 10:.1f}".encode("ascii")
        temp_map[key + b"\n"] = t
        temp_map[key] = t
    return temp_map


def _flush_buckets_float(buckets, stations, from_values) -> None:
    for name, vals in buckets.items():
        if not vals:
            continue
        chunk_stats = from_values(vals)
        vals.clear()
        existing = stations.get(name)
        if existing is None:
            stations[name] = chunk_stats
        else:
            existing.merge(chunk_stats)


def _write_output_float(stations) -> None:
    output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    sys.stdout.write("".join(output))


def _run_variant_worker(variant: str, file_path: str) -> None:
    from lab2.stats import StationStats

    chunk_bytes = 8 * 1024 * 1024
    stations: dict[bytes, StationStats] = {}
    buckets: dict[bytes, list] = {}
    appends: dict[bytes, Callable] = {}
    from_values = StationStats.from_values

    if variant == "v5_baseline_8mb":
        temp_map = _build_temp_map_float()
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as f:
            readlines = f.readlines
            while True:
                lines = readlines(chunk_bytes)
                if not lines:
                    break
                for line in lines:
                    name, degrees = line.split(b";")
                    val = temp_map[degrees]
                    try:
                        appends[name](val)
                    except KeyError:
                        lst = [val]
                        buckets[name] = lst
                        appends[name] = lst.append
                _flush_buckets_float(buckets, stations, from_values)
        _write_output_float(stations)
        return

    if variant == "v5_float":
        to_float = float
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as f:
            readlines = f.readlines
            while True:
                lines = readlines(chunk_bytes)
                if not lines:
                    break
                for line in lines:
                    name, degrees = line.split(b";")
                    val = to_float(degrees)
                    try:
                        appends[name](val)
                    except KeyError:
                        lst = [val]
                        buckets[name] = lst
                        appends[name] = lst.append
                _flush_buckets_float(buckets, stations, from_values)
        _write_output_float(stations)
        return

    if variant == "v5_partition":
        temp_map = _build_temp_map_float()
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as f:
            readlines = f.readlines
            while True:
                lines = readlines(chunk_bytes)
                if not lines:
                    break
                for line in lines:
                    name, _, degrees = line.partition(b";")
                    val = temp_map[degrees]
                    try:
                        appends[name](val)
                    except KeyError:
                        lst = [val]
                        buckets[name] = lst
                        appends[name] = lst.append
                _flush_buckets_float(buckets, stations, from_values)
        _write_output_float(stations)
        return

    if variant == "v5_int_tenths":
        temp_map_i = _build_temp_map_int()
        int_stats: dict[bytes, list[int]] = {}
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as f:
            readlines = f.readlines
            while True:
                lines = readlines(chunk_bytes)
                if not lines:
                    break
                for line in lines:
                    name, degrees = line.split(b";")
                    val = temp_map_i[degrees]
                    try:
                        appends[name](val)
                    except KeyError:
                        lst = [val]
                        buckets[name] = lst
                        appends[name] = lst.append
                for name, vals in buckets.items():
                    if not vals:
                        continue
                    lo = min(vals)
                    hi = max(vals)
                    sm = sum(vals)
                    cnt = len(vals)
                    vals.clear()
                    ex = int_stats.get(name)
                    if ex is None:
                        int_stats[name] = [lo, sm, hi, cnt]
                    else:
                        if lo < ex[0]:
                            ex[0] = lo
                        if hi > ex[2]:
                            ex[2] = hi
                        ex[1] += sm
                        ex[3] += cnt
        out = []
        for key in sorted(int_stats):
            lo, sm, hi, cnt = int_stats[key]
            mean_t = ((sm / cnt + 0.5) // 1) / 10
            if mean_t == 0:
                mean_t = 0.0
            out.append(f"{key.decode('utf-8')};{lo / 10:.1f};{mean_t:.1f};{hi / 10:.1f}\n")
        sys.stdout.write("".join(out))
        return

    if variant == "v5_mmap_lines":
        temp_map = _build_temp_map_float()
        with open(file_path, "rb") as f:
            mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
            try:
                size = mm.size()
                pos = 0
                while pos < size:
                    end = min(pos + chunk_bytes, size)
                    if end < size:
                        nl = mm.find(b"\n", end)
                        end = size if nl == -1 else nl + 1
                    chunk = mm[pos:end]
                    pos = end
                    for line in chunk.splitlines():
                        if not line:
                            continue
                        name, degrees = line.split(b";")
                        val = temp_map[degrees]
                        try:
                            appends[name](val)
                        except KeyError:
                            lst = [val]
                            buckets[name] = lst
                            appends[name] = lst.append
                    _flush_buckets_float(buckets, stations, from_values)
            finally:
                mm.close()
        _write_output_float(stations)
        return

    raise ValueError(f"Unknown variant: {variant}")


VARIANTS: list[tuple[str, str]] = [
    ("v5_baseline_8mb", "readlines(8MB) + split + temp_map (база v5)"),
    ("v5_float", "readlines(8MB) + split + float() вместо temp_map"),
    ("v5_partition", "readlines(8MB) + partition(b';') вместо split"),
    ("v5_int_tenths", "readlines(8MB) + split + целые десятые вместо float"),
    ("v5_mmap_lines", "mmap + splitlines(8MB) + split + temp_map"),
]


def _run_via_runner(mode: str, arg: str, v5_pypath: Path) -> tuple[float, float, float, int]:
    from bench.versions import RUNNER_PATH, make_utf8_env

    env = make_utf8_env(f"{v5_pypath};{LAB3_ROOT}" if sys.platform == "win32" else f"{v5_pypath}:{LAB3_ROOT}")
    cmd = [sys.executable, str(RUNNER_PATH), "--script", __file__, f"--worker-{mode}", arg, str(DATA_PATH)]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env, timeout=600)
    wall_s = time.perf_counter() - t0
    cpu_user_s, cpu_sys_s, peak_rss = _parse_runner_output(proc, f"{mode}={arg}")
    return wall_s, cpu_user_s, cpu_sys_s, peak_rss


def main() -> None:
    if len(sys.argv) == 4 and sys.argv[1] == "--worker-chunk":
        _run_chunk_worker(int(sys.argv[2]), sys.argv[3])
        return
    if len(sys.argv) == 4 and sys.argv[1] == "--worker-variant":
        _run_variant_worker(sys.argv[2], sys.argv[3])
        return

    if str(LAB3_ROOT) not in sys.path:
        sys.path.insert(0, str(LAB3_ROOT))
    from bench.versions import VERSION_BY_NAME, ensure_version

    import argparse

    parser = argparse.ArgumentParser(description="Chunk size and variant optimization benchmarks")
    parser.add_argument("--chunks-only", action="store_true", help="Only run Sweep A (chunk sizes)")
    args = parser.parse_args()

    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Missing {DATA_PATH}. Run bench/bench.py first.")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    v5_spec = VERSION_BY_NAME["v5-chunks"]
    v5_root = ensure_version(v5_spec)
    v5_pypath = v5_root / v5_spec.pythonpath_rel

    print("=== Sweep A: v5-chunks CHUNK_BYTES (64 KB .. 32 MB) on m10m ===", flush=True)
    with open(CHUNKS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["chunk_mb", "chunk_bytes", "run", "wall_s", "cpu_user_s", "cpu_sys_s", "peak_rss_bytes"])
        for mb in CHUNK_SIZES_MB:
            cbytes = int(mb * (1 << 20))
            label = f"{cbytes // 1024}KB" if mb < 1 else f"{int(mb)}MB"
            print(f"Warmup chunk={label} ...", flush=True)
            _run_via_runner("chunk", str(cbytes), v5_pypath)
            for run in range(1, RUNS + 1):
                wall_s, cpu_user_s, cpu_sys_s, peak_rss = _run_via_runner("chunk", str(cbytes), v5_pypath)
                writer.writerow([mb, cbytes, run, f"{wall_s:.6f}", f"{cpu_user_s:.6f}", f"{cpu_sys_s:.6f}", peak_rss])
                f.flush()
                print(
                    f"  chunk={label:5s} run {run}/{RUNS}: wall={wall_s:.3f}s "
                    f"sys={cpu_sys_s:.3f}s rss={peak_rss / 1024**2:.1f}MB",
                    flush=True,
                )

    if args.chunks_only:
        print(f"\nSaved {CHUNKS_CSV}", flush=True)
        return

    print("\n=== Sweep B: implementation variants on m10m ===", flush=True)
    with open(VARIANTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["variant", "description", "run", "wall_s", "cpu_user_s", "cpu_sys_s", "peak_rss_bytes"])
        for variant, desc in VARIANTS:
            print(f"Warmup variant={variant} ...", flush=True)
            _run_via_runner("variant", variant, v5_pypath)
            for run in range(1, RUNS + 1):
                wall_s, cpu_user_s, cpu_sys_s, peak_rss = _run_via_runner("variant", variant, v5_pypath)
                writer.writerow([variant, desc, run, f"{wall_s:.6f}", f"{cpu_user_s:.6f}", f"{cpu_sys_s:.6f}", peak_rss])
                f.flush()
                print(
                    f"  {variant:16s} run {run}/{RUNS}: wall={wall_s:.3f}s "
                    f"rss={peak_rss / 1024**2:.1f}MB",
                    flush=True,
                )

    print(f"\nSaved {CHUNKS_CSV} and {VARIANTS_CSV}", flush=True)


if __name__ == "__main__":
    main()
