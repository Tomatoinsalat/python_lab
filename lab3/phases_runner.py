import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHUNK_BYTES = 8 * 1024 * 1024


def build_temp_map() -> dict[bytes, float]:
    temp_map: dict[bytes, float] = {b"-0.0\n": 0.0, b"-0.0": 0.0}
    for t in range(-999, 1000):
        val = t / 10
        key = f"{val:.1f}".encode("ascii")
        temp_map[key + b"\n"] = val
        temp_map[key] = val
    return temp_map


def run_streaming(version: str, file_path: str) -> tuple[float, float, float, float]:
    if version == "v1_class":
        sys.path.insert(0, str(BASE_DIR / "versions/v1_class"))
    elif version == "v2_slots":
        sys.path.insert(0, str(BASE_DIR / "versions/v2_slots"))

    if version in ("v1_class", "v2_slots"):
        from stats import StationStats

    stations: dict = {}
    read_s = parse_s = agg_s = 0.0
    buf = 4 * 1024 * 1024 if version == "v2_slots" else -1
    to_float = float

    with open(file_path, "rb", buffering=buf) as file:
        readlines = file.readlines
        while True:
            t0 = time.perf_counter()
            lines = readlines(CHUNK_BYTES)
            t1 = time.perf_counter()
            read_s += t1 - t0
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
            parse_s += t2 - t1

            if version == "v0_lab1":
                for name, val in zip(names, vals):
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
            elif version == "v1_class":
                for name, val in zip(names, vals):
                    try:
                        stations[name].update(val)
                    except KeyError:
                        stations[name] = StationStats(val)
            else:
                get_station = stations.get
                for name, val in zip(names, vals):
                    st = get_station(name)
                    if st is None:
                        stations[name] = StationStats(val)
                    else:
                        st.update(val)
            t3 = time.perf_counter()
            agg_s += t3 - t2

    t4 = time.perf_counter()
    if version == "v0_lab1":
        lines_out = []
        for key in sorted(stations):
            data = stations[key]
            mean = ((data[1] / data[3] * 10 + 0.5) // 1) / 10
            if mean == 0:
                mean = 0.0
            lines_out.append(f"{key.decode('utf-8')};{data[0]:.1f};{mean:.1f};{data[2]:.1f}\n")
        sys.stdout.write("".join(lines_out))
    elif version == "v1_class":
        for key in sorted(stations):
            print(f"{key.decode('utf-8')};{stations[key]}")
    else:
        output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
        sys.stdout.write("".join(output))
    output_s = time.perf_counter() - t4
    return read_s, parse_s, agg_s, output_s


def run_v3(file_path: str) -> tuple[float, float, float, float]:
    sys.path.insert(0, str(BASE_DIR / "versions/v3_chunks"))
    from stats import StationStats

    stations: dict[bytes, StationStats] = {}
    buckets: dict[bytes, list[float]] = {}
    appends: dict = {}
    temp_map = build_temp_map()
    from_values = StationStats.from_values
    read_s = parse_s = agg_s = 0.0

    with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
        readlines = file.readlines
        while True:
            t0 = time.perf_counter()
            lines = readlines(CHUNK_BYTES)
            t1 = time.perf_counter()
            read_s += t1 - t0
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
            t2 = time.perf_counter()
            parse_s += t2 - t1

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
            t3 = time.perf_counter()
            agg_s += t3 - t2

    t4 = time.perf_counter()
    output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    sys.stdout.write("".join(output))
    output_s = time.perf_counter() - t4
    return read_s, parse_s, agg_s, output_s


def main() -> None:
    version, file_path = sys.argv[1], sys.argv[2]
    if version == "v3_chunks":
        r, p, a, o = run_v3(file_path)
    else:
        r, p, a, o = run_streaming(version, file_path)
    print(f"{r:.6f} {p:.6f} {a:.6f} {o:.6f}", file=sys.stderr)


if __name__ == "__main__":
    main()
