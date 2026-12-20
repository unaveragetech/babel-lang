"""Install Babel's bundled Rust toolchain into ./toolchain (see babel_toolchain.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from babel_toolchain import main  # noqa: E402

raise SystemExit(main())
