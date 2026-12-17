import os
import subprocess
import sys
import tempfile

VERSIONS = [
    ("v1-dict", "versions/v1_dict/main.py"),
    ("v2-class", "versions/v2_class/main.py"),
    ("v3-slots", "versions/v3_slots/main.py"),
    ("v4-chunks", "versions/v4_chunks/main.py"),
]

TEST_INPUT = b"""StationA;10.5
StationB;-5.2
StationA;20.3
StationC;0.0
StationB;15.7
StationA;-3.1
"""

EXPECTED_OUTPUT = (
    "StationA;-3.1;9.2;20.3\n"
    "StationB;-5.2;5.3;15.7\n"
    "StationC;0.0;0.0;0.0\n"
)


def main() -> None:
    lab3_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    with tempfile.NamedTemporaryFile(mode="wb", suffix=".txt", delete=False) as f:
        f.write(TEST_INPUT)
        tmp_path = f.name

    try:
        all_ok = True
        env = {**os.environ, "PYTHONPATH": lab3_root}
        for name, rel_path in VERSIONS:
            script = os.path.join(lab3_root, rel_path)
            result = subprocess.run(
                [sys.executable, script, tmp_path],
                capture_output=True,
                text=True,
                timeout=30,
                env=env,
            )
            if result.returncode != 0:
                print(f"FAIL {name}: exit code {result.returncode}")
                if result.stderr.strip():
                    print(f"  stderr: {result.stderr.strip()}")
                all_ok = False
                continue
            if result.stdout == EXPECTED_OUTPUT:
                print(f"PASS {name}")
            else:
                print(f"FAIL {name}: output mismatch")
                print(f"  expected: {EXPECTED_OUTPUT!r}")
                print(f"  got:      {result.stdout!r}")
                all_ok = False
    finally:
        os.unlink(tmp_path)

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
