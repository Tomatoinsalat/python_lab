import csv
import os
import pstats
import random
import subprocess
import sys
import time
import timeit
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

import psutil

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
RESULTS_DIR.mkdir(exist_ok=True)

VERSIONS = [
    ("v0_lab1", BASE_DIR / "versions/v0_lab1/main.py"),
    ("v1_class", BASE_DIR / "versions/v1_class/main.py"),
    ("v2_slots", BASE_DIR / "versions/v2_slots/main.py"),
    ("v3_chunks", BASE_DIR / "versions/v3_chunks/main.py"),
]


def run_once(script: Path, data_file: Path, env: dict[str, str] | None = None) -> dict[str, float]:
    cmd = [sys.executable, str(BASE_DIR / "runner.py"), str(script), str(data_file)]
    t0 = time.perf_counter()
    res = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
    wall_s = time.perf_counter() - t0
    last_line = res.stderr.strip().splitlines()[-1]
    user_s, sys_s, peak_bytes = last_line.split()
    return {
        "wall_s": wall_s,
        "user_s": float(user_s),
        "sys_s": float(sys_s),
        "max_rss_mb": int(peak_bytes) / (1024 * 1024),
    }


def bench_versions() -> None:
    sizes = [
        (1_000_000, DATA_DIR / "measurements_1m.txt", 5),
        (10_000_000, DATA_DIR / "measurements_10m.txt", 5),
        (100_000_000, DATA_DIR / "measurements_100m.txt", 3),
    ]
    rows_out = []
    for n_rows, data_file, repeats in sizes:
        file_mb = data_file.stat().st_size / (1024 * 1024)
        if n_rows == 100_000_000:
            run_once(VERSIONS[-1][1], data_file)
        for name, script in VERSIONS:
            if n_rows < 100_000_000:
                run_once(script, data_file)
            for run_idx in range(1, repeats + 1):
                m = run_once(script, data_file)
                rows_out.append({
                    "version": name,
                    "rows": n_rows,
                    "file_mb": round(file_mb, 3),
                    "run": run_idx,
                    "wall_s": round(m["wall_s"], 6),
                    "user_s": round(m["user_s"], 6),
                    "sys_s": round(m["sys_s"], 6),
                    "max_rss_mb": round(m["max_rss_mb"], 3),
                })
                print(f"[versions] {name} rows={n_rows} run={run_idx}: {m['wall_s']:.3f}s", flush=True)

    write_csv(
        RESULTS_DIR / "versions.csv",
        ["version", "rows", "file_mb", "run", "wall_s", "user_s", "sys_s", "max_rss_mb"],
        rows_out,
    )


def bench_variants() -> None:
    data_file = DATA_DIR / "measurements_10m.txt"
    configs = [
        ("v3_chunks", f"{mb}MB", mb, BASE_DIR / "versions/v3_chunks/main.py", {**os.environ, "CHUNK_MB": str(mb)})
        for mb in (1, 4, 8, 16, 32)
    ]
    configs.append(("v2_tempmap", "temp_map", 0, BASE_DIR / "variants/v2_tempmap/main.py", None))
    configs.append(("v3_float", "float_8MB", 8, BASE_DIR / "variants/v3_float/main.py", {**os.environ, "CHUNK_MB": "8"}))

    rows_out = []
    for variant, param, chunk_mb, script, env in configs:
        run_once(script, data_file, env=env)
        for run_idx in range(1, 6):
            m = run_once(script, data_file, env=env)
            rows_out.append({
                "variant": variant,
                "param": param,
                "chunk_mb": chunk_mb,
                "run": run_idx,
                "wall_s": round(m["wall_s"], 6),
                "user_s": round(m["user_s"], 6),
                "sys_s": round(m["sys_s"], 6),
                "max_rss_mb": round(m["max_rss_mb"], 3),
            })
            print(f"[variants] {variant} ({param}) run={run_idx}: {m['wall_s']:.3f}s", flush=True)

    write_csv(
        RESULTS_DIR / "variants.csv",
        ["variant", "param", "chunk_mb", "run", "wall_s", "user_s", "sys_s", "max_rss_mb"],
        rows_out,
    )


def bench_phases() -> None:
    sizes = [
        (1_000_000, DATA_DIR / "measurements_1m.txt"),
        (10_000_000, DATA_DIR / "measurements_10m.txt"),
    ]
    rows_out = []
    for n_rows, data_file in sizes:
        for name, _ in VERSIONS:
            cmd = [sys.executable, str(BASE_DIR / "phases_runner.py"), name, str(data_file)]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
            for run_idx in range(1, 6):
                res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
                r, p, a, o = (float(x) for x in res.stderr.strip().splitlines()[-1].split())
                rows_out.append({
                    "version": name,
                    "rows": n_rows,
                    "run": run_idx,
                    "read_s": round(r, 6),
                    "parse_s": round(p, 6),
                    "agg_s": round(a, 6),
                    "output_s": round(o, 6),
                })
                print(f"[phases] {name} rows={n_rows} run={run_idx}: r={r:.3f} p={p:.3f} a={a:.3f} o={o:.3f}", flush=True)

    write_csv(
        RESULTS_DIR / "phases.csv",
        ["version", "rows", "run", "read_s", "parse_s", "agg_s", "output_s"],
        rows_out,
    )


def bench_cprofile() -> None:
    data_file = DATA_DIR / "measurements_10m.txt"
    prof_file = BASE_DIR / "tmp_cprof.prof"
    rows_out = []
    for name, script in VERSIONS:
        cmd = [sys.executable, "-m", "cProfile", "-o", str(prof_file), str(script), str(data_file)]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, check=True)
        stats = pstats.Stats(str(prof_file)).stats
        items = []
        for (_fname, _line, func), (_cc, ncalls, tottime, cumtime, _callers) in stats.items():
            items.append((tottime, func, ncalls, cumtime))
        items.sort(reverse=True)
        for tottime, func, ncalls, cumtime in items[:25]:
            rows_out.append({
                "version": name,
                "func": func,
                "ncalls": ncalls,
                "tottime": round(tottime, 6),
                "cumtime": round(cumtime, 6),
            })
        print(f"[cprofile] {name} done", flush=True)
    if prof_file.exists():
        prof_file.unlink()

    write_csv(
        RESULTS_DIR / "cprofile.csv",
        ["version", "func", "ncalls", "tottime", "cumtime"],
        rows_out,
    )


class PlainClass:
    def __init__(self, v: float) -> None:
        self._min = v
        self._max = v
        self._sum = v
        self._count = 1

    def update(self, v: float) -> None:
        if v < self._min:
            self._min = v
        if v > self._max:
            self._max = v
        self._sum += v
        self._count += 1


class SlotsClass:
    __slots__ = ("_min", "_max", "_sum", "_count")

    def __init__(self, v: float) -> None:
        self._min = v
        self._max = v
        self._sum = v
        self._count = 1

    def update(self, v: float) -> None:
        if v < self._min:
            self._min = v
        if v > self._max:
            self._max = v
        self._sum += v
        self._count += 1


@dataclass
class DataClass:
    min_v: float
    max_v: float
    sum_v: float
    count: int

    def update(self, v: float) -> None:
        if v < self.min_v:
            self.min_v = v
        if v > self.max_v:
            self.max_v = v
        self.sum_v += v
        self.count += 1


@dataclass(slots=True)
class SlotsDataClass:
    min_v: float
    max_v: float
    sum_v: float
    count: int

    def update(self, v: float) -> None:
        if v < self.min_v:
            self.min_v = v
        if v > self.max_v:
            self.max_v = v
        self.sum_v += v
        self.count += 1


def bench_micro() -> None:
    number = 200_000
    repeat = 7
    cases = [
        ("dict", "d = {'min': 1.0, 'max': 1.0, 'sum': 1.0, 'count': 1}",
         "if 2.0 < d['min']: d['min'] = 2.0\nif 2.0 > d['max']: d['max'] = 2.0\nd['sum'] += 2.0\nd['count'] += 1",
         lambda: {"min": 1.0, "max": 1.0, "sum": 1.0, "count": 1}),
        ("list", "lst = [1.0, 1.0, 1.0, 1]",
         "if 2.0 < lst[0]: lst[0] = 2.0\nelif 2.0 > lst[2]: lst[2] = 2.0\nlst[1] += 2.0\nlst[3] += 1",
         lambda: [1.0, 1.0, 1.0, 1]),
        ("class", "obj = PlainClass(1.0)", "obj.update(2.0)", lambda: PlainClass(1.0)),
        ("class_slots", "obj = SlotsClass(1.0)", "obj.update(2.0)", lambda: SlotsClass(1.0)),
        ("dataclass", "obj = DataClass(1.0, 1.0, 1.0, 1)", "obj.update(2.0)", lambda: DataClass(1.0, 1.0, 1.0, 1)),
        ("dataclass_slots", "obj = SlotsDataClass(1.0, 1.0, 1.0, 1)", "obj.update(2.0)", lambda: SlotsDataClass(1.0, 1.0, 1.0, 1)),
    ]

    rows_out = []
    for kind, setup, stmt, factory in cases:
        tracemalloc.start()
        objs = [factory() for _ in range(100_000)]
        used, _ = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        bytes_per_obj = used / len(objs)

        times = timeit.repeat(stmt, setup=setup, repeat=repeat, number=number, globals=globals())
        for idx, t in enumerate(times, start=1):
            rows_out.append({
                "kind": kind,
                "repeat_idx": idx,
                "ns_per_op": round(t / number * 1e9, 3),
                "bytes_per_obj": round(bytes_per_obj, 2),
            })
        print(f"[micro] {kind}: min={min(times)/number*1e9:.1f} ns, {bytes_per_obj:.1f} B", flush=True)

    write_csv(
        RESULTS_DIR / "micro.csv",
        ["kind", "repeat_idx", "ns_per_op", "bytes_per_obj"],
        rows_out,
    )


def generate_stations_file(out_path: Path, n_stations: int, n_rows: int = 2_000_000) -> None:
    stations = []
    with open(DATA_DIR / "weather_stations.csv", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            name, mean = line.rstrip("\n").split(";")
            stations.append((name, float(mean)))
    rng = random.Random(42)
    subset = rng.sample(stations, n_stations) if n_stations < len(stations) else stations
    batch = 100_000
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        written = 0
        while written < n_rows:
            size = min(batch, n_rows - written)
            lines = []
            for name, mean in rng.choices(subset, k=size):
                tenths = max(-999, min(999, round(rng.gauss(mean, 10.0) * 10)))
                lines.append(f"{name};{tenths / 10:.1f}\n")
            f.write("".join(lines))
            written += size


def bench_stations() -> None:
    n_rows = 2_000_000
    counts = [10, 50, 100, 200, 411]
    target_versions = [VERSIONS[0], VERSIONS[3]]
    rows_out = []

    for k in counts:
        data_file = DATA_DIR / f"stations_{k}.txt"
        if not data_file.exists():
            generate_stations_file(data_file, k, n_rows)
        for name, script in target_versions:
            run_once(script, data_file)
            for run_idx in range(1, 6):
                m = run_once(script, data_file)
                rows_out.append({
                    "version": name,
                    "n_stations": k,
                    "rows": n_rows,
                    "run": run_idx,
                    "wall_s": round(m["wall_s"], 6),
                    "user_s": round(m["user_s"], 6),
                    "sys_s": round(m["sys_s"], 6),
                    "max_rss_mb": round(m["max_rss_mb"], 3),
                })
                print(f"[stations] {name} k={k} run={run_idx}: {m['wall_s']:.3f}s", flush=True)

    write_csv(
        RESULTS_DIR / "stations.csv",
        ["version", "n_stations", "rows", "run", "wall_s", "user_s", "sys_s", "max_rss_mb"],
        rows_out,
    )


def bench_trace() -> None:
    data_file = DATA_DIR / "measurements_10m.txt"
    rows_out = []
    for name, script in (VERSIONS[0], VERSIONS[3]):
        run_once(script, data_file)
        proc = subprocess.Popen([sys.executable, str(script), str(data_file)], stdout=subprocess.DEVNULL)
        t0 = time.perf_counter()
        try:
            ps = psutil.Process(proc.pid)
        except psutil.Error:
            ps = None
        while proc.poll() is None:
            t = time.perf_counter() - t0
            if ps is not None:
                try:
                    cpu = ps.cpu_times()
                    rss_mb = ps.memory_info().rss / (1024 * 1024)
                    rows_out.append({
                        "version": name,
                        "t": round(t, 4),
                        "cpu_s": round(cpu.user + cpu.system, 6),
                        "rss_mb": round(rss_mb, 3),
                    })
                except psutil.Error:
                    pass
            time.sleep(0.03)
        proc.wait()
        print(f"[trace] {name} samples={sum(1 for r in rows_out if r['version'] == name)}", flush=True)

    write_csv(
        RESULTS_DIR / "trace.csv",
        ["version", "t", "cpu_s", "rss_mb"],
        rows_out,
    )


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    targets = sys.argv[1:] or ["all"]
    mapping = {
        "micro": bench_micro,
        "trace": bench_trace,
        "cprofile": bench_cprofile,
        "stations": bench_stations,
        "phases": bench_phases,
        "variants": bench_variants,
        "versions": bench_versions,
    }
    if "all" in targets:
        for fn in mapping.values():
            fn()
    else:
        for t in targets:
            mapping[t]()


if __name__ == "__main__":
    main()
