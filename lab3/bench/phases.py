from __future__ import annotations

import argparse
import csv
import pstats
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import (
    DATA_DIR,
    RESULTS_DIR,
    VERSIONS,
    ensure_version,
    ensure_versions,
    make_utf8_env,
    version_exec_spec,
)

FILES: list[tuple[str, int]] = [
    ("m1m", 1_000_000),
    ("m10m", 10_000_000),
]
STAGES = ["read", "parse", "aggregate", "full"]
RUNS = 5
PHASES_CSV = RESULTS_DIR / "phases.csv"
CPROFILE_CSV = RESULTS_DIR / "cprofile.csv"
CHUNK_BYTES = 8 * 1024 * 1024


def _build_temp_map() -> dict[bytes, float]:
    temp_map: dict[bytes, float] = {b"-0.0\n": 0.0, b"-0.0": 0.0}
    for t in range(-999, 1000):
        val = t / 10
        key = f"{val:.1f}".encode("ascii")
        temp_map[key + b"\n"] = val
        temp_map[key] = val
    return temp_map


def _run_phase_worker(version_name: str, file_path: str, stage: str) -> None:
    """Measure cumulative stages (read / parse / aggregate / full) using each version's real loop."""
    if stage not in STAGES:
        raise ValueError(f"Unknown stage: {stage}")

    to_float = float
    t_out = 0.0
    t0 = time.perf_counter()

    if version_name == "v1-dict":
        stations: dict[bytes, list] = {}
        with open(file_path, "rb") as file:
            if stage == "read":
                for _line in file:
                    pass
            elif stage == "parse":
                for line in file:
                    name, degrees = line.split(b";")
                    to_float(degrees)
            else:
                for line in file:
                    name, degrees = line.split(b";")
                    val = to_float(degrees)
                    try:
                        data = stations[name]
                        if val < data[0]:
                            data[0] = val
                        elif val > data[2]:
                            data[2] = val
                        data[1] += val
                        data[3] += 1
                    except KeyError:
                        stations[name] = [val, val, val, 1]
        t_loop = time.perf_counter() - t0
        if stage == "full":
            t1 = time.perf_counter()
            for key in sorted(stations):
                data = stations[key]
                mean = ((data[1] / data[3] * 10 + 0.5) // 1) / 10
                if mean == 0:
                    mean = 0.0
                print(f"{key.decode('utf-8')};{data[0]:.1f};{mean:.1f};{data[2]:.1f}")
            t_out = time.perf_counter() - t1

    elif version_name in ("v2-class", "v3-slots", "v4-tempmap"):
        from lab2.stats import StationStats

        stations_cls: dict[bytes, StationStats] = {}
        get_station = stations_cls.get
        buf = 4 * 1024 * 1024 if version_name != "v2-class" else -1
        temp_map = _build_temp_map() if version_name == "v4-tempmap" else None

        with open(file_path, "rb", buffering=buf) as file:
            if stage == "read":
                for _line in file:
                    pass
            elif stage == "parse":
                if temp_map is not None:
                    for line in file:
                        name, degrees = line.split(b";")
                        _ = temp_map[degrees]
                else:
                    for line in file:
                        name, degrees = line.split(b";")
                        to_float(degrees)
            else:
                if version_name == "v2-class":
                    for line in file:
                        name, degrees = line.split(b";")
                        val = to_float(degrees)
                        try:
                            stations_cls[name].update(val)
                        except KeyError:
                            stations_cls[name] = StationStats(val)
                elif version_name == "v3-slots":
                    for line in file:
                        name, degrees = line.split(b";")
                        val = to_float(degrees)
                        st = get_station(name)
                        if st is None:
                            stations_cls[name] = StationStats(val)
                        else:
                            st.update(val)
                else:
                    for line in file:
                        name, degrees = line.split(b";")
                        val = temp_map[degrees]
                        st = get_station(name)
                        if st is None:
                            stations_cls[name] = StationStats(val)
                        else:
                            st.update(val)
        t_loop = time.perf_counter() - t0
        if stage == "full":
            t1 = time.perf_counter()
            if version_name == "v2-class":
                for key in sorted(stations_cls):
                    print(f"{key.decode('utf-8')};{stations_cls[key]}")
            else:
                output = [f"{key.decode('utf-8')};{stations_cls[key]}\n" for key in sorted(stations_cls)]
                sys.stdout.write("".join(output))
            t_out = time.perf_counter() - t1

    elif version_name == "v5-chunks":
        from lab2.stats import StationStats

        stations_c: dict[bytes, StationStats] = {}
        buckets: dict[bytes, list[float]] = {}
        appends: dict[bytes, Callable[[float], None]] = {}
        temp_map = _build_temp_map()
        from_values = StationStats.from_values

        with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
            readlines = file.readlines
            if stage == "read":
                while True:
                    lines = readlines(CHUNK_BYTES)
                    if not lines:
                        break
            elif stage == "parse":
                while True:
                    lines = readlines(CHUNK_BYTES)
                    if not lines:
                        break
                    for line in lines:
                        name, degrees = line.split(b";")
                        _ = temp_map[degrees]
            else:
                while True:
                    lines = readlines(CHUNK_BYTES)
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
                    for name, vals in buckets.items():
                        if not vals:
                            continue
                        chunk_stats = from_values(vals)
                        vals.clear()
                        existing = stations_c.get(name)
                        if existing is None:
                            stations_c[name] = chunk_stats
                        else:
                            existing.merge(chunk_stats)
        t_loop = time.perf_counter() - t0
        if stage == "full":
            t1 = time.perf_counter()
            output = [f"{key.decode('utf-8')};{stations_c[key]}\n" for key in sorted(stations_c)]
            sys.stdout.write("".join(output))
            t_out = time.perf_counter() - t1
    else:
        raise ValueError(f"Unknown version: {version_name}")

    print(f"phase_loop={t_loop:.6f} phase_output={t_out:.6f}", file=sys.stderr)


def _format_func_name(func_key: tuple[str, int, str]) -> str:
    filename, _lineno, func = func_key
    norm = filename.replace("\\", "/")
    if norm == "~" or func.startswith("<"):
        return func
    if "lab1/" in norm or "lab2/" in norm:
        short = norm.split("/")[-1]
        return f"{short}:{func}"
    return f"{Path(norm).name}:{func}"


def collect_cprofile() -> None:
    print("\n=== Collecting cProfile on unmodified git-archived versions (m10m) ===", flush=True)
    data_path = DATA_DIR / "m10m.txt"
    rows: list[dict[str, object]] = []

    for spec in VERSIONS:
        mode, target, pypath = version_exec_spec(spec)
        env = make_utf8_env(pypath)
        with tempfile.NamedTemporaryFile(suffix=".prof", delete=False) as tmp:
            prof_path = Path(tmp.name)
        try:
            cmd = (
                [sys.executable, "-m", "cProfile", "-o", str(prof_path), target, str(data_path)]
                if mode == "script"
                else [sys.executable, "-m", "cProfile", "-o", str(prof_path), "-m", target, str(data_path)]
            )
            print(f"  Profiling {spec.name} ({spec.commit}) ...", flush=True)
            proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env, timeout=600)
            if proc.returncode != 0:
                raise RuntimeError(f"cProfile failed for {spec.name}: {proc.stderr.strip()[:500]}")

            st = pstats.Stats(str(prof_path))
            agg: dict[str, list[float]] = {}
            total_tottime = 0.0
            for key, (_cc, ncalls, tottime, cumtime, _callers) in st.stats.items():
                label = _format_func_name(key)
                if label not in agg:
                    agg[label] = [0, 0.0, 0.0]
                agg[label][0] += ncalls
                agg[label][1] += tottime
                agg[label][2] = max(agg[label][2], cumtime)
                total_tottime += tottime

            for label, (ncalls, tottime, cumtime) in sorted(agg.items(), key=lambda kv: kv[1][1], reverse=True):
                if tottime <= 0.0:
                    continue
                share_pct = 100.0 * tottime / total_tottime if total_tottime > 0 else 0.0
                rows.append(
                    {
                        "version": spec.name,
                        "func": label,
                        "ncalls": int(ncalls),
                        "tottime": f"{tottime:.6f}",
                        "cumtime": f"{cumtime:.6f}",
                        "share_pct": f"{share_pct:.4f}",
                    }
                )
            print(f"    total_tottime={total_tottime:.3f}s, unique_funcs={len(agg)}", flush=True)
        finally:
            if prof_path.exists():
                prof_path.unlink()

    with open(CPROFILE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["version", "func", "ncalls", "tottime", "cumtime", "share_pct"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {CPROFILE_CSV} ({len(rows)} rows)", flush=True)


def main() -> None:
    if len(sys.argv) == 5 and sys.argv[1] == "--worker-phase":
        _run_phase_worker(sys.argv[2], sys.argv[3], sys.argv[4])
        return

    parser = argparse.ArgumentParser(description="Cumulative-stage phase profiling and cProfile")
    parser.add_argument("--skip-cprofile", action="store_true", help="Skip cProfile run (keep existing cprofile.csv)")
    args = parser.parse_args()

    ensure_versions()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=== Collecting cumulative-stage phase timings (real loops, perf_counter) ===", flush=True)
    with open(PHASES_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["version", "file", "rows", "stage", "run", "phase_loop_s", "phase_output_s"])

        for spec in VERSIONS:
            pypath = None
            if spec.pythonpath_rel is not None:
                vroot = ensure_version(spec)
                pypath = vroot / spec.pythonpath_rel
            env = make_utf8_env(pypath)

            for file_name, rows_count in FILES:
                data_path = DATA_DIR / f"{file_name}.txt"
                if not data_path.exists():
                    raise FileNotFoundError(f"Missing {data_path}. Run bench/bench.py first.")

                for stage in STAGES:
                    # Warmup
                    subprocess.run(
                        [sys.executable, __file__, "--worker-phase", spec.name, str(data_path), stage],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        timeout=600,
                        check=True,
                    )

                    vals_loop = []
                    for run in range(1, RUNS + 1):
                        r = subprocess.run(
                            [sys.executable, __file__, "--worker-phase", spec.name, str(data_path), stage],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE,
                            text=True,
                            encoding="utf-8",
                            env=env,
                            timeout=600,
                            check=True,
                        )
                        parsed: dict[str, float] = {}
                        for token in r.stderr.strip().split():
                            if "=" in token:
                                k, v = token.split("=", 1)
                                parsed[k] = float(v)
                        writer.writerow(
                            [
                                spec.name,
                                file_name,
                                rows_count,
                                stage,
                                run,
                                f"{parsed['phase_loop']:.6f}",
                                f"{parsed['phase_output']:.6f}",
                            ]
                        )
                        vals_loop.append(parsed["phase_loop"])
                    f.flush()
                    med_loop = sorted(vals_loop)[len(vals_loop) // 2]
                    print(f"  {spec.name:10s} {file_name:4s} {stage:9s}: median_loop={med_loop:.3f}s", flush=True)

    print(f"Saved {PHASES_CSV}", flush=True)
    if not args.skip_cprofile:
        collect_cprofile()


if __name__ == "__main__":
    main()
