import logging
import os
import sys
import time

_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _root not in sys.path:
    sys.path.insert(0, _root)

from versions_stats.stats import StationStats

PHASE = os.environ.get("PHASE_TIMING") == "1"


def main() -> None:
    logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")

    if len(sys.argv) != 2:
        print("Invalid parameters.", file=sys.stderr)
        sys.exit(1)

    stations: dict[bytes, StationStats] = {}
    file_path = sys.argv[1]
    t_read = t_parse = t_agg = t_out = 0.0

    try:
        if not PHASE:
            with open(file_path, "rb") as file:
                for line in file:
                    name, degrees = line.split(b";")
                    val = float(degrees)

                    try:
                        stations[name].update(val)
                    except KeyError:
                        stations[name] = StationStats(val)
        else:
            chunk_bytes = 8 * 1024 * 1024
            to_float = float
            with open(file_path, "rb") as file:
                readlines = file.readlines
                while True:
                    t0 = time.perf_counter()
                    lines = readlines(chunk_bytes)
                    t1 = time.perf_counter()
                    t_read += t1 - t0
                    if not lines:
                        break

                    names = []
                    vals = []
                    append_name = names.append
                    append_val = vals.append
                    for line in lines:
                        name, degrees = line.split(b";")
                        append_name(name)
                        append_val(to_float(degrees))
                    t2 = time.perf_counter()
                    t_parse += t2 - t1

                    for name, val in zip(names, vals):
                        try:
                            stations[name].update(val)
                        except KeyError:
                            stations[name] = StationStats(val)
                    t_agg += time.perf_counter() - t2
    except OSError as e:
        logging.error("Failed to open file '%s': %s", file_path, e)
        sys.exit(1)

    t0 = time.perf_counter() if PHASE else 0.0
    for key in sorted(stations):
        print(f"{key.decode('utf-8')};{stations[key]}")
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
