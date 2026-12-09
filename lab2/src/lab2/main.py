import logging
import sys

from .stats import StationStats


def main() -> None:
    logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")

    if len(sys.argv) != 2:
        print("Error: missing input file path.\nUsage: uv run lab2 <path_to_file>", file=sys.stderr)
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
    except OSError as e:
        logging.error("Failed to open file '%s': %s", file_path, e)
        sys.exit(1)

    for key in sorted(stations):
        print(f"{key.decode('utf-8')};{stations[key]}")


if __name__ == "__main__":
    main()
