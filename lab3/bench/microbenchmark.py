from __future__ import annotations

import csv
import importlib.util
import random
import sys
import timeit
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import RESULTS_DIR, VERSION_BY_NAME, ensure_version

MICRO_CSV = RESULTS_DIR / "microbenchmark.csv"
MICRO_MEM_CSV = RESULTS_DIR / "microbenchmark_mem.csv"

N_VALUES = 1_000
NUMBER = 1_000  # N_VALUES * NUMBER = 1_000_000 updates per repeat
REPEATS = 7
N_STATIONS = 411
N_MEM_OBJECTS = 50_000


def _load_stats_class(version_name: str, unique_mod_name: str):
    spec = VERSION_BY_NAME[version_name]
    root = ensure_version(spec)
    stats_path = root / spec.pythonpath_rel / "lab2" / "stats.py"
    mod_spec = importlib.util.spec_from_file_location(unique_mod_name, stats_path)
    if mod_spec is None or mod_spec.loader is None:
        raise RuntimeError(f"Failed to load {stats_path}")
    mod = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(mod)
    return mod.StationStats


@dataclass
class DataClassStats:
    _min: float
    _max: float
    _sum: float
    _count: int

    def update(self, value: float) -> None:
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value
        self._sum += value
        self._count += 1


@dataclass(slots=True)
class DataClassSlotsStats:
    _min: float
    _max: float
    _sum: float
    _count: int

    def update(self, value: float) -> None:
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value
        self._sum += value
        self._count += 1


def _bench_pure(kind: str, cls, values: list[float], base_ns: float) -> tuple[list[float], list[float]]:
    """Measure update cost per value over realistic Gaussian values, subtracting empty-loop overhead."""
    g: dict[str, object] = {"vals": values, "cls": cls}
    if kind == "list":
        setup = "s = [0.0, 0.0, 0.0, 1]"
        stmt = (
            "for v in vals:\n"
            "    if v < s[0]: s[0] = v\n"
            "    elif v > s[2]: s[2] = v\n"
            "    s[1] += v\n"
            "    s[3] += 1"
        )
    elif kind == "dict":
        setup = "s = {'min': 0.0, 'max': 0.0, 'sum': 0.0, 'count': 1}"
        stmt = (
            "for v in vals:\n"
            "    if v < s['min']: s['min'] = v\n"
            "    elif v > s['max']: s['max'] = v\n"
            "    s['sum'] += v\n"
            "    s['count'] += 1"
        )
    elif kind == "inline_attrs":
        setup = "s = cls(0.0)"
        stmt = (
            "for v in vals:\n"
            "    if v < s._min: s._min = v\n"
            "    elif v > s._max: s._max = v\n"
            "    s._sum += v\n"
            "    s._count += 1"
        )
    elif kind == "dataclass":
        setup = "s = cls(0.0, 0.0, 0.0, 1)"
        stmt = "for v in vals:\n    s.update(v)"
    else:
        setup = "s = cls(0.0)"
        stmt = "for v in vals:\n    s.update(v)"

    # Warmup
    timeit.timeit(stmt, setup=setup, number=10, globals=g)
    times = timeit.repeat(stmt, setup=setup, repeat=REPEATS, number=NUMBER, globals=g)
    per_series = NUMBER * len(values)
    raw = [t / per_series * 1e9 for t in times]
    adj = [r - base_ns for r in raw]
    return raw, adj


def _bench_dict_lookup(kind: str, cls, keys: list[bytes], values: list[float]) -> list[float]:
    """Measure dict.get + update on 1,000,000 realistic (station, temp) pairs with 411 stations."""
    pairs = list(zip(keys, values))
    n = len(pairs)

    if kind == "baseline_get":
        def run() -> None:
            stations: dict[bytes, object] = {}
            get = stations.get
            for k, _v in pairs:
                _ = get(k)
    elif kind == "list":
        def run() -> None:
            stations: dict[bytes, list] = {}
            get = stations.get
            for k, v in pairs:
                st = get(k)
                if st is None:
                    stations[k] = [v, v, v, 1]
                else:
                    if v < st[0]:
                        st[0] = v
                    elif v > st[2]:
                        st[2] = v
                    st[1] += v
                    st[3] += 1
    elif kind == "dict":
        def run() -> None:
            stations: dict[bytes, dict] = {}
            get = stations.get
            for k, v in pairs:
                st = get(k)
                if st is None:
                    stations[k] = {"min": v, "max": v, "sum": v, "count": 1}
                else:
                    if v < st["min"]:
                        st["min"] = v
                    elif v > st["max"]:
                        st["max"] = v
                    st["sum"] += v
                    st["count"] += 1
    elif kind == "inline_attrs":
        def run() -> None:
            stations: dict[bytes, object] = {}
            get = stations.get
            for k, v in pairs:
                st = get(k)
                if st is None:
                    stations[k] = cls(v)
                else:
                    if v < st._min:
                        st._min = v
                    elif v > st._max:
                        st._max = v
                    st._sum += v
                    st._count += 1
    elif kind == "dataclass":
        def run() -> None:
            stations: dict[bytes, object] = {}
            get = stations.get
            for k, v in pairs:
                st = get(k)
                if st is None:
                    stations[k] = cls(v, v, v, 1)
                else:
                    st.update(v)
    else:
        def run() -> None:
            stations: dict[bytes, object] = {}
            get = stations.get
            for k, v in pairs:
                st = get(k)
                if st is None:
                    stations[k] = cls(v)
                else:
                    st.update(v)

    run()  # warmup
    times = timeit.repeat(run, repeat=REPEATS, number=1)
    return [t / n * 1e9 for t in times]


def _measure_memory(kind: str, cls, n: int = N_MEM_OBJECTS) -> float:
    tracemalloc.start()
    if kind == "list":
        objs = [[1.5, 1.5, 1.5, 1] for _ in range(n)]
    elif kind == "dict":
        objs = [{"min": 1.5, "max": 1.5, "sum": 1.5, "count": 1} for _ in range(n)]
    elif kind == "dataclass":
        objs = [cls(1.5, 1.5, 1.5, 1) for _ in range(n)]
    else:
        objs = [cls(1.5) for _ in range(n)]
    used, _peak = tracemalloc.get_traced_memory()
    _ = len(objs)
    tracemalloc.stop()
    return used / n


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    StatsPlain = _load_stats_class("v2-class", "_stats_plain_v2")
    StatsSlots = _load_stats_class("v3-slots", "_stats_slots_v3")

    rng = random.Random(42)
    values = [round(rng.gauss(15.0, 10.0), 1) for _ in range(N_VALUES)]
    per_series = NUMBER * N_VALUES
    empty_times = timeit.repeat("for v in vals:\n    pass", repeat=REPEATS, number=NUMBER, globals={"vals": values})
    base_ns = sorted(empty_times)[REPEATS // 2] / per_series * 1e9
    print(f"Empty loop baseline: {base_ns:.2f} ns/iter", flush=True)

    # Realistic 1,000,000 (station, temp) pairs with 411 stations
    rng2 = random.Random(42)
    station_names = [f"Station_{i:03d}".encode("ascii") for i in range(N_STATIONS)]
    keys = rng2.choices(station_names, k=N_VALUES * NUMBER)
    big_vals = [round(rng2.gauss(15.0, 10.0), 1) for _ in range(N_VALUES * NUMBER)]

    methods = [
        ("только цикл + dict.get", "baseline_get", None),
        ("list [min, sum, max, cnt]", "list", list),
        ("dict {'min','max','sum','count'}", "dict", dict),
        ("StationStats (inline, без вызова)", "inline_attrs", StatsSlots),
        ("StationStats (no __slots__, v2)", "class", StatsPlain),
        ("StationStats (__slots__, v3)", "class", StatsSlots),
        ("dataclass", "dataclass", DataClassStats),
        ("dataclass(slots=True)", "dataclass", DataClassSlotsStats),
    ]

    print(f"=== Microbenchmark: {N_VALUES * NUMBER:,} ops × {REPEATS} repeats ===", flush=True)
    rows: list[dict[str, object]] = []
    mem_rows: list[dict[str, object]] = []

    for name, kind, cls in methods:
        dict_ns = _bench_dict_lookup(kind, cls, keys, big_vals)
        for rep, ns in enumerate(dict_ns, start=1):
            rows.append(
                {
                    "method": name,
                    "scenario": "dict_lookup_update",
                    "repeat": rep,
                    "ns_per_op": f"{ns:.3f}",
                    "ns_raw": f"{ns:.3f}",
                }
            )
        dict_med = sorted(dict_ns)[REPEATS // 2]

        if kind == "baseline_get":
            print(f"  {name:34s} | dict+get={dict_med:6.1f} ns", flush=True)
            continue

        raw_ns, adj_ns = _bench_pure(kind, cls, values, base_ns)
        for rep, (r, a) in enumerate(zip(raw_ns, adj_ns), start=1):
            rows.append(
                {
                    "method": name,
                    "scenario": "pure_update",
                    "repeat": rep,
                    "ns_per_op": f"{a:.3f}",
                    "ns_raw": f"{r:.3f}",
                }
            )
        mem_bytes = _measure_memory(kind, cls)
        mem_rows.append({"method": name, "bytes_per_object": f"{mem_bytes:.2f}", "n_objects": N_MEM_OBJECTS})
        pure_med = sorted(adj_ns)[REPEATS // 2]
        print(
            f"  {name:34s} | pure={pure_med:6.1f} ns | dict+upd={dict_med:6.1f} ns | mem={mem_bytes:6.1f} B/obj",
            flush=True,
        )

    with open(MICRO_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["method", "scenario", "repeat", "ns_per_op", "ns_raw"])
        writer.writeheader()
        writer.writerows(rows)

    with open(MICRO_MEM_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["method", "bytes_per_object", "n_objects"])
        writer.writeheader()
        writer.writerows(mem_rows)

    print(f"\nSaved {MICRO_CSV} and {MICRO_MEM_CSV}", flush=True)


if __name__ == "__main__":
    main()
