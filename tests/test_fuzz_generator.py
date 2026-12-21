"""The fuzzer must actually generate functions and classes, and every
generated program must be valid, strict-clean and runnable."""
import importlib.util
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaInterpreter

_spec = importlib.util.spec_from_file_location("unilingua_fuzz", ROOT_DIR / "tools" / "fuzz.py")
fuzz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fuzz)


def test_generator_is_deterministic():
    assert fuzz.Program(42).source() == fuzz.Program(42).source()


def test_generator_covers_functions_and_classes():
    sources = [fuzz.Program(seed).source() for seed in range(60)]
    joined = "\n".join(sources)
    for shape in ("function f1(", "count_down(n - 1)", "function bump(ys: array[int]",
                  "function label(", "class Counter", "c2 = c1", "c2.inc(", "bump(xs,"):
        assert shape in joined, shape
    # most programs carry the new shapes, not just a token few
    assert sum("class Counter" in s for s in sources) >= 20
    assert sum("function f1(" in s for s in sources) >= 30


def test_generated_programs_are_strict_clean_and_run():
    interp = UnilinguaInterpreter()
    for seed in range(60):
        source = fuzz.Program(seed).source()
        assert interp.check(source, strict=True) == [], (seed, source)
        assert interp.run(source), seed  # prints something, never crashes


def test_generator_covers_edge_shapes():
    # 200 seeds: the edge-shape list grows each round, and every shape
    # must still actually be generated, not just listed.
    sources = [fuzz.Program(seed).source() for seed in range(200)]
    joined = "\n".join(sources)
    for shape in ("pair2(tick(1), tick(10))", "append 99 to grow",
                  "for each sv in snap", "9007199254740991", "2 ** exp_neg",
                  "[1, 2] + [3]",
                  # Round 6 shapes
                  "true == 1", "cross_i == cross_f", "bool_xs",
                  "[[edge_q]] == [[edge_q]]", "range_xs == [1, 2, 3]"):
        assert shape in joined, shape
