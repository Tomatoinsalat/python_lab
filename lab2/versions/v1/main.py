import sys

from stats import StationStats


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(1)

    stations: dict[bytes, StationStats] = {}
    get_station = stations.get
    file_path = sys.argv[1]
    to_float = float

    try:
        with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
            for line in file:
                name, degrees = line.split(b";")
                val = to_float(degrees)

                st = get_station(name)
                if st is None:
                    stations[name] = StationStats(val)
                else:
                    st.update(val)
    except OSError:
        sys.exit(1)

    output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    sys.stdout.write("".join(output))


if __name__ == "__main__":
    main()
