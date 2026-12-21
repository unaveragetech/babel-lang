"""Round 6 regressions: RANGE extremes, C++ bool arrays, Rust nested class
equality, C cross-numeric equality, bool/number distinctness, RANGE
materialization, and the documented loop-variable reuse limit."""
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaInterpreter
from lang_rules.rules_factory import TargetLang


def compile_to(lang, source):
    return UnilinguaInterpreter(lang).compile(source)


def test_c_cpp_range_never_negates_step():
    # R5-01: (unsigned long long) -step is UB when step is INT64_MIN.
    source = "lo = -9223372036854775808\nxs = RANGE 0 TO lo STEP lo\nprint xs\n"
    for lang in (TargetLang.C, TargetLang.CPP):
        code = compile_to(lang, source)
        assert "(unsigned long long) -step" not in code, lang
        assert "0ULL - (unsigned long long) step" in code, lang


def test_cpp_bool_membership_normalizes_proxy():
    # R5-02: vector<bool> elements are proxies; deduction must see bool.
    source = "xs: array[bool] = [true, false]\nprint true in xs\nprint xs\n"
    code = compile_to(TargetLang.CPP, source)
    assert "_unilingua_eq(T(e), x)" in code
    assert "_unilingua_text(T((*v)[i]))" in code


def test_rust_nested_class_equality_uses_identity_helpers():
    # R5-03: [[a]] == [a]-style comparisons need generated helpers, since
    # Rc<RefCell<P>> has no PartialEq.
    source = (
        "class P\n"
        "    function init(self, x: int)\n"
        "        self.x = x\n"
        "a = NEW P WITH 1\n"
        "print [[a]] == [[a]]\n"
        "print [a] in [[a]]\n"
    )
    code = compile_to(TargetLang.RUST, source)
    assert "_unilingua_eq_list_list_obj_P" in code
    assert "_unilingua_has_list_list_obj_P" in code
    assert "Rc::ptr_eq" in code


def test_c_cross_numeric_equality_uses_common_type_helper():
    # R5-04: array[int] == array[float] compares as array[number].
    source = (
        "xs: array[int] = [1, 2]\n"
        "ys: array[float] = [1.0, 2.0]\n"
        "print xs == ys\n"
        "print ys == xs\n"
    )
    code = compile_to(TargetLang.C, source)
    assert "List_number_eq" in code
    assert "List_int_eq" not in code
    assert "List_double_eq" not in code


def test_range_materializes_an_ordinary_list():
    # R5-06: RANGE as a value is a list, not a range object.
    out = UnilinguaInterpreter().run(
        "xs = RANGE 1 TO 3\nprint xs == [1, 2, 3]\nappend 4 to xs\nprint xs\n")
    assert out == ["true", "[1, 2, 3, 4]"]


def test_bool_is_not_a_number_in_reference():
    # R5-05: equality is false; arithmetic/ordering are errors.
    out = UnilinguaInterpreter().run("print true == 1\nprint 1 in [true]\n")
    assert out == ["false", "false"]
    for source in ("print true + 1\n", "print true < 2\n", "print true > false\n"):
        with pytest.raises(Exception):
            UnilinguaInterpreter().run(source)


def test_loop_variable_reassign_then_widen_is_documented_limit():
    # Expert extension of the loop-reuse limit: reassigning a declared-row
    # loop variable to a fresh list and then widening it is accepted by
    # the interpreter/Python (the new list carries no contract) and
    # rejected on compiled targets (one variable, one type). Documented
    # in the support matrix; this test pins both sides so neither drifts.
    source = (
        "xs: array[array[int]] = [[1, 2]]\n"
        "for each row in xs\n"
        "    row = [9]\n"
        "    append 3.5 to row\n"
        "    print row\n"
        "print xs\n"
    )
    assert UnilinguaInterpreter().run(source) == ["[9, 3.5]", "[[1, 2]]"]
    code = compile_to(TargetLang.JAVASCRIPT, source)
    assert "_unilingua_bad" in code  # the widening append is a loud error
