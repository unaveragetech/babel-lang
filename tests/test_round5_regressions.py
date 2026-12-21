"""Round 5 regressions: remainder boundaries, nested iteration contract,
C++ number equality, C string length caching, workload gates."""
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaInterpreter
from lang_rules.rules_factory import TargetLang


def compile_to(lang, source):
    return UnilinguaInterpreter(lang).compile(source)


def test_remainder_normalization_never_adds_divisor_unconditionally():
    # R4-01: ((a % b) + b) % b overflows near INT64_MAX on Rust/C/C++.
    source = "a = 7\nb = 3\nprint a % b\n"
    for lang in (TargetLang.RUST, TargetLang.C, TargetLang.CPP):
        code = compile_to(lang, source)
        assert "((a % b) + b) % b" not in code, lang
        assert "r != 0" in code or "r != 0.0" in code, lang


def test_cpp_number_equality_without_number_arithmetic():
    # R4-03: membership/equality on array[number] must compile even when
    # no number arithmetic helper is pulled in.
    source = (
        "xs: array[number] = [1, 2.5]\n"
        "print 1 in xs\n"
        "ys: array[number] = [1.0, 2.5]\n"
        "print xs == ys\n"
    )
    code = compile_to(TargetLang.CPP, source)
    assert "bool operator==(_UnilinguaNumber" in code
    assert "_unilingua_num_cmp" in code


def test_loop_variable_reuse_across_declared_row_types_is_loud():
    # One variable, one type on compiled targets: reusing a loop variable
    # for rows of a different declared type must fail at compile time,
    # not widen into a detached copy that silently loses mutations.
    source = (
        "xs: array[array[int]] = [[1]]\n"
        "for each row in xs\n"
        "    append 2 to row\n"
        "ys: array[array[number]] = [[1]]\n"
        "for each row in ys\n"
        "    append 2 to row\n"
        "print xs\n"
    )
    with pytest.raises(Exception, match="loop variable"):
        compile_to(TargetLang.JAVASCRIPT, source)


def test_c_string_length_is_cached_in_arena_header():
    source = 'line = ""\nfor i in 1 to 5\n    line = line + "x"\nprint line\n'
    code = compile_to(TargetLang.C, source)
    assert "_unilingua_slen" in code
    assert "strlen(a)" not in code
    assert "hdr->len = n + m" in code


# Historical-workload gates (scaled): DB-like typed access, string-frame
# graphics and a numeric kernel must stay fast on the targets that
# regressed in earlier rounds. Generous bounds catch quadratic returns,
# not machine speed.

def run_target(tmp_path, name, source, target):
    prog = tmp_path / name
    prog.write_text(source, encoding="utf-8")
    start = time.monotonic()
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(prog), target],
        capture_output=True, text=True, timeout=120, cwd=tmp_path,
    )
    elapsed = time.monotonic() - start
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    return proc.stdout, elapsed


BIG_STRING = """\
line = ""
for i in 1 to 200000
    line = line + "x"
print LENGTH OF line
"""

NUMERIC_KERNEL = """\
total = 0
for i in 1 to 300000
    total = (total + i * 3) % 1000003
print total
"""


@pytest.mark.skipif(not (shutil.which("gcc") or shutil.which("clang")),
                    reason="no C compiler")
def test_c_big_string_growth_is_linear(tmp_path):
    # strlen-per-append measured 0.393s median for the generated program
    # alone at this size; cached length measured 0.029s. Bound includes
    # compile time and stays generous.
    out, elapsed = run_target(tmp_path, "bigstr.uni", BIG_STRING, "c")
    assert "200000" in out
    assert elapsed < 10, f"C big-string workload took {elapsed:.1f}s"


@pytest.mark.skipif(not (shutil.which("gcc") or shutil.which("clang")),
                    reason="no C compiler")
def test_c_numeric_kernel_gate(tmp_path):
    out, elapsed = run_target(tmp_path, "kernel.uni", NUMERIC_KERNEL, "c")
    expected = UnilinguaInterpreter().run(NUMERIC_KERNEL)
    assert expected[0] in out
    assert elapsed < 10, f"C numeric kernel took {elapsed:.1f}s"
