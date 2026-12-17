import random
import sys


def station_name(index: int) -> str:
    return f"WeatherStation_{index:04d}"


def generate(rows: int, stations: int, seed: int = 42, out_path: str | None = None) -> None:
    if stations < 1 or stations > rows:
        raise ValueError(f"stations must be between 1 and {rows}, got {stations}")

    names = [station_name(i) for i in range(stations)]
    rng = random.Random(seed)
    batch_size = 100_000

    out = sys.stdout if out_path is None else open(out_path, "w", encoding="utf-8", newline="\n")
    try:
        written = 0
        while written < rows:
            size = min(batch_size, rows - written)
            lines = [
                f"{rng.choice(names)};{rng.uniform(-50.0, 50.0):.1f}\n"
                for _ in range(size)
            ]
            out.write("".join(lines))
            written += size
    finally:
        if out_path is not None:
            out.close()


def main() -> None:
    if len(sys.argv) != 4:
        print(
            "Usage: python data_gen.py <rows> <stations> <output.txt>",
            file=sys.stderr,
        )
        sys.exit(1)

    rows = int(sys.argv[1])
    stations = int(sys.argv[2])
    output = sys.argv[3]

    generate(rows, stations, out_path=output)
    print(f"Generated {rows} rows, {stations} stations -> {output}", file=sys.stderr)


if __name__ == "__main__":
    main()
