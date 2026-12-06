import sys


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(1)

    stations = {}
    file_path = sys.argv[1]

    try:
        with open(file_path, 'rb') as file:
            for line in file:
                name, degrees = line.split(b';')
                degrees = float(degrees)

                try:
                    data = stations[name]
                    if degrees < data[0]:
                        data[0] = degrees
                    elif degrees > data[2]:
                        data[2] = degrees
                    data[1] += degrees
                    data[3] += 1
                except KeyError:
                    stations[name] = [degrees, degrees, degrees, 1]
    except OSError:
        sys.exit(1)

    for key in sorted(stations):
        data = stations[key]
        mean = ((data[1] / data[3] * 10 + 0.5) // 1) / 10
        if mean == 0:
            mean = 0.0
        print(f"{key.decode('utf-8')};{data[0]:.1f};{mean:.1f};{data[2]:.1f}")


if __name__ == "__main__":
    main()