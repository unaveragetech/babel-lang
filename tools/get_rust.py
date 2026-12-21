"""Kept for compatibility: same as `python setup_unilingua.py rust`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from unilingua_toolchain import main  # noqa: E402

raise SystemExit(main(["rust"]))
