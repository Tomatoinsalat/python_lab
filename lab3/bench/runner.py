from __future__ import annotations

import runpy
import sys
from pathlib import Path

import psutil


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] not in ("--script", "--module"):
        print(
            "Usage:\n"
            "  python runner.py --script <script.py> [args...]\n"
            "  python runner.py --module <module.name> [args...]",
            file=sys.stderr,
        )
        sys.exit(2)

    mode = sys.argv[1]
    target = sys.argv[2]
    target_args = sys.argv[3:]

    # Prevent runner's own directory (lab3/bench) from shadowing the 'bench' package
    runner_dir = str(Path(__file__).resolve().parent)
    sys.path = [p for p in sys.path if str(Path(p or ".").resolve()) != runner_dir]

    sys.argv = [target, *target_args]

    try:
        if mode == "--script":
            runpy.run_path(target, run_name="__main__")
        else:
            runpy.run_module(target, run_name="__main__", alter_sys=True)
    finally:
        me = psutil.Process()
        cpu = me.cpu_times()
        if sys.platform == "win32":
            peak = me.memory_info().peak_wset
        else:
            import resource

            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if sys.platform != "darwin":
                peak *= 1024
        print(f"{cpu.user:.6f} {cpu.system:.6f} {int(peak)}", file=sys.stderr)


if __name__ == "__main__":
    main()
