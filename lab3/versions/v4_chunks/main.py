import logging
import os
import sys
import time
from collections.abc import Callable

_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _root not in sys.path:
    sys.path.insert(0, _root)

from versions_stats.stats_slots import StationStats

PHASE = os.environ.get("PHASE_TIMING") == "1"
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", str(8 << 20)))


def build_temp_map() -> dict[bytes, float]:
    temp_map: dict[bytes, float] = {b"-0.0\n": 0.0, b"-0.0": 0.0}
    for t in range(-999, 1000):
        val = t / 10
        key = f"{val:.1f}".encode("ascii")
        temp_map[key + b"\n"] = val
        temp_map[key] = val
    return temp_map


def main() -> None:
    logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")

    if len(sys.argv) != 2:
        print("Invalid parameters.", file=sys.stderr)
        sys.exit(1)

    stations: dict[bytes, StationStats] = {}
    buckets: dict[bytes, list[float]] = {}
    appends: dict[bytes, Callable[[float], None]] = {}
    temp_map = build_temp_map()
    from_values = StationStats.from_values
    file_path = sys.argv[1]
    t_read = t_parse = t_agg = t_out = 0.0

    try:
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
            readlines = file.readlines
            while True:
                t0 = time.perf_counter() if PHASE else 0.0
                lines = readlines(CHUNK_SIZE)
                if PHASE:
                    t1 = time.perf_counter()
                    t_read += t1 - t0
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
                if PHASE:
                    t2 = time.perf_counter()
                    t_parse += t2 - t1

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
                if PHASE:
                    t_agg += time.perf_counter() - t2
    except OSError as e:
        logging.error("Failed to open file '%s': %s", file_path, e)
        sys.exit(1)

    t0 = time.perf_counter() if PHASE else 0.0
    output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    sys.stdout.write("".join(output))
    if PHASE:
        t_out = time.perf_counter() - t0
        wall = t_read + t_parse + t_agg + t_out
        print(
            f"phase_read={t_read:.6f} phase_parse={t_parse:.6f} "
            f"phase_agg={t_agg:.6f} phase_out={t_out:.6f} wall={wall:.6f}",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
