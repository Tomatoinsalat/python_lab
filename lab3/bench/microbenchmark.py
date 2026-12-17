import csv
import os
import sys
import timeit
from dataclasses import dataclass

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)

from versions_stats.stats import StationStats as StatsPlain
from versions_stats.stats_slots import StationStats as StatsSlots


def dict_update(stats, value):
    st = stats.get("station")
    if st is None:
        stats["station"] = [value, value, value, 1]
    else:
        if value < st[0]:
            st[0] = value
        if value > st[2]:
            st[2] = value
        st[1] += value
        st[3] += 1


@dataclass
class DataClassStats:
    _min: float = 0.0
    _max: float = 0.0
    _sum: float = 0.0
    _count: int = 1

    def update(self, value: float) -> None:
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value
        self._sum += value
        self._count += 1


def bench_update(cls_or_fn, n: int = 1_000_000) -> float:
    values = [10.0, -5.0, 20.0, 0.0, 30.0, -10.0, 5.0, 15.0, 25.0, -3.0] * (n // 10 + 1)
    values = values[:n]

    if cls_or_fn is dict:
        stats = {}
        for v in values:
            dict_update(stats, v)
    else:
        s = cls_or_fn(15.0)
        for v in values:
            s.update(v)

    def run():
        if cls_or_fn is dict:
            stats = {}
            for v in values:
                dict_update(stats, v)
        else:
            s = cls_or_fn(15.0)
            for v in values:
                s.update(v)

    run()
    times = timeit.repeat(run, repeat=7, number=1)
    return min(times) / n * 1e9


def main() -> None:
    print("Microbenchmark: StationStats update() (ns per call)")
    print("=" * 60)

    methods = [
        ("dict (plain list, v1-dict)", dict),
        ("StationStats (no __slots__, v2-class)", StatsPlain),
        ("StationStats (__slots__, v3-slots)", StatsSlots),
        ("dataclass", DataClassStats),
    ]

    results = []
    for name, cls in methods:
        ns = bench_update(cls)
        results.append((name, ns))
        print(f"{name:45s} {ns:8.2f} ns/call")

    print()
    baseline = results[0][1]
    for name, ns in results[1:]:
        diff = ns - baseline
        pct = 100 * diff / baseline
        print(f"vs dict baseline: {name:40s} {diff:+.2f} ns/call ({pct:+.2f}%)")

    results_dir = os.path.join(LAB3_ROOT, "bench", "results")
    os.makedirs(results_dir, exist_ok=True)
    out_path = os.path.join(results_dir, "microbenchmark.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method", "ns_per_call"])
        for name, ns in results:
            writer.writerow([name, round(ns, 2)])
    print(f"\nResults -> {out_path}")


if __name__ == "__main__":
    main()
