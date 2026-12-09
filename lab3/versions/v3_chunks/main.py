import logging
import os
import sys
from collections.abc import Callable

from stats import StationStats

CHUNK_BYTES = int(os.environ.get("CHUNK_MB", "8")) * 1024 * 1024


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
        print("Error: missing input file path.\nUsage: uv run lab2 <path_to_file>", file=sys.stderr)
        sys.exit(1)

    stations: dict[bytes, StationStats] = {}
    buckets: dict[bytes, list[float]] = {}
    appends: dict[bytes, Callable[[float], None]] = {}
    temp_map = build_temp_map()
    from_values = StationStats.from_values
    file_path = sys.argv[1]

    try:
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
            readlines = file.readlines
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
                    existing = stations.get(name)
                    if existing is None:
                        stations[name] = chunk_stats
                    else:
                        existing.merge(chunk_stats)
    except OSError as e:
        logging.error("Failed to open file '%s': %s", file_path, e)
        sys.exit(1)

    output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    sys.stdout.write("".join(output))


if __name__ == "__main__":
    main()
