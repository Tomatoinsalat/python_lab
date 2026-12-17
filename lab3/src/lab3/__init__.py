import os
import sys

_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _root not in sys.path:
    sys.path.insert(0, _root)

from versions.v4_chunks.main import main as _v4_main


def main() -> None:
    _v4_main()


if __name__ == "__main__":
    main()
