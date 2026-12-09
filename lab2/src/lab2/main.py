import logging
import sys

from .stats import StationStats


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
    get_station = stations.get
    temp_map = build_temp_map()
    file_path = sys.argv[1]

    try:
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
            for line in file:
                name, degrees = line.split(b";")
                val = temp_map[degrees]

                st = get_station(name)
                if st is None:
                    stations[name] = StationStats(val)
                else:
                    st.update(val)
    except OSError as e:
        logging.error("Failed to open file '%s': %s", file_path, e)
        sys.exit(1)

    output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    sys.stdout.write("".join(output))


if __name__ == "__main__":
    main()
