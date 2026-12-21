"""Every conformance case must match the reference interpreter on every target whose toolchain is installed."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import conformance  # noqa: E402

TOOLS = {"python": None, "js": "node", "ts": "tsc", "java": "javac", "rust": "rustc", "c": "gcc", "cpp": "g++"}
CASES = sorted([*conformance.CASE_DIR.glob("*.uni"), *conformance.CASE_DIR.glob("*.bbl")])


@pytest.mark.parametrize("target", [t for t, tool in TOOLS.items() if tool is None or shutil.which(tool)])
def test_target_matches_reference(target):
    from concurrent.futures import ThreadPoolExecutor

    def one(path):
        expected, error = conformance.reference(path)
        assert expected is not None, f"{path.stem}: reference failed: {error}"
        only = conformance.case_limits(path.read_text(encoding="utf-8"))
        return conformance.run_one(path, target, expected, only, False)

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(one, CASES))
    bad = [f"{r.case}: {r.code} {r.error or r.actual[:80]}" for r in results if r.code not in ("ok", "n/a")]
    assert not bad, "\n".join(bad)
