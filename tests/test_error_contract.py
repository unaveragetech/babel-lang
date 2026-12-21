"""Shared error contract: overflow, division by zero and out-of-bounds
indexing are errors on every target, never silently wrong values."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from babel_interpreter import BabelError, BabelInterpreter

ERROR_PROGRAMS = {
    "overflow_add": "x = 9223372036854775807\nprint x + 1\n",
    "overflow_mul": "x = 9223372036854775807\nprint x * 2\n",
    "overflow_neg": "x = -9223372036854775808\nprint -x\n",
    "overflow_pow": "print 2 ** 63\n",
    "div_zero": "print 1 / 0\n",
    "div_zero_float": "print 1.0 / 0\n",
    "mod_zero": "print 5 % 0\n",
    "oob_literal": "xs = [1, 2]\nprint xs[7]\n",
    "oob_variable": "xs = [1, 2]\ni = 5\nprint xs[i]\n",
    "oob_negative": "xs = [1, 2]\nprint xs[0 - 3]\n",
}

TARGET_TOOLS = {
    "python": sys.executable,
    "js": shutil.which("node"),
    "ts": shutil.which("tsc"),
    "java": shutil.which("javac"),
    "rust": shutil.which("rustc") or (str(ROOT_DIR / "toolchain/cargo/bin/rustc")
                                      if (ROOT_DIR / "toolchain/cargo/bin/rustc").exists() else None),
    "c": shutil.which("gcc") or shutil.which("clang"),
    "cpp": shutil.which("g++") or shutil.which("clang++"),
}
AVAILABLE = [t for t, tool in TARGET_TOOLS.items() if tool]


@pytest.mark.parametrize("name", sorted(ERROR_PROGRAMS))
def test_reference_rejects(name):
    with pytest.raises(BabelError):
        BabelInterpreter().run(ERROR_PROGRAMS[name] + 'print "WRONG"\n')


@pytest.mark.parametrize("target", AVAILABLE)
@pytest.mark.parametrize("name", sorted(ERROR_PROGRAMS))
def test_target_rejects(name, target, tmp_path):
    prog = tmp_path / f"{name}.bbl"
    prog.write_text(ERROR_PROGRAMS[name] + 'print "WRONG"\n', encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "babel_interpreter.py"), str(prog), target],
        capture_output=True, text=True, timeout=120, cwd=tmp_path,
    )
    assert proc.returncode != 0, (name, target, proc.stdout, proc.stderr)
    assert "WRONG" not in proc.stdout, (name, target, proc.stdout)


def test_js_ts_reject_unsafe_integer_literal(tmp_path):
    # 2^53 + 1 cannot be represented exactly; JS/TS must refuse loudly
    # instead of printing the rounded neighbour.
    prog = tmp_path / "big.bbl"
    prog.write_text("print 9007199254740993\n", encoding="utf-8")
    for target in ("js", "ts"):
        if not TARGET_TOOLS[target]:
            continue
        proc = subprocess.run(
            [sys.executable, str(ROOT_DIR / "babel_interpreter.py"), str(prog), target],
            capture_output=True, text=True, timeout=120, cwd=tmp_path,
        )
        assert proc.returncode != 0, (target, proc.stdout)
        assert "9007199254740992" not in proc.stdout
    # The reference and 64-bit targets handle it exactly.
    assert BabelInterpreter().run("print 9007199254740993\n") == ["9007199254740993"]
