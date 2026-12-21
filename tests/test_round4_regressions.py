"""Round 4 regressions: number identity, object element contract,
widening copies, checked sum, and O(1) Python typed-array validation."""
import io
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaInterpreter
from lang_rules.rules_factory import TargetLang


def run_generated_python(source: str) -> tuple[str, float]:
    code = UnilinguaInterpreter(TargetLang.PYTHON).compile(source)
    out = io.StringIO()
    start = time.monotonic()
    with redirect_stdout(out):
        exec(compile(code, "<generated>", "exec"), {})
    return out.getvalue().strip(), time.monotonic() - start


def test_python_typed_array_validation_is_not_quadratic():
    # Expert Round 3: 500 calls passing a 16k array[int] took 2.8s in
    # generated Python (O(n) revalidation per call) vs 19ms in Round 2.
    # The validated contract now travels on the list object, so repeat
    # validation is O(1). Generous bound: catches quadratic, not machine.
    source = (
        "function first(xs: array[int]) -> int\n"
        "    return xs[0]\n"
        "big: array[int] = RANGE 1 TO 16000\n"
        "total = 0\n"
        "for k in 1 to 500\n"
        "    total = total + first(big)\n"
        "print total\n"
    )
    out, elapsed = run_generated_python(source)
    assert out == "500"
    assert elapsed < 2.0, f"generated Python took {elapsed:.2f}s (O(n) revalidation?)"


def test_python_db_like_workload():
    # Rows scanned through a typed function many times, plus checked
    # sum/min/max over the whole table.
    source = (
        "function row_sum(row: array[int]) -> int\n"
        "    return sum(row)\n"
        "table: array[array[int]] = []\n"
        "for r in 1 to 200\n"
        "    row: array[int] = []\n"
        "    for c in 1 to 50\n"
        "        append (r * c) % 97 to row\n"
        "    append row to table\n"
        "total = 0\n"
        "for pass_no in 1 to 20\n"
        "    for each row in table\n"
        "        total = total + row_sum(row)\n"
        "print total % 100000\n"
        "print min(table[0])\n"
        "print max(table[199])\n"
    )
    expected = UnilinguaInterpreter().run(source)
    out, elapsed = run_generated_python(source)
    assert out.splitlines() == expected
    assert elapsed < 5.0, f"DB-like workload took {elapsed:.2f}s"


def test_js_plain_numbers_pay_no_tagging_cost():
    # Plain int/float programs must not emit the tagged-number machinery.
    source = (
        "x: int = 3\n"
        "y: float = 1.5\n"
        "xs: array[int] = [1, 2]\n"
        "print x + xs[0]\n"
        "print y * 2.0\n"
    )
    for lang in (TargetLang.JAVASCRIPT, TargetLang.TYPESCRIPT):
        generated = UnilinguaInterpreter(lang).compile(source)
        assert "_UnilinguaNumber" not in generated
        assert "_unilingua_num" not in generated
    # A number-typed program does carry the discriminator.
    generated = UnilinguaInterpreter(TargetLang.JAVASCRIPT).compile(
        "n: number = 3.0\nprint n\n")
    assert "_unilingua_d" in generated


def test_object_element_contract_and_widening_copy():
    # Mutation through an alias is enforced; widening copies.
    import pytest
    from unilingua_interpreter import UnilinguaError
    with pytest.raises(UnilinguaError):
        UnilinguaInterpreter().run(
            "xs: array[int] = [1, 2]\nys = xs\nappend 3.5 to ys\nprint xs\n")
    out = UnilinguaInterpreter().run(
        "xs: array[int] = [1, 2]\n"
        "ys: array[float] = xs\n"
        "ys[0] = 2.5\n"
        "print xs\n"
        "print ys\n")
    assert out == ["[1, 2]", "[2.5, 2]"]
