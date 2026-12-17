import runpy
import sys

import psutil


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python runner.py <script.py> [script_args...]", file=sys.stderr)
        sys.exit(1)

    script = sys.argv[1]
    script_args = sys.argv[2:]

    sys.argv = [script, *script_args]

    try:
        runpy.run_path(script, run_name="__main__")
    finally:
        me = psutil.Process()
        cpu = me.cpu_times()
        if sys.platform == "win32":
            peak = me.memory_info().peak_wset
        else:
            import resource

            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if sys.platform == "darwin":
                pass
            else:
                peak *= 1024
        print(cpu.user, cpu.system, peak, file=sys.stderr)


if __name__ == "__main__":
    main()
