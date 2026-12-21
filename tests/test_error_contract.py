"""Shared error contract: overflow, division by zero and out-of-bounds
indexing are errors on every target, never silently wrong values."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaError, UnilinguaInterpreter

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
    # Round 3: exact runtime powers overflow instead of approximating.
    "overflow_pow_runtime": "x = 2\nn = 63\nprint x ** n\n",
    "overflow_pow_negative_base": "x = 0 - 2\nn = 64\nprint x ** n\n",
    "overflow_abs_min": "x = -9223372036854775808\nprint abs(x)\n",
    # Positions, bounds and MEM arguments are whole numbers: a decimal is
    # an error everywhere, including an integral decimal like 1.0.
    "frac_index": "xs = [10, 20, 30]\nprint xs[1.5]\n",
    "frac_index_string": "s = \"abc\"\nprint s[1.5]\n",
    "integral_float_index": "xs = [10, 20, 30]\nprint xs[1.0]\n",
    "frac_index_assign": "xs = [10, 20, 30]\nxs[1.5] = 99\nprint xs\n",
    "frac_range_bound": "for i in 1.5 to 3\n    print i\n",
    "integral_float_range": "for i in 1.0 to 3\n    print i\n",
    "frac_range_step": "for i in RANGE 1 TO 5 STEP 0.5\n    print i\n",
    # Annotations are enforced, not advisory and not coercive.
    "annot_param": "function ident(x: int) -> int\n    return x\nprint ident(1.5)\n",
    "annot_var": "x: int = 1.5\nprint x\n",
    "annot_var_integral_float": "x: int = 1.0\nprint x\n",
    "annot_reassign": "x: int = 1\nx = 2.5\nprint x\n",
    "annot_return": "function f() -> int\n    return 1.5\nprint f()\n",
    "annot_string": "s: string = 5\nprint s\n",
    "annot_bool": "b: bool = 1\nprint b\n",
    "annot_array_elem": "xs: array[int] = [1, 2.5]\nprint xs\n",
    "annot_append": "xs: array[int] = [1, 2]\nappend 1.5 to xs\nprint xs\n",
    "annot_missing_return": "function f() -> int\n    print 1\nprint f()\n",
    # MEM positions, sizes and values are whole numbers.
    "mem_frac_get": "buf = MEM_NEW(4)\nMEM_SET(buf, 1, 29)\nprint MEM_GET(buf, 1.5)\n",
    "mem_frac_new": "buf = MEM_NEW(2.5)\nprint buf\n",
    "mem_frac_set_value": "buf = MEM_NEW(4)\nMEM_SET(buf, 1, 1.5)\nprint buf\n",
    "mem_negative_size": "buf = MEM_NEW(0 - 1)\nprint buf\n",
    # Round 4: a decimal number is refused where int is declared, in
    # every context, on every target (JS/TS carry a tagged number).
    "number_decimal_to_int": "n: number = 3.0\nx: int = n\nprint x\n",
    "number_decimal_param": "function f(v: int) -> int\n    return v\nn: number = 3.0\nprint f(n)\n",
    "number_decimal_append": "xs: array[int] = [1]\nn: number = 3.0\nappend n to xs\nprint xs\n",
    "number_decimal_index_store": "xs: array[int] = [1]\nn: number = 3.0\nxs[0] = n\nprint xs\n",
    "number_decimal_index": "xs = [10, 20]\nn: number = 1.0\nprint xs[n]\n",
    "number_decimal_range": "n: number = 3.0\nfor i in 1 to n\n    print i\n",
    "number_decimal_mem": "n: number = 3.0\nbuf = MEM_NEW(n)\nprint MEM_LEN(buf)\n",
    "number_decimal_return": "function f() -> int\n    n: number = 3.0\n    return n\nprint f()\n",
    "number_negative_pow_to_int": "n = 1 ** -1\nx: int = n\nprint x\n",
    "number_decimal_arith_to_int": "a: number = 1.5\nb = a + 2.5\nx: int = b\nprint x\n",
    # The element contract belongs to the list object: mutation through
    # any alias is enforced, never silently detached.
    "alias_append_violation": "xs: array[int] = [1, 2]\nys = xs\nappend 3.5 to ys\nprint xs\n",
    "alias_index_violation": "xs: array[int] = [1, 2]\nys = xs\nys[0] = 3.5\nprint xs\n",
    "alias_param_violation": "function poke(a)\n    append 3.5 to a\nxs: array[int] = [1, 2]\npoke(xs)\nprint xs\n",
    "alias_nested_violation": "xs: array[array[int]] = [[1, 2], [3]]\ninner = xs[0]\nappend 3.5 to inner\nprint xs\n",
    # Checked sum/min/max on every target.
    "sum_overflow": "xs = [9223372036854775807, 1]\nprint sum(xs)\n",
    "min_empty": "xs: array[int] = []\nprint min(xs)\n",
    # Round 5: nested element contract survives iteration; boundary
    # arithmetic overflows loudly on every target.
    "iter_nested_append_violation": "xs: array[array[int]] = [[1, 2]]\nfor each row in xs\n    append 3.5 to row\nprint xs\n",
    "iter_nested_store_violation": "xs: array[array[int]] = [[1, 2]]\nfor each row in xs\n    row[0] = 3.5\nprint xs\n",
    "overflow_sub_min": "x = -9223372036854775808\nprint x - 1\n",
    "overflow_mul_min_neg": "x = -9223372036854775808\nprint x * -1\n",
    "overflow_add_max": "x = 9223372036854775807\nprint x + x\n",
    # Round 6: booleans are a distinct type from numbers. Arithmetic and
    # ordering with a true/false value are errors on every target;
    # equality is false instead (conformance case 95).
    "bool_add": "print true + 1\n",
    "bool_sub": "print 1 - false\n",
    "bool_mul": "print true * 2\n",
    "bool_div": "print true / 2\n",
    "bool_mod": "print true % 2\n",
    "bool_pow": "print true ** 2\n",
    "bool_neg": "print -true\n",
    "bool_order_number": "print true < 2\n",
    "bool_order_bool": "print true > false\n",
    "bool_abs": "print abs(true)\n",
    "bool_sum": "print sum([true])\n",
    "bool_min": "print min([true, false])\n",
    "bool_max_variadic": "print max(true, 1)\n",
    "bool_add_assign": "x = true\nx += 1\nprint x\n",
    "not_number": "print NOT 1\n",
    "and_number": "print 1 AND true\n",
    "or_number": "print false OR 1\n",
    "condition_number": "x = 1\nif x\n    print 1\n",
    "in_scalar": "print 1 in 5\n",
    "range_step_zero": "step = 0\nprint RANGE 1 TO 3 STEP step\n",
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
    with pytest.raises(UnilinguaError):
        UnilinguaInterpreter().run(ERROR_PROGRAMS[name] + 'print "WRONG"\n')


@pytest.mark.parametrize("target", AVAILABLE)
@pytest.mark.parametrize("name", sorted(ERROR_PROGRAMS))
def test_target_rejects(name, target, tmp_path):
    prog = tmp_path / f"{name}.uni"
    prog.write_text(ERROR_PROGRAMS[name] + 'print "WRONG"\n', encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(prog), target],
        capture_output=True, text=True, timeout=120, cwd=tmp_path,
    )
    assert proc.returncode != 0, (name, target, proc.stdout, proc.stderr)
    assert "WRONG" not in proc.stdout, (name, target, proc.stdout)


def test_js_ts_reject_unsafe_integer_literal(tmp_path):
    # 2^53 + 1 cannot be represented exactly; JS/TS must refuse loudly
    # instead of printing the rounded neighbour.
    prog = tmp_path / "big.uni"
    prog.write_text("print 9007199254740993\n", encoding="utf-8")
    for target in ("js", "ts"):
        if not TARGET_TOOLS[target]:
            continue
        proc = subprocess.run(
            [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(prog), target],
            capture_output=True, text=True, timeout=120, cwd=tmp_path,
        )
        assert proc.returncode != 0, (target, proc.stdout)
        assert "9007199254740992" not in proc.stdout
    # The reference and 64-bit targets handle it exactly.
    assert UnilinguaInterpreter().run("print 9007199254740993\n") == ["9007199254740993"]
