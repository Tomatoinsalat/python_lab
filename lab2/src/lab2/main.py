import sys

try:
    from .stats import StationStats
except ImportError:
    from stats import StationStats


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(1)

    stations: dict[bytes, StationStats] = {}
    file_path = sys.argv[1]

    try:
        with open(file_path, "rb") as file:
            for line in file:
                name, degrees = line.split(b";")
                val = float(degrees)

                try:
                    stations[name].update(val)
                except KeyError:
                    stations[name] = StationStats(val)
    except OSError:
        sys.exit(1)

    for key in sorted(stations):
        print(f"{key.decode('utf-8')};{stations[key]}")


if __name__ == "__main__":
    main()