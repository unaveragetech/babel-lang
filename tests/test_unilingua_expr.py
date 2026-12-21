import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from unilingua_expr import Context, ExprError, ExprNameError, evaluate, parse_expression, walk


class Ctx(Context):
    def __init__(self, **names):
        self.names = names

    def resolve(self, name):
        if name in self.names:
            return self.names[name]
        raise ExprNameError(name)


def run(text, **names):
    return evaluate(parse_expression(text), Ctx(**names))


class ExpressionParserTests(unittest.TestCase):
    def test_arithmetic_precedence(self):
        self.assertEqual(run("2 + 3 * 4"), 14)
        self.assertEqual(run("(2 + 3) * 4"), 20)
        self.assertEqual(run("-2 ** 2"), -4)
        self.assertEqual(run("10 % 4 + 7 / 2"), 5.5)

    def test_equals_sign_is_equality(self):
        self.assertTrue(run("x = 3", x=3))
        self.assertTrue(run("x != 4", x=3))
        self.assertTrue(run("1 < x <= 3", x=3))

    def test_logic_words_are_case_insensitive(self):
        self.assertTrue(run("x > 1 and not (x > 5) or false", x=3))
        self.assertTrue(run("2 IN [1, 2]"))
        self.assertTrue(run("3 not in [1, 2]"))

    def test_text_plus_joins_but_numbers_add(self):
        self.assertEqual(run('"n=" + 1 + 2'), "n=12")
        self.assertEqual(run("1 + 2"), 3)
        self.assertEqual(run('"it\'s " + "fine"'), "it's fine")
        self.assertEqual(run('"a // b"'), "a // b")

    def test_call_with_and_nested_calls(self):
        calls = []

        def fib(n):
            calls.append(n)
            return n if n <= 1 else fib(n - 1) + fib(n - 2)

        self.assertEqual(run("CALL fib WITH 10", fib=fib), 55)
        self.assertEqual(run("CALL fib WITH 5 - 1 + CALL fib WITH 5 - 2", fib=fib), 3 + 2)

    def test_call_args_separated_by_and(self):
        self.assertEqual(run("CALL add WITH 2 AND 3", add=lambda a, b: a + b), 5)
        self.assertEqual(run("CALL add WITH 1 + 1 AND 3 * 2", add=lambda a, b: a + b), 8)
        self.assertEqual(run("CALL zero", zero=lambda: 0), 0)
        self.assertEqual(run("add(2, 3) + 1", add=lambda a, b: a + b), 6)

    def test_length_range_index_slice(self):
        self.assertEqual(run("LENGTH OF xs - 1", xs=[1, 2, 3]), 2)
        self.assertEqual(list(run("RANGE 1 TO 5")), [1, 2, 3, 4, 5])
        self.assertEqual(list(run("RANGE 5 TO 1 STEP -2")), [5, 3, 1])
        self.assertEqual(run("xs[1] + xs[LENGTH OF xs - 1]", xs=[1, 2, 3]), 5)
        self.assertEqual(run("xs[1:3]", xs=[1, 2, 3, 4]), [2, 3])
        self.assertEqual(run("d['a']", d={"a": 9}), 9)

    def test_attributes_and_methods(self):
        class Box:
            size = 4

            def grow(self, n):
                return self.size + n

        self.assertEqual(run("b.grow(2) + b.size", b=Box()), 10)
        self.assertEqual(run("CALL b.grow WITH 1", b=Box()), 5)
        with self.assertRaises(ExprError):
            run("b.__class__", b=Box())

    def test_walk_finds_every_name(self):
        tree = parse_expression("CALL f WITH a + 1 AND {k: b}")
        names = sorted(n[1] for n in walk(tree) if n[0] == "name")
        self.assertEqual(names, ["a", "b", "f", "k"])

    def test_clear_errors(self):
        for bad in ("1 +", "(1", "[1, 2", "x y", "CALL", "1 @ 2", ""):
            with self.assertRaises(ExprError, msg=bad):
                parse_expression(bad)
        with self.assertRaises(ExprNameError):
            run("nope + 1")


if __name__ == "__main__":
    unittest.main()
