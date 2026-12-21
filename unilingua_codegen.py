"""Typed code generation for Unilingua.

One shared walker (`Emitter`) turns the statements and the expression trees of a
program into code; each target only says how its own language spells things.
Types come from unilingua_typer, so nothing here guesses from text.

Targets live in: unilingua_codegen.py (JavaScript, TypeScript), unilingua_codegen_c.py
(Java, C++, C) and unilingua_codegen_rust.py (Rust).

Every target prints the same way: true/false, whole numbers without `.0`,
lists as [1, 2], and `%` takes the sign of the divisor.
"""

from __future__ import annotations

import re
from typing import Any

from unilingua_typer import BOOL, FLOAT, INT, NUMBER, STRING, VOID, FuncInfo, Typer, TypeProblem, analyze, finalize, tree


class CodegenError(Exception):
    pass


def is_list(t: Any) -> bool:
    return isinstance(t, tuple) and t[0] == "list"


def is_obj(t: Any) -> bool:
    return isinstance(t, tuple) and t[0] == "obj"


class Emitter:
    ext = "txt"
    reserved: set[str] = set()
    self_name = "self"
    # C and C++ leave argument/operand evaluation order unspecified, so those
    # targets sequence side-effecting subexpressions into temporaries in
    # Unilingua (left-to-right) order. Other targets specify left-to-right.
    sequencing = False

    def __init__(self, program: Any):
        try:
            self.ty: Typer = analyze(program)
        except TypeProblem as exc:
            raise CodegenError(str(exc)) from exc
        self.program = program
        self.scope: FuncInfo = self.ty.main
        self.out: list[str] = []
        self.level = 0
        self.prelude: list[str] = []   # temp declarations for the next statement line

    # -- output helpers -----------------------------------------------------
    def w(self, text: str = "") -> None:
        if text and self.prelude:
            pending, self.prelude = self.prelude, []
            for line in pending:
                self.out.append("    " * self.level + line)
        self.out.append(("    " * self.level + text) if text else "")

    def declare_temp(self, t: Any) -> str:
        """A fresh temporary, declared just before the current statement."""
        name = self.tmp("s")
        self.prelude.append(self.temp_decl(name, t))
        return name

    def temp_decl(self, name: str, t: Any) -> str:
        return f"let {name};"  # JavaScript; typed targets override

    @staticmethod
    def has_call(node: Any) -> bool:
        if isinstance(node, tuple):
            if node and node[0] in ("call", "new"):
                return True
            return any(Emitter.has_call(c) for c in node[1:])
        if isinstance(node, list):
            return any(Emitter.has_call(c) for c in node)
        return False

    def sequenced(self, items: list, build) -> str:
        """Evaluate `items` [(node, dst_type_or_None)] left to right, then build(codes).

        On sequencing targets, if any item can have a side effect, every item
        is first assigned to a temporary inside a comma expression, so the
        order Unilingua promises is the order that happens.
        """
        codes = [self.val(node, dst) if dst is not None else self.expr(node) for node, dst in items]
        return self.sequenced_codes(items, codes, build)

    def sequenced_codes(self, items: list, codes: list, build) -> str:
        if not self.sequencing or len(items) < 2 or not any(self.has_call(n) for n, _ in items):
            return build(codes)
        temps, assigns = [], []
        for (node, dst), code in zip(items, codes):
            t = dst if dst is not None else self.tt(node)
            if t == VOID:
                temps.append(code)
                assigns.append(code)
            else:
                name = self.declare_temp(t)
                temps.append(name)
                assigns.append(f"{name} = {code}")
        return "(" + ", ".join(assigns + [build(temps)]) + ")"

    def name(self, ident: str) -> str:
        return f"_unilingua_{ident}" if ident in self.reserved else ident

    def tt(self, node: tuple) -> Any:
        try:
            return finalize(self.ty.type_of(node, self.scope))
        except TypeProblem as exc:
            raise CodegenError(str(exc)) from exc

    def top_level(self) -> list[Any]:
        return [s for s in self.program.body if type(s).__name__ not in ("FunctionDef", "ClassDef")]

    def has_text(self, token: str) -> bool:
        return any(token in line for line in self.out)

    _tmp_count = 0

    def tmp(self, prefix: str) -> str:
        self._tmp_count += 1
        return f"_{prefix}{self._tmp_count}"

    def gate(self, helpers: dict[str, list[str]], body: str) -> list[str]:
        """The helper definitions (in declared order) that the program text actually uses.

        A block is pulled in when the program (or an already-pulled block)
        mentions the block's key or a helper name the block defines, so
        multi-function blocks (the NUMBER operations) are found by
        whichever of their functions the program calls. Names a block
        merely references do not pull it in: that cascade once dragged
        every list builtin into programs that only mentioned _unilingua_die.
        """
        def defined(lines: list[str]) -> set[str]:
            names: set[str] = set()
            for line in lines:
                names.update(re.findall(
                    r"^\s*(?:static\s+|public\s+)*(?:fn|function)\s+(_unilingua_\w+|MEM_\w+)\s*[(<]", line))
                names.update(re.findall(
                    r"^\s*(?:static\s+|public\s+|template\s*<[^>]*>\s*)?[\w:<>,*& ]+?\b(_unilingua_\w+|MEM_\w+)\s*\([^;]*\{", line))
                names.update(re.findall(r"#define\s+(UNILINGUA_\w+)", line))
                names.update(re.findall(r"\b(?:struct|class|interface|trait)\s+(_Unilingua\w+|Show|At)\b", line))
                names.update(re.findall(r"\btypedef\s+struct\s*\{[^}]*\}\s*(_Unilingua\w+)", line))
            return names
        aliases = {name: {name} | defined(lines) for name, lines in helpers.items()}
        needed: list[str] = []
        changed = True
        while changed:
            changed = False
            text = body + "\n" + "\n".join(line for n in needed for line in helpers[n])
            mentioned = set(re.findall(r"\b(?:_unilingua_\w+|MEM_\w+|UNILINGUA_\w+)\b", text))
            for name in helpers:
                if name in needed:
                    continue
                if name in text and re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", text) \
                        or aliases[name] & mentioned:
                    needed.append(name)
                    changed = True
        return [line for name in helpers if name in needed for line in helpers[name]]

    # -- statements (shared) --------------------------------------------------
    def block(self, body: list[Any]) -> None:
        for stmt in body:
            getattr(self, "s_" + type(stmt).__name__)(stmt)

    def s_CommentStmt(self, s: Any) -> None:
        self.w(self.comment(s.text))

    def s_DocStmt(self, s: Any) -> None:
        self.w(self.comment(s.text))

    def comment(self, text: str) -> str:
        return "// " + text.replace("\n", " ")

    def s_BreakStmt(self, s: Any) -> None:
        self.w("break;")

    def s_ContinueStmt(self, s: Any) -> None:
        self.w("continue;")

    def s_ReturnStmt(self, s: Any) -> None:
        if s.expr and self.scope.ret == VOID:
            self.w(f"{self.expr(tree(s.expr))};")
            self.w("return;")
        elif s.expr:
            self.w(f"return {self.val(tree(s.expr), self.scope.ret)};")
        else:
            self.w("return;")

    def s_IfStmt(self, s: Any) -> None:
        conds = [self.cond(br.condition) if br.condition else None for br in s.branches]
        for i, br in enumerate(s.branches):
            if i == 0:
                self.w(f"if ({conds[i] or 'true'}) {{")
            elif br.condition is None:
                self.w("} else {")
            else:
                self.w(f"}} else if ({conds[i]}) {{")
            self.level += 1
            self.block(br.body)
            self.level -= 1
        self.w("}")

    def s_WhileStmt(self, s: Any) -> None:
        self.w(f"while ({self.cond(s.condition)}) {{")
        self.level += 1
        self.block(s.body)
        self.level -= 1
        self.w("}")

    def cond(self, text: str) -> str:
        node = tree(text)
        if self.tt(node) != BOOL:
            raise CodegenError("a condition must be true/false, not a number or text")
        return self.expr(node)

    def s_CallStmt(self, s: Any) -> None:
        if "." in s.name:
            target: tuple = ("name", s.name.split(".")[0])
            for part in s.name.split(".")[1:]:
                target = ("attr", target, part)
        else:
            target = ("name", s.name)
        self.w(self.expr_stmt(("call", target, [tree(a) for a in s.args])) + ";")

    def expr_stmt(self, node: tuple) -> str:
        return self.expr(node)

    def s_SetDerefStmt(self, s: Any) -> None:
        raise CodegenError("pointers only work when running or compiling to Python")

    def s_ImportStmt(self, s: Any) -> None:
        raise CodegenError("IMPORT only works when running or compiling to Python")

    # for loops: a literal step becomes a plain counting loop
    def range_parts(self, node: tuple):
        if node[0] != "range":
            return None
        step = node[3]
        if step is None:
            return node[1], node[2], 1
        if step[0] == "num" and isinstance(step[1], int) and step[1] != 0:
            return node[1], node[2], step[1]
        if step[0] == "un" and step[1] == "-" and step[2][0] == "num" and isinstance(step[2][1], int) and step[2][1] != 0:
            return node[1], node[2], -step[2][1]
        return None

    # -- expressions (shared dispatcher) -----------------------------------------
    def expr(self, node: tuple) -> str:
        return getattr(self, "x_" + node[0])(node)

    def x_num(self, n: tuple) -> str:
        return repr(n[1])

    def x_bool(self, n: tuple) -> str:
        return "true" if n[1] else "false"

    def x_str(self, n: tuple) -> str:
        return self.str_lit(n[1])

    def str_lit(self, value: str) -> str:
        out = ['"']
        for ch in value:
            if ch == "\\":
                out.append("\\\\")
            elif ch == '"':
                out.append('\\"')
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\t":
                out.append("\\t")
            elif ch == "\r":
                out.append("\\r")
            else:
                out.append(ch)
        out.append('"')
        return "".join(out)

    def x_name(self, n: tuple) -> str:
        if n[1] in ("self", "this"):
            return self.self_name
        return self.name(n[1])

    def x_un(self, n: tuple) -> str:
        if self.tt(n[2]) not in (INT, FLOAT, NUMBER):
            raise CodegenError("true/false is not a number: a sign needs a number")
        if n[1] == "-" and n[2][0] == "num" and n[2][1] == 2 ** 63:
            return self.int64_min()
        if n[1] == "-" and self.tt(n[2]) == INT:
            return self.neg_int(self.expr(n[2]))
        if n[1] == "-" and self.tt(n[2]) == NUMBER:
            return self.num_neg(self.expr(n[2]))
        return f"({n[1]}{self.expr(n[2])})"

    def int64_min(self) -> str:
        return "(-9223372036854775807 - 1)"

    def neg_int(self, a: str) -> str:
        return f"(-{a})"

    def x_not(self, n: tuple) -> str:
        if self.tt(n[1]) != BOOL:
            raise CodegenError("NOT needs a true/false value")
        return f"(!{self.expr(n[1])})"

    def x_and(self, n: tuple) -> str:
        if self.tt(n[1]) != BOOL or self.tt(n[2]) != BOOL:
            raise CodegenError("AND needs true/false on both sides")
        return f"({self.expr(n[1])} && {self.expr(n[2])})"

    def x_or(self, n: tuple) -> str:
        if self.tt(n[1]) != BOOL or self.tt(n[2]) != BOOL:
            raise CodegenError("OR needs true/false on both sides")
        return f"({self.expr(n[1])} || {self.expr(n[2])})"

    def x_cmp(self, n: tuple) -> str:
        if len(n[2]) == 1:
            op, right = n[2][0]
            return self.compare(op, n[1], right)
        # Chained comparison: each middle value is worked out once, and a
        # later operand is only worked out if the earlier comparisons held.
        # Temporaries are declared before the statement; the assignments sit
        # inside the && chain so short-circuiting still applies.
        operands = [n[1]] + [right for _, right in n[2]]
        temps = [self.declare_temp(self.tt(o)) for o in operands]
        parts = []
        left_code = f"({temps[0]} = {self.expr(operands[0])})"
        for i, (op, right) in enumerate(n[2]):
            right_code = f"({temps[i + 1]} = {self.expr(right)})"
            parts.append(self.compare_codes(op, operands[i], left_code, right, right_code))
            left_code = temps[i + 1]
        return "(" + " && ".join(parts) + ")"

    @staticmethod
    def _common_type(a: Any, b: Any) -> Any:
        """The type two values are compared as, or None when they can never
        be equal (bool vs number, text vs number, list vs scalar...).
        Numeric types meet at `number`, so [1, 2] == [1.0, 2.0] compares
        element by element without converting through a lossy or
        erroring intermediate (Round 6 R5-04)."""
        if a == b:
            return a
        if a in (INT, FLOAT, NUMBER) and b in (INT, FLOAT, NUMBER):
            return NUMBER
        if is_list(a) and is_list(b):
            elem = Emitter._common_type(a[1], b[1])
            return ("list", elem) if elem is not None else None
        return None

    def false_after(self, a: str, b: str) -> str:
        """`false`, after working out both operands (JS/C/C++ comma)."""
        return f"({a}, {b}, false)"

    def eq_code(self, lt: Any, a: str, rt: Any, b: str) -> str:
        return f"({a} {self.cmp_op('==')} {b})"

    def compare_codes(self, op: str, left: tuple, a: str, right: tuple, b: str) -> str:
        lt, rt = self.tt(left), self.tt(right)
        if op in ("in", "not in"):
            if rt == STRING:
                code = self.str_contains(b, a) if lt == STRING else self.false_after(a, b)
                return code if op == "in" else f"(!{code})"
            if not is_list(rt):
                raise CodegenError("IN needs a list or text on its right side")
            common = self._common_type(lt, rt[1])
            if common is None:
                # 1 in [true] is false: booleans are not numbers, and an
                # item of the wrong kind is simply not a member.
                code = self.false_after(a, b)
            else:
                seq_type = ("list", common)
                seq = self.coerce(b, rt, seq_type)
                item = self.coerce(a, lt, common)
                code = self.contains(seq, seq_type, item)
            return code if op == "in" else f"(!{code})"
        if op in ("==", "!="):
            common = self._common_type(lt, rt)
            if common is None:
                # true == 1 is false on every target, never a compile
                # error and never Python's bool-is-int accident.
                code = self.false_after(a, b)
            elif is_list(common):
                code = self.list_eq_codes(left, self.coerce(a, lt, common),
                                          self.coerce(b, rt, common), common)
            elif common == NUMBER:
                code = self.num_compare("==", a, lt, b, rt)
            else:
                code = self.eq_code(lt, a, rt, b)
            return code if op == "==" else f"(!{code})"
        # Ordering: two numbers or two texts. Booleans have no ordering.
        if lt in (INT, FLOAT, NUMBER) and rt in (INT, FLOAT, NUMBER):
            if NUMBER in (lt, rt):
                return self.num_compare(op, a, lt, b, rt)
            return self.order_code(op, lt, a, rt, b)
        if lt == STRING and rt == STRING:
            return self.order_code(op, lt, a, rt, b)
        raise CodegenError(
            f"`{op}` compares two numbers or two texts; "
            "true/false has no ordering and is not a number")

    def order_code(self, op: str, lt: Any, a: str, rt: Any, b: str) -> str:
        return f"({a} {self.cmp_op(op)} {b})"

    def list_eq_codes(self, left: tuple, a: str, b: str, eq_type: Any = None) -> str:
        return f"_unilingua_eq({a}, {b})"

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        # The left operand is worked out before the right one, on every target.
        return self.sequenced([(left, None), (right, None)],
                              lambda c: self.compare_codes(op, left, c[0], right, c[1]))

    def cmp_op(self, op: str) -> str:
        return op

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        raise CodegenError("IN is not supported on this target")

    def str_contains(self, text: str, part: str) -> str:
        return f"{text}.includes({part})"

    def list_eq(self, left: tuple, right: tuple) -> str:
        return self.sequenced([(left, None), (right, None)],
                              lambda c: self.list_eq_codes(left, c[0], c[1]))

    def x_bin(self, n: tuple) -> str:
        op, l, r = n[1], n[2], n[3]
        lt, rt = self.tt(l), self.tt(r)
        if op == "+" and (lt == STRING or rt == STRING):
            return self.sequenced([(l, None), (r, None)],
                                  lambda c: self.concat([(c[0], lt), (c[1], rt)]))
        if op == "+" and (is_list(lt) or is_list(rt)):
            if not (is_list(lt) and is_list(rt)):
                raise CodegenError("a list can only be added to another list (or joined to text)")
            return self.sequenced([(l, None), (r, None)],
                                  lambda c: self.list_concat(c[0], c[1], lt))
        if lt not in (INT, FLOAT, NUMBER) or rt not in (INT, FLOAT, NUMBER):
            # true + 1 is an error, never 2 (booleans are not numbers);
            # text/list/object arithmetic other than the joins above too.
            raise CodegenError(
                f"true/false is not a number: `{op}` needs numbers on both sides"
                if BOOL in (lt, rt) else f"`{op}` needs numbers on both sides")
        def build(c: list) -> str:
            a, b = c
            # A runtime whole-number exponent makes the result a `number`:
            # exact whole when the exponent is non-negative, decimal when
            # it is negative. Never a float approximation of a whole power.
            if NUMBER in (lt, rt) or self.tt(n) == NUMBER \
                    or (op == "**" and lt == INT and rt == INT):
                return self.num_bin(op, a, lt, b, rt)
            if op == "/":
                return self.div(a, lt, b, rt)
            if op == "%":
                return self.mod(a, lt, b, rt)
            if op == "**":
                return self.power(a, lt, b, rt)
            return self.arith(op, a, lt, b, rt)
        return self.sequenced([(l, None), (r, None)], build)

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        raise CodegenError("list concatenation is not supported on this target")

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"({a} {op} {b})"

    def x_list(self, n: tuple) -> str:
        raise NotImplementedError

    # -- the annotation contract, as code ------------------------------------
    # A written annotation is enforced, not advisory and not coercive.
    # coerce() is called at every assignment, argument, return, append and
    # index store, so an incompatible value becomes a runtime error on
    # every target instead of a silent conversion. The one widening is a
    # whole number where a decimal (or a `number`) is declared.
    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst is None or src is None or src == dst:
            return code
        if dst == NUMBER and src == INT:
            return self.num_from_int(code)
        if dst == NUMBER and src == FLOAT:
            return self.num_from_float(code)
        if dst == INT and src == NUMBER:
            return self.num_to_int(code)
        if dst == FLOAT and src == NUMBER:
            return self.num_to_float(code)
        if dst == FLOAT and src == INT:
            return self.int_to_float(code)
        if is_list(dst) and is_list(src):
            return self.list_coerce(code, src, dst)
        return self.bad_value(code, dst, self._bad_msg(src, dst))

    @staticmethod
    def _type_label(t: Any) -> str:
        if is_list(t):
            return f"array[{Emitter._type_label(t[1])}]"
        if is_obj(t):
            return t[1]
        return str(t)

    def _bad_msg(self, src: Any, dst: Any) -> str:
        return (f"type error: expected {self._type_label(dst)} "
                f"but got {self._type_label(src)} (annotations are enforced, not converted)")

    def list_coerce(self, code: str, src: Any, dst: Any) -> str:
        # Element types differ (array[int] where array[float] is declared):
        # dynamic targets check/convert elementwise; typed targets override.
        return code

    def int_to_float(self, code: str) -> str:
        return code

    def bad_value(self, code: str, dst: Any, msg: str) -> str:
        return f"_unilingua_bad({code}, {self.str_lit(msg)})"

    # NUMBER hooks; defaults are the dynamic (JS) spelling.
    def num_from_int(self, code: str) -> str:
        return code

    def num_from_float(self, code: str) -> str:
        return code

    def num_to_int(self, code: str) -> str:
        return f"_unilingua_require_int({code})"

    def num_to_float(self, code: str) -> str:
        return code

    def num_bin(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        name = {"+": "_unilingua_nadd", "-": "_unilingua_nsub", "*": "_unilingua_nmul",
                "/": "_unilingua_div", "%": "_unilingua_nmod", "**": "_unilingua_npow"}[op]
        return f"{name}({a}, {b})"

    def num_compare(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"({a} {self.cmp_op(op)} {b})"

    def num_neg(self, a: str) -> str:
        return f"_unilingua_nneg({a})"

    def num_abs(self, a: str) -> str:
        return f"_unilingua_nabs({a})"

    def num_minmax(self, fname: str, codes: list, types: list) -> str:
        return f"_unilingua_n{fname}({', '.join(codes)})"

    def val(self, node: tuple, dst: Any) -> str:
        """The value of `node` where a `dst` is expected (an empty [] takes the target's list type)."""
        if node[0] == "list" and not node[1] and is_list(dst):
            return self.default(dst)
        return self.coerce(self.expr(node), self.tt(node), dst)

    def x_call(self, n: tuple) -> str:
        fn, args = n[1], n[2]
        if fn[0] == "name":
            fname = fn[1]
            if fname in self.ty.funcs:
                return self.call_user(fname, args)
            if fname in self.ty.classes:
                return self.x_new(("new", fname, args))
            return self.call_builtin(fname, args)
        if fn[0] == "attr":
            return self.call_method(fn[1], fn[2], args)
        raise CodegenError("this call cannot be compiled")

    def call_user(self, fname: str, args: list[tuple]) -> str:
        info = self.ty.funcs[fname]
        items = [(a, p[1]) for a, p in zip(args, info.params)]
        return self.sequenced(items, lambda c: f"{self.name(fname)}({', '.join(c)})")

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        cls = self.ty.classes[bt[1]]
        info = cls.methods[method]
        items = [(base, None)] + [(a, p[1]) for a, p in zip(args, info.params)]
        return self.sequenced(items, lambda c: f"{c[0]}.{self.name(method)}({', '.join(c[1:])})")

    def list_builtin(self, fname: str, args: list[tuple]) -> str:
        """sum(xs) / min(xs) / max(xs) as a checked helper call."""
        elem = self.tt(args[0])[1] or INT
        name = {INT: "int", FLOAT: "float", NUMBER: "number"}[elem]
        return f"_unilingua_{fname}_{name}({self.val(args[0], ('list', elem))})"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        raise CodegenError(f"function `{fname}` is not available on this target")

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}.{self.name(n[2])}"

    def x_slice(self, n: tuple) -> str:
        raise CodegenError("slices only work when running or compiling to Python")

    def x_dict(self, n: tuple) -> str:
        raise CodegenError("dictionaries only work when running or compiling to Python")

    def x_addr(self, n: tuple) -> str:
        raise CodegenError("pointers only work when running or compiling to Python")

    x_deref = x_addr


# ===========================================================================
# JavaScript and TypeScript
# ===========================================================================

class JsEmitter(Emitter):
    ext = "js"
    self_name = "this"
    reserved = {
        "var", "let", "const", "function", "class", "new", "delete", "typeof", "void", "null", "undefined", "this",
        "default", "switch", "case", "do", "yield", "await", "async", "export", "import", "with", "in", "of",
        "instanceof", "try", "catch", "finally", "throw", "enum", "super", "static", "interface", "package",
        "private", "protected", "public", "implements", "debugger", "arguments", "eval", "name", "length",
    }
    typed = False

    # -- types ---------------------------------------------------------------
    def tn(self, t: Any) -> str:
        if t == NUMBER:
            # A tagged whole-or-decimal value, like every other target:
            # plain JS numbers cannot tell 3 from 3.0 (Round 3 R3-01).
            return "_UnilinguaNumber"
        if t in (INT, FLOAT):
            return "number"
        if t == STRING:
            return "string"
        if t == BOOL:
            return "boolean"
        if t == VOID:
            return "void"
        if is_list(t):
            inner = self.tn(t[1])
            return f"{inner}[]"
        if is_obj(t):
            return t[1]
        return "any"

    def ann(self, t: Any) -> str:
        return f": {self.tn(t)}" if self.typed else ""

    def temp_decl(self, name: str, t: Any) -> str:
        return f"let {name}{self.ann(t)} = {self.default(t)};"

    def x_num(self, n: tuple) -> str:
        if isinstance(n[1], int) and abs(n[1]) > 2 ** 53 - 1:
            raise CodegenError(
                f"whole number {n[1]} is too large for JavaScript/TypeScript, which are exact "
                "only up to 9007199254740991 (2^53 - 1); refusing to print a rounded value"
            )
        return repr(n[1])

    def int64_min(self) -> str:
        raise CodegenError(
            "whole number -9223372036854775808 is too large for JavaScript/TypeScript, which are "
            "exact only up to 9007199254740991 (2^53 - 1) in magnitude"
        )

    def default(self, t: Any) -> str:
        if t == NUMBER:
            return "_unilingua_num_int(0)"
        if t in (INT, FLOAT):
            return "0"
        if t == STRING:
            return '""'
        if t == BOOL:
            return "false"
        if is_list(t):
            return "[]"
        return "null as any" if self.typed else "null"

    # -- program ---------------------------------------------------------------
    def generate(self) -> str:
        for cls in self.ty.classes.values():
            self.emit_class(cls)
            self.w()
        for info in self.ty.funcs.values():
            self.emit_function(info)
            self.w()
        self.scope = self.ty.main
        for name, t in self.ty.main.vars.items():
            # Loop variables are declared once here, like every other
            # variable: the same name can head several loops, and it keeps
            # its last value after the loop, as in the interpreter.
            self.w(f"let {self.name(name)}{self.ann(t)} = {self.default(t)};")
        self.block(self.top_level())
        body = "\n".join(self.out).rstrip()
        head = ["'use strict';"] + (["export {};"] if self.typed else []) + [""]
        helpers = self.helper_lines()
        needed: list[str] = []
        changed = True
        while changed:
            changed = False
            for name in helpers:
                if name in needed:
                    continue
                text = body + "\n" + "\n".join(l for n in needed for l in helpers[n])
                if re.search(rf"\b{name}\b", text):
                    needed.append(name)
                    changed = True
        for name in helpers:
            if name in needed:
                head.extend(helpers[name])
        if needed:
            head.append("")
        return "\n".join(head) + "\n" + body + "\n"

    def helper_lines(self) -> dict[str, list[str]]:
        a = ": any" if self.typed else ""
        s = ": string" if self.typed else ""
        n = ": number" if self.typed else ""
        nl = ": number[]" if self.typed else ""
        nb = ": _UnilinguaNumber" if self.typed else ""
        nbl = ": _UnilinguaNumber[]" if self.typed else ""
        return {
            "_UnilinguaNumber": ([
                "interface _UnilinguaNumber { readonly _unilingua_v: number; readonly _unilingua_d: boolean; }",
            ] if self.typed else []),
            "_unilingua_num_int": [f"function _unilingua_num_int(v{n}){nb} {{ return {{ _unilingua_v: _unilingua_int(v), _unilingua_d: false }}; }}"],
            "_unilingua_num_float": [f"function _unilingua_num_float(v{n}){nb} {{ return {{ _unilingua_v: _unilingua_finite(v), _unilingua_d: true }}; }}"],
            "_unilingua_num_text": [f"function _unilingua_num_text(v{nb}){s} {{ return String(v._unilingua_v); }}"],
            "_unilingua_text": [
                f"function _unilingua_text(value{a}){s} {{",
                "    if (Array.isArray(value)) { return '[' + value.map(_unilingua_text).join(', ') + ']'; }",
                "    if (value !== null && typeof value === 'object' && '_unilingua_d' in value) { return String(value._unilingua_v); }",
                "    return String(value);",
                "}",
            ],
            "_unilingua_eq": [
                f"function _unilingua_eq(a{a}, b{a}){': boolean' if self.typed else ''} {{",
                "    if (Array.isArray(a) && Array.isArray(b)) { return a.length === b.length && a.every((v, i) => _unilingua_eq(v, b[i])); }",
                "    const av = a !== null && typeof a === 'object' && '_unilingua_d' in a ? a._unilingua_v : a;",
                "    const bv = b !== null && typeof b === 'object' && '_unilingua_d' in b ? b._unilingua_v : b;",
                "    return av === bv;",
                "}",
            ],
            "_unilingua_at": [
                f"function _unilingua_at{'<T>' if self.typed else ''}(list{': T[]' if self.typed else ''}, i{n}){': T' if self.typed else ''} {{",
                "    if (!Number.isInteger(i)) { throw new Error('a list position must be a whole number'); }",
                "    const k = i < 0 ? list.length + i : i;",
                "    if (k < 0 || k >= list.length) { throw new Error('list position ' + i + ' is out of range'); }",
                "    return list[k];",
                "}",
            ],
            "_unilingua_put": [
                f"function _unilingua_put{'<T>' if self.typed else ''}(list{': T[]' if self.typed else ''}, i{n}, value{': T' if self.typed else ''}){': void' if self.typed else ''} {{",
                "    if (!Number.isInteger(i)) { throw new Error('a list position must be a whole number'); }",
                "    const k = i < 0 ? list.length + i : i;",
                "    if (k < 0 || k >= list.length) { throw new Error('list position ' + i + ' is out of range'); }",
                "    _unilingua_check_elem(list, value);",
                "    list[k] = value;",
                "}",
            ],
            "_unilingua_push": [
                f"function _unilingua_push{'<T>' if self.typed else ''}(list{': T[]' if self.typed else ''}, value{': T' if self.typed else ''}){': void' if self.typed else ''} {{",
                "    _unilingua_check_elem(list, value);",
                "    list.push(value);",
                "}",
            ],
            "_unilingua_tag_list": [
                f"function _unilingua_tag_list{'<T>' if self.typed else ''}(list{': T[]' if self.typed else ''}, spec{s}){': T[]' if self.typed else ''} {{",
                "    const cur = (list as any)._unilingua_elem;" if self.typed else "    const cur = list._unilingua_elem;",
                "    if (cur === spec) { return list; }",
                "    if (spec.startsWith('array[array[')) {",
                "        const inner = spec.slice(6, -1);",
                "        for (const v of list) { if (Array.isArray(v)) { _unilingua_tag_list(v, inner); } }",
                "    }",
                "    Object.defineProperty(list, '_unilingua_elem', { value: spec, writable: true, configurable: true });",
                "    return list;",
                "}",
            ],
            "_unilingua_check_elem": [
                f"function _unilingua_check_elem(list{a}, value{a}){': void' if self.typed else ''} {{",
                "    const spec = list._unilingua_elem;",
                "    if (spec === undefined) { return; }",
                "    const elem = spec.slice(6, -1);",
                "    const bad = () => { throw new Error('type error: list element is declared ' + elem + ' (annotations are enforced, not converted)'); };",
                "    if (elem === 'int') { if (!Number.isInteger(value)) { bad(); } return; }",
                "    if (elem === 'float') { if (typeof value !== 'number' || !Number.isFinite(value)) { bad(); } return; }",
                "    if (elem === 'number') { if (value === null || typeof value !== 'object' || !('_unilingua_d' in value)) { bad(); } return; }",
                "    if (elem === 'string') { if (typeof value !== 'string') { bad(); } return; }",
                "    if (elem === 'bool') { if (typeof value !== 'boolean') { bad(); } return; }",
                "    if (elem.startsWith('array[')) {",
                "        if (!Array.isArray(value)) { bad(); }",
                "        for (const v of value) { _unilingua_check_elem({ _unilingua_elem: elem }, v); }",
                "        _unilingua_tag_list(value, elem);",
                "    }",
                "}",
            ],
            "_unilingua_int": [
                f"function _unilingua_int(v{n}){n} {{",
                "    if (!Number.isSafeInteger(v)) { throw new Error('whole number out of range: JavaScript/TypeScript are exact only up to 9007199254740991 (2^53 - 1)'); }",
                "    return v;",
                "}",
            ],
            "_unilingua_iadd": [f"function _unilingua_iadd(a{n}, b{n}){n} {{ return _unilingua_int(a + b); }}"],
            "_unilingua_isub": [f"function _unilingua_isub(a{n}, b{n}){n} {{ return _unilingua_int(a - b); }}"],
            "_unilingua_imul": [f"function _unilingua_imul(a{n}, b{n}){n} {{ return _unilingua_int(a * b); }}"],
            "_unilingua_ineg": [f"function _unilingua_ineg(a{n}){n} {{ return _unilingua_int(-a); }}"],
            "_unilingua_ipow": [
                f"function _unilingua_ipow(a{n}, b{n}){n} {{",
                "    if (a === 0) { return b === 0 ? 1 : 0; }",
                "    if (a === 1) { return 1; }",
                "    if (a === -1) { return b % 2 === 0 ? 1 : -1; }",
                "    let r = 1;",
                "    for (let i = 0; i < b; i++) { r = _unilingua_int(r * a); }",
                "    return r;",
                "}",
            ],
            "_unilingua_finite": [
                f"function _unilingua_finite(v{n}){n} {{",
                "    if (!Number.isFinite(v)) { throw new Error('number too large: decimal result is not finite'); }",
                "    return v;",
                "}",
            ],
            "_unilingua_fadd": [f"function _unilingua_fadd(a{n}, b{n}){n} {{ return _unilingua_finite(a + b); }}"],
            "_unilingua_fsub": [f"function _unilingua_fsub(a{n}, b{n}){n} {{ return _unilingua_finite(a - b); }}"],
            "_unilingua_fmul": [f"function _unilingua_fmul(a{n}, b{n}){n} {{ return _unilingua_finite(a * b); }}"],
            "_unilingua_div": [
                f"function _unilingua_div(a{n}, b{n}){n} {{",
                "    if (b === 0) { throw new Error('cannot divide by zero'); }",
                "    return _unilingua_finite(a / b);",
                "}",
            ],
            "_unilingua_pow": [
                f"function _unilingua_pow(a{n}, b{n}){n} {{",
                "    if (a === 0 && b < 0) { throw new Error('cannot divide by zero (zero to a negative power)'); }",
                "    const r = a ** b;",
                "    if (Number.isNaN(r)) { throw new Error('that power has no real-number answer'); }",
                "    if (Number.isInteger(r) && !Number.isSafeInteger(r)) { throw new Error('whole number out of range: JavaScript/TypeScript are exact only up to 9007199254740991 (2^53 - 1)'); }",
                "    return _unilingua_finite(r);",
                "}",
            ],
            "_unilingua_mod": [
                f"function _unilingua_mod(a{n}, b{n}){n} {{",
                "    if (b === 0) { throw new Error('cannot divide by zero (remainder by zero)'); }",
                "    const r = a % b;",
                "    return r !== 0 && ((r < 0) !== (b < 0)) ? r + b : r;",
                "}",
            ],
            "_unilingua_range": [
                f"function _unilingua_range(start{n}, end{n}, step{n} = 1){nl} {{",
                f"    const values{nl} = [];",
                "    if (!Number.isInteger(start) || !Number.isInteger(end) || !Number.isInteger(step)) { throw new Error('RANGE bounds must be whole numbers'); }",
                "    if (step === 0) { throw new Error('RANGE step cannot be 0'); }",
                "    for (let v = start; step > 0 ? v <= end : v >= end; ) { values.push(v); if (step > 0 ? v > end - step : v < end - step) { break; } v += step; }",
                "    return values;",
                "}",
            ],
            "MEM_NEW": [f"function MEM_NEW(size{n}){nl} {{ if (!Number.isInteger(size)) {{ throw new Error('MEM_NEW size must be a whole number'); }} if (size < 0) {{ throw new Error('MEM_NEW size cannot be negative'); }} return _unilingua_tag_list(new Array(size).fill(0), 'array[int]'); }}"],
            "MEM_GET": [f"function MEM_GET(buf{nl}, idx{n}){n} {{ if (!Number.isInteger(idx)) {{ throw new Error('MEM_GET position must be a whole number'); }} if (idx < 0 || idx >= buf.length) {{ throw new Error('MEM_GET position ' + idx + ' is out of range'); }} return buf[idx]; }}"],
            "MEM_SET": [f"function MEM_SET(buf{nl}, idx{n}, value{n}){n} {{ if (!Number.isInteger(idx)) {{ throw new Error('MEM_SET position must be a whole number'); }} if (!Number.isInteger(value)) {{ throw new Error('MEM_SET value must be a whole number'); }} if (idx < 0 || idx >= buf.length) {{ throw new Error('MEM_SET position ' + idx + ' is out of range'); }} buf[idx] = _unilingua_int(value); return value; }}"],
            "_unilingua_bad": [f"function _unilingua_bad(value{a}, message{s}){a} {{ throw new Error(message); }}"],
            "_unilingua_false": [f"function _unilingua_false(a{a}, b{a}){': boolean' if self.typed else ''} {{ return false; }}"],
            "_unilingua_require_int": [
                f"function _unilingua_require_int(v{nb}){n} {{",
                "    if (v._unilingua_d) { throw new Error('type error: expected a whole number but got a decimal (annotations are enforced, not converted)'); }",
                "    return _unilingua_int(v._unilingua_v);",
                "}",
            ],
            "_unilingua_nadd": [f"function _unilingua_nadd(a{nb}, b{nb}){nb} {{ return !a._unilingua_d && !b._unilingua_d ? _unilingua_num_int(_unilingua_iadd(a._unilingua_v, b._unilingua_v)) : _unilingua_num_float(_unilingua_fadd(a._unilingua_v, b._unilingua_v)); }}"],
            "_unilingua_nsub": [f"function _unilingua_nsub(a{nb}, b{nb}){nb} {{ return !a._unilingua_d && !b._unilingua_d ? _unilingua_num_int(_unilingua_isub(a._unilingua_v, b._unilingua_v)) : _unilingua_num_float(_unilingua_fsub(a._unilingua_v, b._unilingua_v)); }}"],
            "_unilingua_nmul": [f"function _unilingua_nmul(a{nb}, b{nb}){nb} {{ return !a._unilingua_d && !b._unilingua_d ? _unilingua_num_int(_unilingua_imul(a._unilingua_v, b._unilingua_v)) : _unilingua_num_float(_unilingua_fmul(a._unilingua_v, b._unilingua_v)); }}"],
            "_unilingua_nmod": [f"function _unilingua_nmod(a{nb}, b{nb}){nb} {{ return !a._unilingua_d && !b._unilingua_d ? _unilingua_num_int(_unilingua_mod(a._unilingua_v, b._unilingua_v)) : _unilingua_num_float(_unilingua_mod(a._unilingua_v, b._unilingua_v)); }}"],
            "_unilingua_npow": [
                f"function _unilingua_npow(a{nb}, b{nb}){nb} {{",
                "    if (!a._unilingua_d && !b._unilingua_d) {",
                "        if (b._unilingua_v >= 0) { return _unilingua_num_int(_unilingua_ipow(a._unilingua_v, b._unilingua_v)); }",
                "        if (a._unilingua_v === 0) { throw new Error('cannot divide by zero (zero to a negative power)'); }",
                "        return _unilingua_num_float(_unilingua_pow(a._unilingua_v, b._unilingua_v));",
                "    }",
                "    return _unilingua_num_float(_unilingua_pow(a._unilingua_v, b._unilingua_v));",
                "}",
            ],
            "_unilingua_nneg": [f"function _unilingua_nneg(a{nb}){nb} {{ return a._unilingua_d ? _unilingua_num_float(_unilingua_finite(-a._unilingua_v)) : _unilingua_num_int(_unilingua_ineg(a._unilingua_v)); }}"],
            "_unilingua_nabs": [f"function _unilingua_nabs(a{nb}){nb} {{ return a._unilingua_d ? _unilingua_num_float(Math.abs(a._unilingua_v)) : _unilingua_num_int(_unilingua_int(Math.abs(a._unilingua_v))); }}"],
            "_unilingua_nmin": [f"function _unilingua_nmin(...values{nbl}){nb} {{ return values.reduce((m, v) => v._unilingua_v < m._unilingua_v ? v : m); }}"],
            "_unilingua_nmax": [f"function _unilingua_nmax(...values{nbl}){nb} {{ return values.reduce((m, v) => v._unilingua_v > m._unilingua_v ? v : m); }}"],
            "_unilingua_unwrap": [f"function _unilingua_unwrap(v{a}){a} {{ return v !== null && typeof v === 'object' && '_unilingua_d' in v ? v._unilingua_v : v; }}"],
            "_unilingua_min_list": [
                f"function _unilingua_min_list{'<T>' if self.typed else ''}(xs{': T[]' if self.typed else ''}){': T' if self.typed else ''} {{",
                "    if (xs.length === 0) { throw new Error('min() of an empty list'); }",
                "    let m = xs[0];",
                "    for (const v of xs) { const vv = _unilingua_unwrap(v); const mv = _unilingua_unwrap(m); if (vv < mv) { m = v; } }",
                "    return m;",
                "}",
            ],
            "_unilingua_max_list": [
                f"function _unilingua_max_list{'<T>' if self.typed else ''}(xs{': T[]' if self.typed else ''}){': T' if self.typed else ''} {{",
                "    if (xs.length === 0) { throw new Error('max() of an empty list'); }",
                "    let m = xs[0];",
                "    for (const v of xs) { const vv = _unilingua_unwrap(v); const mv = _unilingua_unwrap(m); if (vv > mv) { m = v; } }",
                "    return m;",
                "}",
            ],
            "_unilingua_sum_int": [f"function _unilingua_sum_int(values{nl}){n} {{ let total = 0; for (const v of values) {{ total = _unilingua_iadd(total, v); }} return total; }}"],
            "_unilingua_sum_float": [f"function _unilingua_sum_float(values{nl}){n} {{ let total = 0; for (const v of values) {{ total = _unilingua_fadd(total, v); }} return total; }}"],
            "_unilingua_sum_number": [f"function _unilingua_sum_number(values{nbl}){nb} {{ let total = _unilingua_num_int(0); for (const v of values) {{ total = _unilingua_nadd(total, v); }} return total; }}"],
            "MEM_LEN": [f"function MEM_LEN(buf{nl}){n} {{ return buf.length; }}"],
        }

    def params_code(self, info: FuncInfo) -> str:
        return ", ".join(f"{self.name(p[0])}{self.ann(p[1])}" for p in info.params)

    def emit_function(self, info: FuncInfo) -> None:
        self.scope = info
        self.w(f"function {self.name(info.name)}({self.params_code(info)}){self.ann(info.ret)} {{")
        self.level += 1
        self.locals_of(info)
        self.block(info.node.body)
        if info.ret_declared and info.ret != VOID:
            self.w(f"throw new Error('`{info.name}` ended without RETURN');")
        self.level -= 1
        self.w("}")

    def locals_of(self, info: FuncInfo) -> None:
        params = {p[0] for p in info.params}
        for name, t in info.vars.items():
            if name in params or name == "self":
                continue
            self.w(f"let {self.name(name)}{self.ann(t)} = {self.default(t)};")

    def emit_class(self, cls: Any) -> None:
        self.w(f"class {cls.name} {{")
        self.level += 1
        if self.typed:
            for fname, ft in cls.fields.items():
                self.w(f"{self.name(fname)}: {self.tn(ft)} = {self.default(ft)};")
        else:
            self.w("constructor(...args) {")
            for fname, ft in cls.fields.items():
                self.w(f"    this.{self.name(fname)} = {self.default(ft)};")
            if cls.init:
                self.w("    this._init(...args);")
            self.w("}")
        if cls.init:
            self.scope = cls.init
            if self.typed:
                self.w(f"constructor({self.params_code(cls.init)}) {{")
            else:
                self.w(f"_init({self.params_code(cls.init)}) {{")
            self.level += 1
            self.locals_of(cls.init)
            self.block(cls.init.node.body)
            self.level -= 1
            self.w("}")
        for m in cls.methods.values():
            self.scope = m
            self.w(f"{self.name(m.name)}({self.params_code(m)}){self.ann(m.ret)} {{")
            self.level += 1
            self.locals_of(m)
            self.block(m.node.body)
            if m.ret_declared and m.ret != VOID:
                self.w(f"throw new Error('`{m.name}` ended without RETURN');")
            self.level -= 1
            self.w("}")
        self.level -= 1
        self.w("}")

    # -- NUMBER: tagged whole-or-decimal (plain JS numbers lose 3 vs 3.0) --
    def _wrap_num(self, code: str, t: Any) -> str:
        if t == INT:
            return f"_unilingua_num_int({code})"
        if t == FLOAT:
            return f"_unilingua_num_float({code})"
        return code

    def _unwrap_num(self, code: str, t: Any) -> str:
        return f"({code})._unilingua_v" if t == NUMBER else code

    def num_from_int(self, code: str) -> str:
        return f"_unilingua_num_int({code})"

    def num_from_float(self, code: str) -> str:
        return f"_unilingua_num_float({code})"

    def num_to_float(self, code: str) -> str:
        return f"({code})._unilingua_v"

    def num_bin(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if op == "/":
            return f"_unilingua_div({self._unwrap_num(a, lt)}, {self._unwrap_num(b, rt)})"
        name = {"+": "_unilingua_nadd", "-": "_unilingua_nsub", "*": "_unilingua_nmul",
                "%": "_unilingua_nmod", "**": "_unilingua_npow"}[op]
        return f"{name}({self._wrap_num(a, lt)}, {self._wrap_num(b, rt)})"

    def num_compare(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"({self._unwrap_num(a, lt)} {self.cmp_op(op)} {self._unwrap_num(b, rt)})"

    def num_minmax(self, fname: str, codes: list, types: list) -> str:
        wrapped = ", ".join(self._wrap_num(c, t) for c, t in zip(codes, types))
        return f"_unilingua_n{fname}({wrapped})"

    def list_coerce(self, code: str, src: Any, dst: Any) -> str:
        # Widening conversion copies (Round 3 R3-03): the converted list is
        # a new object, so mutating it cannot reach back into the original,
        # matching the interpreter and the typed targets. Nested widening
        # copies each level the element type changes at.
        se, de = src[1], dst[1]
        if de == NUMBER and se == INT:
            return f"{code}.map(_unilingua_num_int)"
        if de == NUMBER and se == FLOAT:
            return f"{code}.map(_unilingua_num_float)"
        if de == FLOAT and se == INT:
            return f"{code}.slice()"
        if de == INT and se == NUMBER:
            return f"{code}.map(_unilingua_require_int)"
        if de == FLOAT and se == NUMBER:
            return f"{code}.map((x) => x._unilingua_v)"
        if is_list(se) and is_list(de):
            if se == de:
                return f"{code}.slice()"
            inner = self.list_coerce("x", se, de)
            return f"{code}.map((x) => {inner})"
        return self.bad_value(code, dst, self._bad_msg(src, dst))

    # -- statements --------------------------------------------------------------
    def place(self, text: str) -> str:
        return self.expr(tree(text))

    def _spec(self, t: Any) -> str:
        if is_list(t):
            return f"array[{self._spec(t[1])}]"
        return str(t)

    def tag_declared(self, code: str, t: Any) -> str:
        # A written array[...] annotation puts its element contract on the
        # object; mutation through any alias is then checked (R3-04).
        if is_list(t):
            return f"_unilingua_tag_list({code}, '{self._spec(t)}')"
        return code

    def s_AssignStmt(self, s: Any) -> None:
        t = self.scope.vars.get(s.name)
        code = self.val(tree(s.expr), t)
        if getattr(s, "var_type", None) or s.name in self.scope.pinned \
                or (not self.scope.is_main and s.name in self.ty.main.pinned):
            code = self.tag_declared(code, t)
        self.w(f"{self.name(s.name)} = {code};")

    def s_SetAttrStmt(self, s: Any) -> None:
        target = tree(s.target)
        code = self.val(tree(s.expr), self.tt(target))
        if target[0] == "attr":
            bt = self.tt(target[1])
            if isinstance(bt, tuple) and bt[0] == "obj":
                cls = self.ty.classes.get(bt[1])
                if cls is not None and target[2] in cls.declared_fields:
                    code = self.tag_declared(code, self.tt(target))
        self.w(f"{self.place(s.target)} = {code};")

    def s_ReturnStmt(self, s: Any) -> None:
        if s.expr and self.scope.ret != VOID and self.scope.ret_declared:
            code = self.tag_declared(self.val(tree(s.expr), self.scope.ret), self.scope.ret)
            self.w(f"return {code};")
        else:
            super().s_ReturnStmt(s)

    def _tag_args(self, codes: list, info: Any) -> list:
        return [self.tag_declared(c, p[1]) if p[0] in info.declared_params else c
                for c, p in zip(codes, info.params)]

    def call_user(self, fname: str, args: list[tuple]) -> str:
        info = self.ty.funcs[fname]
        items = [(a, p[1]) for a, p in zip(args, info.params)]
        return self.sequenced(items, lambda c: f"{self.name(fname)}({', '.join(self._tag_args(c, info))})")

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        cls = self.ty.classes[bt[1]]
        info = cls.methods[method]
        items = [(base, None)] + [(a, p[1]) for a, p in zip(args, info.params)]
        return self.sequenced(items, lambda c: f"{c[0]}.{self.name(method)}({', '.join(self._tag_args(c[1:], info))})")

    def s_SetIndexStmt(self, s: Any) -> None:
        base = tree(s.name)
        bt = self.tt(base)
        elem = bt[1] if is_list(bt) else None
        self.w(f"_unilingua_put({self.place(s.name)}, {self.val(tree(s.index), INT)}, {self.val(tree(s.expr), elem)});")

    def s_AddStmt(self, s: Any) -> None:
        node = tree(s.expr)
        t = self.scope.vars.get(s.name)
        et = self.tt(node)
        if t == BOOL or et == BOOL:
            raise CodegenError("true/false is not a number: += needs numbers")
        if t == NUMBER or et == NUMBER:
            code = self.num_bin("+", self.name(s.name), t, self.expr(node), et)
            self.w(f"{self.name(s.name)} = {self.coerce(code, NUMBER, t)};")
        elif t == INT and et == INT:
            self.w(f"{self.name(s.name)} = _unilingua_iadd({self.name(s.name)}, {self.expr(node)});")
        elif t == STRING or et == STRING:
            code = self.concat([(self.name(s.name), t), (self.expr(node), et)])
            self.w(f"{self.name(s.name)} = {self.coerce(code, STRING, t)};")
        elif t == FLOAT or et == FLOAT:
            code = f"_unilingua_fadd({self.name(s.name)}, {self.expr(node)})"
            self.w(f"{self.name(s.name)} = {self.coerce(code, FLOAT, t)};")
        else:
            self.w(f"{self.name(s.name)} += {self.expr(node)};")

    def s_AppendStmt(self, s: Any) -> None:
        bt = self.tt(tree(s.name))
        elem = bt[1] if is_list(bt) else None
        self.w(f"_unilingua_push({self.place(s.name)}, {self.val(tree(s.expr), elem)});")

    def s_PrintStmt(self, s: Any) -> None:
        node = tree(s.expr)
        self.w(f"console.log({self.show(self.expr(node), self.tt(node))});")

    def show(self, code: str, t: Any) -> str:
        if t == STRING:
            return code
        if t == NUMBER:
            return f"_unilingua_num_text({code})"
        if is_list(t):
            return f"_unilingua_text({code})"
        return f"String({code})"

    def s_ForStmt(self, s: Any) -> None:
        it = tree(s.iterable)
        var = self.name(s.var)
        parts = self.range_parts(it)
        if parts:
            start, end, step = parts
            if abs(step) > 2 ** 53 - 1:
                raise CodegenError("RANGE step is too large for JavaScript/TypeScript exact whole numbers")
            # Bounds are worked out once, before the loop, exactly as the
            # interpreter does; the counter is a separate temporary so the
            # body assigning the loop variable cannot change the sequence.
            lo, hi, counter, done = self.tmp("lo"), self.tmp("hi"), self.tmp("n"), self.tmp("done")
            start_code, end_code = self.val(start, INT), self.val(end, INT)
            self.w(f"let {lo} = {start_code};")
            self.w(f"let {hi} = {end_code};")
            cmp = "<=" if step > 0 else ">="
            guard = f"{counter} > {hi} - {step}" if step > 0 else f"{counter} < {hi} - ({step})"
            self.w(f"for (let {counter} = {lo}, {done} = false; !{done} && {counter} {cmp} {hi}; "
                   f"{done} = {guard}, {counter} = {done} ? {counter} : {counter} + ({step})) {{")
            self.level += 1
            self.w(f"{var} = {self.coerce(counter, INT, self.scope.vars.get(s.var))};")
        else:
            # A snapshot: appending in the body does not extend the loop.
            holder = self.tmp("it")
            self.w(f"let {holder} = [...{self.expr(it)}];")
            self.w(f"for ({var} of {holder}) {{")
            self.level += 1
            it_type = self.tt(it)
            elem = it_type[1] if is_list(it_type) else (STRING if it_type == STRING else None)
            var_type = self.scope.vars.get(s.var)
            if elem is not None and var_type is not None and elem != var_type:
                self.w(f"{var} = {self.coerce(var, elem, var_type)};")
        self.block(s.body)
        self.level -= 1
        self.w("}")

    # -- expressions ----------------------------------------------------------------
    def x_list(self, n: tuple) -> str:
        t = self.tt(n)
        elem = t[1] if is_list(t) else None
        return "[" + ", ".join(self.val(e, elem) for e in n[1]) + "]"

    def x_len(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return f"Array.from({self.expr(n[1])}).length"
        return f"{self.expr(n[1])}.length"

    def x_range(self, n: tuple) -> str:
        step = self.val(n[3], INT) if n[3] is not None else "1"
        return f"_unilingua_range({self.val(n[1], INT)}, {self.val(n[2], INT)}, {step})"

    def x_index(self, n: tuple) -> str:
        base = self.expr(n[1])
        if self.tt(n[1]) == STRING:
            base = f"Array.from({base})"
        # Every position is checked, literal ones included: no `undefined`.
        return f"_unilingua_at({base}, {self.val(n[2], INT)})"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        if self.typed:
            # An empty literal is never[] to tsc; name the element type.
            return f"({a} as {self.tn(lt)}).concat({b})"
        return f"{a}.concat({b})"

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_unilingua_iadd", "-": "_unilingua_isub", "*": "_unilingua_imul"}[op] + f"({a}, {b})"
        return {"+" : "_unilingua_fadd", "-": "_unilingua_fsub", "*": "_unilingua_fmul"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_unilingua_ineg({a})"

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        items = [(a, p[1]) for a, p in zip(n[2], params)]
        tag = (lambda c: self._tag_args(c, cls.init)) if cls.init else (lambda c: c)
        return self.sequenced(items, lambda c: f"new {n[1]}({', '.join(tag(c))})")

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}.{self.name(n[2])}"

    def cmp_op(self, op: str) -> str:
        return {"==": "===", "!=": "!=="}.get(op, op)

    def false_after(self, a: str, b: str) -> str:
        return f"_unilingua_false({a}, {b})"

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        if is_list(seq_type[1]):
            return f"{seq}.some((v) => _unilingua_eq(v, {item}))"
        if seq_type[1] == NUMBER:
            return f"{seq}.some((v) => v._unilingua_v === ({item})._unilingua_v)"
        return f"{seq}.includes({item})"

    def concat(self, parts: list) -> str:
        return "(" + " + ".join(code if t == STRING else self.show(code, t) for code, t in parts) + ")"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_unilingua_div({a}, {b})"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_unilingua_mod({a}, {b})"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_ipow({a}, {b})"
        return f"_unilingua_pow({a}, {b})"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        if fname == "MEM_NEW":
            return f"MEM_NEW({self.val(args[0], INT)})"
        if fname == "MEM_GET":
            return f"MEM_GET({self.expr(args[0])}, {self.val(args[1], INT)})"
        if fname == "MEM_SET":
            return f"MEM_SET({self.expr(args[0])}, {self.val(args[1], INT)}, {self.val(args[2], INT)})"
        a = [self.expr(x) for x in args]
        if fname == "MEM_LEN":
            return f"MEM_LEN({a[0]})"
        if fname == "len":
            return f"{a[0]}.length"
        if fname == "abs":
            if self.tt(args[0]) == NUMBER:
                return self.num_abs(a[0])
            if self.tt(args[0]) == INT:
                return f"_unilingua_int(Math.abs({a[0]}))"
            return f"Math.abs({a[0]})"
        if fname in ("min", "max"):
            if len(args) == 1 and is_list(self.tt(args[0])):
                return f"_unilingua_{fname}_list({a[0]})"
            types = [self.tt(x) for x in args]
            if NUMBER in types:
                return self.num_minmax(fname, a, types)
            return f"Math.{fname}({', '.join(a)})"
        if fname == "sum":
            elem = self.tt(args[0])[1] or INT
            helper = {INT: "_unilingua_sum_int", FLOAT: "_unilingua_sum_float",
                      NUMBER: "_unilingua_sum_number"}[elem]
            return f"{helper}({a[0]})"
        return super().call_builtin(fname, args)


class TsEmitter(JsEmitter):
    ext = "ts"
    typed = True

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        if op in ("==", "!=") and self.tt(left) == BOOL and self.tt(right) == BOOL:
            # TypeScript narrows `let f: boolean = false` to the literal `false`; widen it back
            return f"((({self.expr(left)}) as boolean) {self.cmp_op(op)} (({self.expr(right)}) as boolean))"
        return super().compare(op, left, right)


def generate_js(program: Any, typescript: bool = False) -> str:
    return (TsEmitter if typescript else JsEmitter)(program).generate()
