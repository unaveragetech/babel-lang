"""Unilingua expression parser and evaluator.

Turns an expression such as

    CALL fib WITH n - 1 + CALL fib WITH n - 2
    LENGTH OF scores - 1
    RANGE 1 TO 10 STEP 2
    NEW Counter WITH 10
    x = 3 AND NOT done

into a small tree, and evaluates that tree directly. No text rewriting and no
Python eval. The tree is plain tuples so other tools (checkers, code
generators) can walk it:

    ("num", 3)            ("str", "hi")          ("bool", True)
    ("name", "x")         ("list", [e...])       ("dict", [(k, v)...])
    ("un", op, e)         ("bin", op, l, r)      ("and", l, r)   ("or", l, r)
    ("cmp", first, [(op, e)...])                 ("not", e)
    ("call", fn_expr, [e...])                    ("attr", e, "name")
    ("index", e, i)       ("slice", e, lo, hi)
    ("new", "Class", [e...])                     ("len", e)
    ("range", start, end, step)
    ("addr", "name")      ("deref", e)

Rules worth knowing:
  * `=` is equality; `!=`, `<`, `<=`, `>`, `>=`, `IN`, `NOT IN` also work.
  * `AND`, `OR`, `NOT` are the logical words. Keywords are case-insensitive.
  * `CALL f WITH a AND b`: AND separates arguments. A `+` followed by CALL ends
    the argument list, so `CALL f WITH n - 1 + CALL f WITH n - 2` is f(n-1) + f(n-2).
  * Inside brackets or parentheses everything is an ordinary expression.
  * `+` joins text when either side is text: "n=" + 1 + 2 is "n=12", 1 + 2 is 3.
"""

from __future__ import annotations

import ast
import math
import re
from typing import Any, Callable, Optional


class ExprError(Exception):
    """The expression is not valid Unilingua."""


class ExprNameError(ExprError):
    def __init__(self, name: str):
        super().__init__(name)
        self.name = name


_TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<num>\d+\.\d+(?:[eE][+-]?\d+)?|\d+(?:[eE][+-]?\d+)?)
  | (?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<name>[A-Za-z_]\w*)
  | (?P<op>\*\*|==|!=|<>|<=|>=|[-+*/%<>=()\[\]{},.:])
    """,
    re.VERBOSE,
)


def tokenize(text: str) -> list[tuple[str, Any]]:
    tokens: list[tuple[str, Any]] = []
    pos = 0
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise ExprError(f"unexpected character `{text[pos]}`")
        pos = m.end()
        kind = m.lastgroup
        if kind == "ws":
            continue
        value = m.group()
        if kind == "num":
            tokens.append(("num", float(value) if re.search(r"[.eE]", value) else int(value)))
        elif kind == "str":
            try:
                tokens.append(("str", ast.literal_eval(value)))
            except (ValueError, SyntaxError) as exc:
                raise ExprError(f"bad text literal {value}") from exc
        else:
            tokens.append((kind, value))
    tokens.append(("end", None))
    return tokens


_CMP_OPS = {"=": "==", "==": "==", "!=": "!=", "<>": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}


class _Parser:
    def __init__(self, tokens: list[tuple[str, Any]]):
        self.t = tokens
        self.i = 0

    # -- token helpers -----------------------------------------------------
    def peek(self, offset: int = 0) -> tuple[str, Any]:
        return self.t[min(self.i + offset, len(self.t) - 1)]

    def next(self) -> tuple[str, Any]:
        tok = self.t[self.i]
        if tok[0] != "end":
            self.i += 1
        return tok

    def is_op(self, value: str, offset: int = 0) -> bool:
        kind, v = self.peek(offset)
        return kind == "op" and v == value

    def is_word(self, word: str, offset: int = 0) -> bool:
        kind, v = self.peek(offset)
        return kind == "name" and v.upper() == word

    def expect_op(self, value: str) -> None:
        if not self.is_op(value):
            raise ExprError(f"expected `{value}` but found {self.describe()}")
        self.next()

    def expect_word(self, word: str) -> None:
        if not self.is_word(word):
            raise ExprError(f"expected {word} but found {self.describe()}")
        self.next()

    def describe(self) -> str:
        kind, v = self.peek()
        return "the end of the expression" if kind == "end" else f"`{v}`"

    # -- grammar -------------------------------------------------------------
    def parse(self) -> tuple:
        if self.peek()[0] == "end":
            raise ExprError("nothing to evaluate")
        node = self.or_expr(False)
        if self.peek()[0] != "end":
            raise ExprError(f"unexpected {self.describe()}")
        return node

    def or_expr(self, in_args: bool) -> tuple:
        node = self.and_expr(in_args)
        while self.is_word("OR"):
            self.next()
            node = ("or", node, self.and_expr(in_args))
        return node

    def and_expr(self, in_args: bool) -> tuple:
        node = self.not_expr(in_args)
        while self.is_word("AND"):
            # In an argument list, AND separates arguments unless a CALL follows.
            if in_args and not self.is_word("CALL", 1):
                break
            self.next()
            node = ("and", node, self.not_expr(in_args))
        return node

    def not_expr(self, in_args: bool) -> tuple:
        if self.is_word("NOT") and not self.is_word("IN", 1):
            self.next()
            return ("not", self.not_expr(in_args))
        return self.comparison(in_args)

    def comparison(self, in_args: bool) -> tuple:
        first = self.additive(in_args)
        rest: list[tuple[str, tuple]] = []
        while True:
            kind, v = self.peek()
            if kind == "op" and v in _CMP_OPS:
                self.next()
                rest.append((_CMP_OPS[v], self.additive(in_args)))
            elif self.is_word("IN"):
                self.next()
                rest.append(("in", self.additive(in_args)))
            elif self.is_word("NOT") and self.is_word("IN", 1):
                self.next()
                self.next()
                rest.append(("not in", self.additive(in_args)))
            else:
                break
        return ("cmp", first, rest) if rest else first

    def additive(self, in_args: bool) -> tuple:
        node = self.term()
        while True:
            kind, v = self.peek()
            if kind == "op" and v in "+-":
                if in_args and v == "+" and self.is_word("CALL", 1):
                    break  # `CALL f WITH x + CALL g ...`: the + belongs to the outer expression
                self.next()
                node = ("bin", v, node, self.term())
            else:
                break
        return node

    def term(self) -> tuple:
        node = self.unary()
        while True:
            kind, v = self.peek()
            if kind == "op" and v in ("*", "/", "%"):
                self.next()
                node = ("bin", v, node, self.unary())
            else:
                break
        return node

    def unary(self) -> tuple:
        kind, v = self.peek()
        if kind == "op" and v in ("-", "+"):
            self.next()
            return ("un", v, self.unary())
        return self.power()

    def power(self) -> tuple:
        base = self.postfix()
        if self.is_op("**"):
            self.next()
            return ("bin", "**", base, self.unary())
        return base

    def postfix(self) -> tuple:
        node = self.primary()
        while True:
            if self.is_op("("):
                self.next()
                node = ("call", node, self.arg_list(")"))
            elif self.is_op("["):
                self.next()
                node = self.subscript(node)
            elif self.is_op(".") and self.peek(1)[0] == "name":
                self.next()
                node = ("attr", node, self.next()[1])
            else:
                break
        return node

    def subscript(self, node: tuple) -> tuple:
        lo = None if self.is_op(":") else self.or_expr(False)
        if self.is_op(":"):
            self.next()
            hi = None if self.is_op("]") else self.or_expr(False)
            self.expect_op("]")
            return ("slice", node, lo, hi)
        self.expect_op("]")
        return ("index", node, lo)

    def arg_list(self, close: str) -> list[tuple]:
        args: list[tuple] = []
        if self.is_op(close):
            self.next()
            return args
        while True:
            args.append(self.or_expr(False))
            if self.is_op(","):
                self.next()
                continue
            self.expect_op(close)
            return args

    def with_args(self) -> list[tuple]:
        """Arguments after WITH: expressions separated by AND."""
        args = [self.or_expr(True)]
        while self.is_word("AND") and not self.is_word("CALL", 1):
            self.next()
            args.append(self.or_expr(True))
        return args

    def dotted_name(self) -> tuple:
        kind, v = self.next()
        if kind != "name":
            raise ExprError("expected a name after CALL")
        node: tuple = ("name", v)
        while self.is_op(".") and self.peek(1)[0] == "name":
            self.next()
            node = ("attr", node, self.next()[1])
        return node

    def primary(self) -> tuple:
        kind, v = self.peek()
        if kind == "num":
            self.next()
            return ("num", v)
        if kind == "str":
            self.next()
            return ("str", v)
        if kind == "op":
            if v == "(":
                self.next()
                node = self.or_expr(False)
                self.expect_op(")")
                return node
            if v == "[":
                self.next()
                return ("list", self.arg_list("]"))
            if v == "{":
                self.next()
                pairs: list[tuple[tuple, tuple]] = []
                if self.is_op("}"):
                    self.next()
                    return ("dict", pairs)
                while True:
                    key = self.or_expr(False)
                    self.expect_op(":")
                    pairs.append((key, self.or_expr(False)))
                    if self.is_op(","):
                        self.next()
                        continue
                    self.expect_op("}")
                    return ("dict", pairs)
            raise ExprError(f"unexpected `{v}`")
        if kind == "end":
            raise ExprError("the expression ends too soon")

        word = v.upper()
        if word in ("TRUE", "FALSE"):
            self.next()
            return ("bool", word == "TRUE")
        if word == "CALL" and self.peek(1)[0] == "name":
            self.next()
            target = self.dotted_name()
            args: list[tuple] = []
            if self.is_word("WITH"):
                self.next()
                args = self.with_args()
            return ("call", target, args)
        if word == "CALL":
            raise ExprError("CALL needs a function name, e.g. CALL greet WITH \"Ada\"")
        if word == "NEW" and self.peek(1)[0] == "name":
            self.next()
            cls = self.next()[1]
            args = []
            if self.is_word("WITH"):
                self.next()
                args = self.with_args()
            return ("new", cls, args)
        if word == "LENGTH" and self.is_word("OF", 1):
            self.next()
            self.next()
            return ("len", self.postfix())
        if word == "RANGE" and not self.is_op("(", 1):
            self.next()
            start = self.additive(False)
            self.expect_word("TO")
            end = self.additive(False)
            step: Optional[tuple] = None
            if self.is_word("STEP"):
                self.next()
                step = self.additive(False)
            return ("range", start, end, step)
        if word == "ADDRESS" and self.is_word("OF", 1):
            self.next()
            self.next()
            kind2, name = self.next()
            if kind2 != "name":
                raise ExprError("ADDRESS OF needs a variable name")
            return ("addr", name)
        if word == "DEREF":
            self.next()
            return ("deref", self.postfix())
        self.next()
        return ("name", v)


def parse_expression(text: str) -> tuple:
    """Parse Unilingua expression text into a tree. Raises ExprError."""
    return _Parser(tokenize(text)).parse()


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

class UnilinguaList(list):
    """A Unilingua list. When it carries a written element contract
    (`xs: array[int] = ...`), `_unilingua_elem` holds that element type and
    mutation through any alias is checked against it: the contract
    belongs to the object, not to the variable name (Round 3 R3-04).
    Untagged lists behave exactly like plain lists."""

    __slots__ = ("_unilingua_elem",)

    def __init__(self, values=(), elem=None):
        super().__init__(values)
        self._unilingua_elem = elem

    def __add__(self, other):
        if isinstance(other, list):
            return UnilinguaList(list(self) + list(other))
        return NotImplemented

    def __getitem__(self, index):
        result = super().__getitem__(index)
        if isinstance(index, slice):
            return UnilinguaList(result)
        return result


def show(value: Any) -> str:
    """How Unilingua prints a value: true/false, whole numbers without .0, [a, b] lists."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(show(v) for v in value) + "]"
    return str(value)


INT64_MIN = -(2 ** 63)
INT64_MAX = 2 ** 63 - 1


def check_int(value: Any) -> Any:
    """Whole numbers are signed 64-bit: overflow is an error, never a silent wrap."""
    if type(value) is int and not INT64_MIN <= value <= INT64_MAX:
        raise ExprError("whole number overflow: whole numbers must fit in signed 64 bits")
    return value


def check_number(value: Any) -> Any:
    """The shared error contract for arithmetic results (see docs/BLUE_PAPER.md).

    Whole numbers stay inside signed 64 bits; decimal results must be finite
    (no infinity, no NaN) so every target can agree on the answer.
    """
    if type(value) is int:
        return check_int(value)
    if type(value) is float and not math.isfinite(value):
        raise ExprError("number too large: decimal result is not finite")
    if isinstance(value, complex):
        raise ExprError("that power has no real-number answer")
    return value


def _require_numbers(left: Any, right: Any, op: str) -> None:
    """Booleans are a distinct type from numbers (Round 6 R5-05): true + 1
    is an error, never 2. Python's bool-is-int accident must not leak."""
    for value in (left, right):
        if isinstance(value, bool):
            raise ExprError(
                f"true/false is not a number: `{op}` needs numbers, not a true/false value")
        if type(value) not in (int, float):
            raise ExprError(f"`{op}` needs numbers on both sides")


def _add(left: Any, right: Any) -> Any:
    if isinstance(left, str) or isinstance(right, str):
        return show(left) + show(right)
    if isinstance(left, list) and isinstance(right, list):
        return UnilinguaList(list(left) + list(right))  # a new list; operands unchanged
    if isinstance(left, list) or isinstance(right, list):
        raise ExprError("a list can only be added to another list (or joined to text)")
    _require_numbers(left, right, "+")
    return check_number(left + right)


def _sub(left: Any, right: Any) -> Any:
    _require_numbers(left, right, "-")
    return check_number(left - right)


def _mul(left: Any, right: Any) -> Any:
    _require_numbers(left, right, "*")
    return check_number(left * right)


def _div(left: Any, right: Any) -> Any:
    _require_numbers(left, right, "/")
    if right == 0:
        raise ExprError("cannot divide by zero")
    return check_number(left / right)


def _mod(left: Any, right: Any) -> Any:
    _require_numbers(left, right, "%")
    if right == 0:
        raise ExprError("cannot divide by zero (remainder by zero)")
    return check_number(left % right)


def _pow(left: Any, right: Any) -> Any:
    """Exact checked integer power; float only for negative/float exponents.

    int ** int with a non-negative exponent is whole-number arithmetic and
    overflows loudly past signed 64 bits (2 ** 63 is an error, 3 ** 34 is
    exact). A negative integer exponent gives a decimal (2 ** -1 is 0.5).
    Binary exponentiation with a check after every multiply means a huge
    exponent overflows in at most 63 steps instead of building a huge int.
    """
    _require_numbers(left, right, "**")
    if type(left) is int and type(right) is int:
        if right < 0:
            if left == 0:
                raise ExprError("cannot divide by zero (zero to a negative power)")
            return check_number(float(left) ** right)
        if left == 0:
            return 1 if right == 0 else 0
        if left == 1:
            return 1
        if left == -1:
            return 1 if right % 2 == 0 else -1
        result, base, exp = 1, left, right
        while exp:
            if exp & 1:
                result = check_int(result * base)
            exp >>= 1
            if exp:
                base = check_int(base * base)
        return result
    if left == 0 and isinstance(right, (int, float)) and right < 0:
        raise ExprError("cannot divide by zero (zero to a negative power)")
    try:
        result = left ** right
    except OverflowError:
        raise ExprError("number too large: power result is not finite") from None
    except ZeroDivisionError:
        raise ExprError("cannot divide by zero (zero to a negative power)") from None
    return check_number(result)


def checked_abs(value: Any) -> Any:
    """abs() under the error contract: abs of the smallest whole number
    overflows, because its positive twin does not fit in signed 64 bits."""
    if isinstance(value, bool) or type(value) not in (int, float):
        raise ExprError("abs() takes one number, e.g. abs(0 - 5)")
    return check_number(abs(value))


def checked_sum(values: Any) -> Any:
    total: Any = 0
    for value in values:
        if isinstance(value, bool) or type(value) not in (int, float):
            raise ExprError("sum() takes one list of numbers, e.g. sum([1, 2, 3])")
        total = check_number(total + value)
    return total


def _checked_minmax(name: str, args: tuple) -> Any:
    values = list(args[0]) if len(args) == 1 and isinstance(args[0], list) else list(args)
    if not values:
        raise ExprError(f"{name}() of an empty list")
    for value in values:
        if isinstance(value, bool) or type(value) not in (int, float):
            raise ExprError(f"{name}() takes numbers, e.g. {name}([1, 2, 3]) or {name}(1, 2)")
    return min(values) if name == "min" else max(values)


def checked_min(*args: Any) -> Any:
    return _checked_minmax("min", args)


def checked_max(*args: Any) -> Any:
    return _checked_minmax("max", args)


def unilingua_eq(left: Any, right: Any) -> bool:
    """Unilingua equality (Round 6 R5-05): booleans are a distinct type from
    numbers, so true == 1 is false and 1 in [true] is false. Whole and
    decimal numbers compare by value (1 == 1.0). Lists compare element by
    element, recursively; class instances compare by identity."""
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if type(left) in (int, float) and type(right) in (int, float):
        return left == right
    if isinstance(left, str) or isinstance(right, str):
        return isinstance(left, str) and isinstance(right, str) and left == right
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(unilingua_eq(a, b) for a, b in zip(left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        if len(left) != len(right):
            return False
        unmatched = list(right.items())
        for key, value in left.items():
            for i, (other_key, other_value) in enumerate(unmatched):
                if unilingua_eq(key, other_key) and unilingua_eq(value, other_value):
                    del unmatched[i]
                    break
            else:
                return False
        return True
    return left is right


def unilingua_contains(item: Any, seq: Any) -> bool:
    if isinstance(seq, str):
        return isinstance(item, str) and item in seq
    if isinstance(seq, list):
        return any(unilingua_eq(item, element) for element in seq)
    if isinstance(seq, dict):
        return any(unilingua_eq(item, key) for key in seq)
    raise ExprError("IN needs a list or text on its right side")


def unilingua_order(op: str, left: Any, right: Any) -> bool:
    """Ordering is defined for two numbers or two texts. Booleans have no
    ordering: true < 2 and true > false are errors, not 1 < 2."""
    numeric = type(left) in (int, float) and type(right) in (int, float)
    textual = isinstance(left, str) and isinstance(right, str)
    if not (numeric or textual):
        raise ExprError(
            f"`{op}` compares two numbers or two texts; "
            "true/false has no ordering and is not a number")
    return {"<": left < right, "<=": left <= right,
            ">": left > right, ">=": left >= right}[op]


_BIN: dict[str, Callable[[Any, Any], Any]] = {
    "+": _add,
    "-": _sub,
    "*": _mul,
    "/": _div,
    "%": _mod,
    "**": _pow,
}

_CMP: dict[str, Callable[[Any, Any], bool]] = {
    "==": unilingua_eq,
    "!=": lambda a, b: not unilingua_eq(a, b),
    "<": lambda a, b: unilingua_order("<", a, b),
    "<=": lambda a, b: unilingua_order("<=", a, b),
    ">": lambda a, b: unilingua_order(">", a, b),
    ">=": lambda a, b: unilingua_order(">=", a, b),
    "in": unilingua_contains,
    "not in": lambda a, b: not unilingua_contains(a, b),
}


class Context:
    """What the evaluator needs from its host. The interpreter subclasses this."""

    def resolve(self, name: str) -> Any:  # raise ExprNameError if unknown
        raise ExprNameError(name)

    def new(self, class_name: str, args: list[Any]) -> Any:
        raise ExprError(f"unknown class `{class_name}`")

    def pointer(self, name: str) -> Any:
        raise ExprError("pointers are not available here")

    def is_pointer(self, value: Any) -> bool:
        return False

    def check_attr(self, name: str) -> None:
        """Host hook: refuse attribute names (the IDE blocks format-string escapes)."""


def range_values(node: tuple, ctx: Context) -> range:
    """The lazy sequence behind a RANGE node, both ends included.

    Used directly by a counted for loop so the loop never materializes;
    RANGE in value position wraps this in a UnilinguaList instead.
    """
    start = evaluate(node[1], ctx)
    end = evaluate(node[2], ctx)
    step = evaluate(node[3], ctx) if node[3] is not None else 1
    for bound in (start, end, step):
        if type(bound) is not int:
            raise ExprError("RANGE bounds must be whole numbers")
    if step == 0:
        raise ExprError("RANGE step cannot be 0")
    return range(start, end + (1 if step > 0 else -1), step)


def evaluate(node: tuple, ctx: Context) -> Any:
    kind = node[0]
    if kind == "num":
        return check_number(node[1])
    if kind in ("str", "bool"):
        return node[1]
    if kind == "name":
        return ctx.resolve(node[1])
    if kind == "bin":
        return _BIN[node[1]](evaluate(node[2], ctx), evaluate(node[3], ctx))
    if kind == "un":
        # -9223372036854775808 is a valid whole number even though the bare
        # literal 9223372036854775808 is one past the top of the range.
        if node[1] == "-" and node[2][0] == "num" and node[2][1] == 2 ** 63:
            return INT64_MIN
        value = evaluate(node[2], ctx)
        if isinstance(value, bool) or type(value) not in (int, float):
            raise ExprError("true/false is not a number: a sign needs a number")
        return check_number(-value if node[1] == "-" else +value)
    if kind == "and":
        left = evaluate(node[1], ctx)
        if not isinstance(left, bool):
            raise ExprError("AND needs true/false on both sides")
        if not left:
            return False
        right = evaluate(node[2], ctx)
        if not isinstance(right, bool):
            raise ExprError("AND needs true/false on both sides")
        return right
    if kind == "or":
        left = evaluate(node[1], ctx)
        if not isinstance(left, bool):
            raise ExprError("OR needs true/false on both sides")
        if left:
            return True
        right = evaluate(node[2], ctx)
        if not isinstance(right, bool):
            raise ExprError("OR needs true/false on both sides")
        return right
    if kind == "not":
        value = evaluate(node[1], ctx)
        if not isinstance(value, bool):
            raise ExprError("NOT needs a true/false value")
        return not value
    if kind == "cmp":
        left = evaluate(node[1], ctx)
        for op, rhs_node in node[2]:
            right = evaluate(rhs_node, ctx)
            if not _CMP[op](left, right):
                return False
            left = right
        return True
    if kind == "call":
        fn = evaluate(node[1], ctx)
        if not callable(fn):
            raise ExprError(f"`{describe(node[1])}` is not something you can CALL")
        return fn(*[evaluate(a, ctx) for a in node[2]])
    if kind == "attr":
        base = evaluate(node[1], ctx)
        if node[2].startswith("_"):
            raise ExprError(f"`{node[2]}` is private and cannot be used")
        ctx.check_attr(node[2])
        try:
            return getattr(base, node[2])
        except AttributeError:
            raise ExprError(f"`{describe(node[1])}` has no `{node[2]}`") from None
    if kind == "index":
        base = evaluate(node[1], ctx)
        index = evaluate(node[2], ctx)
        if isinstance(base, (list, str, tuple)) and type(index) is not int:
            raise ExprError("a list position must be a whole number")
        try:
            return base[index]
        except IndexError:
            raise ExprError(f"position {index} is out of range") from None
    if kind == "slice":
        lo = evaluate(node[2], ctx) if node[2] is not None else None
        hi = evaluate(node[3], ctx) if node[3] is not None else None
        return evaluate(node[1], ctx)[lo:hi]
    if kind == "list":
        return UnilinguaList(evaluate(e, ctx) for e in node[1])
    if kind == "dict":
        return {evaluate(k, ctx): evaluate(v, ctx) for k, v in node[1]}
    if kind == "new":
        return ctx.new(node[1], [evaluate(a, ctx) for a in node[2]])
    if kind == "len":
        return len(evaluate(node[1], ctx))
    if kind == "range":
        # RANGE as a value materializes an ordinary list (Round 6 R5-06):
        # RANGE 1 TO 3 == [1, 2, 3], and the result can be appended to,
        # aliased and mutated like any list. A counted for loop over RANGE
        # stays lazy in the interpreter (see range_values), so a long
        # counted loop does not build a giant list.
        return UnilinguaList(range_values(node, ctx))
    if kind == "addr":
        return ctx.pointer(node[1])
    if kind == "deref":
        pointer = evaluate(node[1], ctx)
        if not ctx.is_pointer(pointer):
            raise ExprError("DEREF needs a pointer made with ADDRESS OF")
        return pointer.get()
    raise ExprError(f"cannot evaluate {kind}")


def describe(node: tuple) -> str:
    if node[0] == "name":
        return node[1]
    if node[0] == "attr":
        return f"{describe(node[1])}.{node[2]}"
    return "that"


def walk(node: Any):
    """Yield every expression node, parents first. Handy for checkers."""
    if isinstance(node, tuple) and node and isinstance(node[0], str) and node[0] in _NODE_KINDS:
        yield node
        for child in node[1:]:
            yield from walk(child)
    elif isinstance(node, (tuple, list)):
        for child in node:
            yield from walk(child)


_NODE_KINDS = {
    "num", "str", "bool", "name", "list", "dict", "un", "bin", "and", "or", "not", "cmp", "call",
    "attr", "index", "slice", "new", "len", "range", "addr", "deref",
}
