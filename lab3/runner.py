import runpy
import sys
from pathlib import Path

import psutil

script, *args = sys.argv[1:]
script_dir = str(Path(script).resolve().parent)
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)
sys.argv = [script, *args]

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
        peak *= 1 if sys.platform == "darwin" else 1024
    print(f"{cpu.user:.6f} {cpu.system:.6f} {peak}", file=sys.stderr)
