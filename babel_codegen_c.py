"""Java, C++ and C targets (typed). See babel_codegen.py for the shared walker."""

from __future__ import annotations

import re
from typing import Any

from babel_codegen import CodegenError, Emitter, is_list, is_obj
from babel_typer import BOOL, FLOAT, INT, STRING, VOID, FuncInfo, finalize, tree


LIBC_NAMES = {
    "sqrtf", "powf", "floorf", "ceilf", "roundf", "fabsf", "sinf", "cosf", "tanf", "logf", "expf", "fmodf",
    "ceil", "fmod", "atan", "atan2", "asin", "acos", "sinh", "cosh", "tanh", "log10", "log2", "cbrt", "hypot",
    "fmin", "fmax", "trunc", "labs", "llabs", "atoi", "atof", "strlen", "strcmp", "strcpy", "strcat", "memcpy",
    "memset", "malloc", "calloc", "realloc", "free", "fopen", "fclose", "fprintf", "sprintf", "snprintf", "scanf",
    "getchar", "putchar", "puts", "gets", "exit", "abort", "system", "qsort", "bsearch", "clock", "difftime",
    "stdin", "stdout", "stderr", "errno", "NULL", "EOF", "isalpha", "isdigit", "toupper", "tolower", "strtod",
}

class CLike(Emitter):
    """Statements shared by Java, C++ and C."""

    def tn(self, t: Any) -> str:
        raise NotImplementedError

    def default(self, t: Any) -> str:
        raise NotImplementedError

    def decl_local(self, name: str, t: Any) -> None:
        self.w(f"{self.tn(t)} {self.name(name)} = {self.default(t)};")

    def temp_decl(self, name: str, t: Any) -> str:
        return f"{self.tn(t)} {name} = {self.default(t)};"

    def locals_of(self, info: FuncInfo) -> None:
        params = {p[0] for p in info.params}
        for name, t in info.vars.items():
            if name in params or name == "self":
                continue
            self.decl_local(name, t)

    def s_AssignStmt(self, s: Any) -> None:
        t = self.scope.vars.get(s.name)
        node = tree(s.expr)
        self.w(f"{self.name(s.name)} = {self.val(node, t)};")

    def attr_code(self, base_code: str, field: str) -> str:
        return f"{base_code}.{self.name(field)}"

    def s_SetAttrStmt(self, s: Any) -> None:
        node = tree(s.expr)
        target = tree(s.target)
        if target[0] == "attr":
            items = [(target[1], None), (node, self.tt(target))]
            self.w(self.sequenced(items, lambda c: f"{self.attr_code(c[0], target[2])} = {c[1]}") + ";")
        else:
            self.w(f"{self.expr(target)} = {self.val(node, self.tt(target))};")

    def s_AddStmt(self, s: Any) -> None:
        node = tree(s.expr)
        t = self.scope.vars.get(s.name, INT)
        code = self.arith("+", self.name(s.name), t, self.expr(node), self.tt(node)) \
            if t in (INT, FLOAT) and self.tt(node) in (INT, FLOAT) else f"({self.name(s.name)} + {self.expr(node)})"
        self.w(f"{self.name(s.name)} = {code};")

    def s_PrintStmt(self, s: Any) -> None:
        node = tree(s.expr)
        self.print_line(self.show(self.expr(node), self.tt(node)))

    def s_ForStmt(self, s: Any) -> None:
        it = tree(s.iterable)
        var = self.name(s.var)
        vt = self.scope.vars.get(s.var, INT)
        own = self.scope.owns_loop_var(s.var)
        parts = self.range_parts(it)
        if parts:
            start, end, step = parts
            # Bounds are worked out once, before the loop, exactly as the
            # interpreter does. The counter is a separate temporary (so the
            # body assigning the loop variable cannot change the sequence),
            # and the update never increments past the end, so a loop ending
            # at the largest whole number cannot overflow.
            lo, hi, counter, done = self.tmp("lo"), self.tmp("hi"), self.tmp("n"), self.tmp("done")
            start_code, end_code = self.expr(start), self.expr(end)
            self.w(f"{self.tn(INT)} {lo} = {start_code};")
            self.w(f"{self.tn(INT)} {hi} = {end_code};")
            cmp = "<=" if step > 0 else ">="
            guard = self.loop_guard(counter, hi, step)
            self.w(f"{self.tn(BOOL)} {done} = false;")
            self.w(f"for ({self.tn(INT)} {counter} = {lo}; !{done} && {counter} {cmp} {hi}; "
                   f"{done} = {guard}, {counter} = {done} ? {counter} : {counter} + ({self.step_code(step)})) {{")
            self.level += 1
            self.w(f"{var} = {counter};")
        else:
            self.for_each(var, vt, it, own)
        self.block(s.body)
        self.close_for()
        self.level -= 1
        self.w("}")

    def step_code(self, step: int) -> str:
        if step == -(2 ** 63):
            return "(-9223372036854775807LL - 1)"
        return f"{step}LL"

    def loop_guard(self, counter: str, hi: str, step: int) -> str:
        # True when this is the last value: counter is within one step of hi.
        # Unsigned subtraction, so hi - counter cannot overflow.
        if step > 0:
            return f"((unsigned long long) {hi} - (unsigned long long) {counter} < (unsigned long long) {step})"
        return f"((unsigned long long) {counter} - (unsigned long long) {hi} < (unsigned long long) {-step})"

    def close_for(self) -> None:
        pass

    def x_new(self, n: tuple) -> str:
        raise NotImplementedError

    def x_not(self, n: tuple) -> str:
        return f"(!{self.expr(n[1])})"

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"({a} {op} {b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"((double)({a}) / (double)({b}))"


# ===========================================================================
# Java
# ===========================================================================

class JavaEmitter(CLike):
    ext = "java"
    self_name = "this"
    reserved = {
        "abstract", "assert", "boolean", "break", "byte", "case", "catch", "char", "class", "const", "continue",
        "default", "do", "double", "else", "enum", "extends", "final", "finally", "float", "for", "goto", "if",
        "implements", "import", "instanceof", "int", "interface", "long", "native", "new", "package", "private",
        "protected", "public", "return", "short", "static", "strictfp", "super", "switch", "synchronized", "this",
        "throw", "throws", "transient", "try", "void", "volatile", "while", "true", "false", "null", "var",
        "String", "Object", "Integer", "Double", "Boolean", "List", "ArrayList", "Arrays", "Math", "System", "Output",
        "args", "main",
    }

    def step_code(self, step: int) -> str:
        if step == -(2 ** 63):
            return "(-9223372036854775807L - 1)"
        return f"{step}L"

    def loop_guard(self, counter: str, hi: str, step: int) -> str:
        # hi - step can wrap when hi is near the bottom of the range; in that
        # case the guard is simply false and the next counter value (which
        # cannot overflow, since counter <= hi) ends the loop instead.
        if step > 0:
            return f"({counter} > {hi} - {step}L)"
        return f"({counter} < {hi} - ({step}L))"

    def tn(self, t: Any) -> str:
        if t == INT:
            return "long"
        if t == FLOAT:
            return "double"
        if t == STRING:
            return "String"
        if t == BOOL:
            return "boolean"
        if t == VOID:
            return "void"
        if is_list(t):
            return f"ArrayList<{self.boxed(t[1])}>"
        if is_obj(t):
            return t[1]
        return "Object"

    def boxed(self, t: Any) -> str:
        return {INT: "Long", FLOAT: "Double", BOOL: "Boolean"}.get(t) or self.tn(t)

    def default(self, t: Any) -> str:
        if t == INT:
            return "0"
        if t == FLOAT:
            return "0.0"
        if t == STRING:
            return '""'
        if t == BOOL:
            return "false"
        if is_list(t):
            return f"new ArrayList<{self.boxed(t[1])}>()"
        return "null"

    def comment(self, text: str) -> str:
        return "// " + text.replace("\n", " ")

    def generate(self) -> str:
        self.level += 1
        for cls in self.ty.classes.values():
            self.emit_class(cls)
            self.w()
        for name, t in self.ty.main.vars.items():
            self.w(f"static {self.tn(t)} {self.name(name)} = {self.default(t)};")
        self.w()
        for info in self.ty.funcs.values():
            self.emit_function(info)
            self.w()
        self.scope = self.ty.main
        self.w("public static void main(String[] args) {")
        self.level += 1
        self.block(self.top_level())
        self.level -= 1
        self.w("}")
        self.level -= 1
        body = "\n".join(self.out).rstrip()
        helpers = ["    " + line if line else line for line in self.gate(self.helper_defs(), body)]
        head = []
        if "ArrayList" in body or helpers:
            head.append("import java.util.ArrayList;")
        if "Arrays." in body:
            head.append("import java.util.Arrays;")
        head += ["", "public class Output {"]
        tail = [""] if helpers else []
        return "\n".join(head + helpers + tail + [body, "}"]) + "\n"

    def helper_defs(self) -> dict[str, list[str]]:
        return {
            "_babel_text": [
                "static String _babel_text(Object v) {",
                "    if (v instanceof Double) { double d = (Double) v; if (d == Math.rint(d) && Math.abs(d) < 1e15) { return String.valueOf((long) d); } return String.valueOf(d); }",
                "    if (v instanceof ArrayList) {",
                "        StringBuilder b = new StringBuilder(\"[\");",
                "        ArrayList<?> items = (ArrayList<?>) v;",
                "        for (int i = 0; i < items.size(); i++) { if (i > 0) { b.append(\", \"); } b.append(_babel_text(items.get(i))); }",
                "        return b.append(\"]\").toString();",
                "    }",
                "    return String.valueOf(v);",
                "}",
            ],
            "_babel_len": ["static long _babel_len(String s) { return s.codePointCount(0, s.length()); }"],
            "_babel_char": ["static String _babel_char(String s, long i) { if (i < 0) { i += s.codePointCount(0, s.length()); } return new String(Character.toChars(s.codePointAt(s.offsetByCodePoints(0, (int) i)))); }"],
            "_babel_get": ["static <T> T _babel_get(ArrayList<T> l, long i) { return l.get((int) (i < 0 ? l.size() + i : i)); }"],
            "_babel_set": ["static <T> void _babel_set(ArrayList<T> l, long i, T v) { l.set((int) (i < 0 ? l.size() + i : i), v); }"],
            "_babel_overflow": [
                "static ArithmeticException _babel_overflow() { return new ArithmeticException(\"whole number overflow: whole numbers must fit in signed 64 bits\"); }",
            ],
            "_babel_add_i": ["static long _babel_add_i(long a, long b) { try { return Math.addExact(a, b); } catch (ArithmeticException e) { throw _babel_overflow(); } }"],
            "_babel_sub_i": ["static long _babel_sub_i(long a, long b) { try { return Math.subtractExact(a, b); } catch (ArithmeticException e) { throw _babel_overflow(); } }"],
            "_babel_mul_i": ["static long _babel_mul_i(long a, long b) { try { return Math.multiplyExact(a, b); } catch (ArithmeticException e) { throw _babel_overflow(); } }"],
            "_babel_neg_i": ["static long _babel_neg_i(long a) { try { return Math.negateExact(a); } catch (ArithmeticException e) { throw _babel_overflow(); } }"],
            "_babel_abs_i": ["static long _babel_abs_i(long a) { return a < 0 ? _babel_neg_i(a) : a; }"],
            "_babel_pow_i": [
                "static long _babel_pow_i(long a, long b) {",
                "    if (a == 0) { return b == 0 ? 1 : 0; }",
                "    if (a == 1) { return 1; }",
                "    if (a == -1) { return b % 2 == 0 ? 1 : -1; }",
                "    long r = 1;",
                "    for (long i = 0; i < b; i++) { r = _babel_mul_i(r, a); }",
                "    return r;",
                "}",
            ],
            "_babel_finite": [
                "static double _babel_finite(double v) {",
                "    if (!Double.isFinite(v)) { throw new ArithmeticException(\"number too large: decimal result is not finite\"); }",
                "    return v;",
                "}",
            ],
            "_babel_add_f": ["static double _babel_add_f(double a, double b) { return _babel_finite(a + b); }"],
            "_babel_sub_f": ["static double _babel_sub_f(double a, double b) { return _babel_finite(a - b); }"],
            "_babel_mul_f": ["static double _babel_mul_f(double a, double b) { return _babel_finite(a * b); }"],
            "_babel_div": [
                "static double _babel_div(double a, double b) {",
                "    if (b == 0) { throw new ArithmeticException(\"cannot divide by zero\"); }",
                "    return _babel_finite(a / b);",
                "}",
            ],
            "_babel_pow": [
                "static double _babel_pow(double a, double b) {",
                "    if (a == 0 && b < 0) { throw new ArithmeticException(\"cannot divide by zero (zero to a negative power)\"); }",
                "    double r = Math.pow(a, b);",
                "    if (Double.isNaN(r)) { throw new ArithmeticException(\"that power has no real-number answer\"); }",
                "    return _babel_finite(r);",
                "}",
            ],
            "_babel_mod_i": [
                "static long _babel_mod_i(long a, long b) {",
                "    if (b == 0) { throw new ArithmeticException(\"cannot divide by zero (remainder by zero)\"); }",
                "    if (b == -1) { return 0; }",
                "    return Math.floorMod(a, b);",
                "}",
            ],
            "_babel_fmod": [
                "static double _babel_fmod(double a, double b) {",
                "    if (b == 0) { throw new ArithmeticException(\"cannot divide by zero (remainder by zero)\"); }",
                "    double r = a % b;",
                "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
                "}",
            ],
            "_babel_concat_list": [
                "static <T> ArrayList<T> _babel_concat_list(ArrayList<T> a, ArrayList<T> b) {",
                "    ArrayList<T> r = new ArrayList<T>(a);",
                "    r.addAll(b);",
                "    return r;",
                "}",
            ],
            "_babel_to_int": [
                "static long _babel_to_int(double v) {",
                "    if (v != Math.rint(v) || v < -9223372036854775808.0 || v >= 9223372036854775808.0) { throw _babel_overflow(); }",
                "    return (long) v;",
                "}",
            ],
            "_babel_range": [
                "static ArrayList<Long> _babel_range(long start, long end, long step) {",
                "    ArrayList<Long> values = new ArrayList<Long>();",
                "    if (step == 0) { throw new IllegalArgumentException(\"RANGE step cannot be 0\"); }",
                "    for (long v = start; step > 0 ? v <= end : v >= end; ) { values.add(v); if (step > 0 ? v > end - step : v < end - step) { break; } v += step; }",
                "    return values;",
                "}",
            ],
            "MEM_NEW": ["static ArrayList<Long> MEM_NEW(long size) { ArrayList<Long> b = new ArrayList<Long>(); for (long i = 0; i < size; i++) { b.add(0L); } return b; }"],
            "MEM_SET": ["static long MEM_SET(ArrayList<Long> b, long i, long v) { b.set((int) i, v); return v; }"],
        }

    def params_code(self, info: FuncInfo) -> str:
        return ", ".join(f"{self.tn(p[1])} {self.name(p[0])}" for p in info.params)

    def emit_function(self, info: FuncInfo) -> None:
        self.scope = info
        self.w(f"static {self.tn(info.ret)} {self.name(info.name)}({self.params_code(info)}) {{")
        self.level += 1
        self.locals_of(info)
        self.block(info.node.body)
        self.level -= 1
        self.w("}")

    def emit_class(self, cls: Any) -> None:
        self.w(f"static class {cls.name} {{")
        self.level += 1
        for fname, ft in cls.fields.items():
            self.w(f"{self.tn(ft)} {self.name(fname)} = {self.default(ft)};")
        if cls.init:
            self.scope = cls.init
            self.w(f"{cls.name}({self.params_code(cls.init)}) {{")
            self.level += 1
            self.locals_of(cls.init)
            self.block(cls.init.node.body)
            self.level -= 1
            self.w("}")
        for m in cls.methods.values():
            self.scope = m
            self.w(f"{self.tn(m.ret)} {self.name(m.name)}({self.params_code(m)}) {{")
            self.level += 1
            self.locals_of(m)
            self.block(m.node.body)
            self.level -= 1
            self.w("}")
        self.level -= 1
        self.w("}")

    # statements
    def s_SetIndexStmt(self, s: Any) -> None:
        base = tree(s.name)
        bt = self.tt(base)
        value = tree(s.expr)
        elem = bt[1] if is_list(bt) else INT
        self.w(f"_babel_set({self.expr(base)}, {self.expr(tree(s.index))}, {self.val(value, elem)});")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        self.w(f"{self.expr(target)}.add({self.val(value, elem)});")

    def print_line(self, code: str) -> None:
        self.w(f"System.out.println({code});")

    def show(self, code: str, t: Any) -> str:
        return code if t == STRING else f"_babel_text({code})"

    def for_each(self, var: str, vt: Any, it: tuple, own: bool = True) -> None:
        # A snapshot: appending in the body does not extend the loop.
        holder, tmp = self.tmp("it"), self.tmp("x")
        lt = self.tt(it)
        self.w(f"{self.tn(lt)} {holder} = new ArrayList<{self.boxed(lt[1])}>({self.expr(it)});")
        self.w(f"for ({self.boxed(vt)} {tmp} : {holder}) {{")
        self.level += 1
        self.w(f"{var} = {tmp};")

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(double) ({code})"
        if dst == INT and src == FLOAT:
            return f"_babel_to_int({code})"
        return code

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_babel_add_i", "-": "_babel_sub_i", "*": "_babel_mul_i"}[op] + f"({a}, {b})"
        a = f"(double) ({a})" if lt == INT else a
        b = f"(double) ({b})" if rt == INT else b
        return {"+" : "_babel_add_f", "-": "_babel_sub_f", "*": "_babel_mul_f"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_babel_neg_i({a})"

    def int64_min(self) -> str:
        return "Long.MIN_VALUE"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        return f"_babel_concat_list({a}, {b})"

    # expressions
    def x_num(self, n: tuple) -> str:
        if isinstance(n[1], int) and abs(n[1]) > 2 ** 63 - 1:
            raise CodegenError(f"whole number {n[1]} does not fit in signed 64 bits")
        return f"{n[1]}L" if isinstance(n[1], int) else repr(n[1])

    def x_list(self, n: tuple) -> str:
        t = self.tt(n)
        elem = t[1]
        items = ", ".join(self.val(e, elem) for e in n[1])
        if not n[1]:
            return f"new ArrayList<{self.boxed(elem)}>()"
        return f"new ArrayList<{self.boxed(elem)}>(Arrays.asList({items}))"

    def x_len(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return f"_babel_len({self.expr(n[1])})"
        return f"((long) {self.expr(n[1])}.size())"

    def x_range(self, n: tuple) -> str:
        step = self.expr(n[3]) if n[3] is not None else "1"
        return f"_babel_range({self.expr(n[1])}, {self.expr(n[2])}, {step})"

    def x_index(self, n: tuple) -> str:
        bt = self.tt(n[1])
        if bt == STRING:
            return f"_babel_char({self.expr(n[1])}, {self.expr(n[2])})"
        elem = bt[1]
        cast = {INT: "(long) ", FLOAT: "(double) ", BOOL: "(boolean) "}.get(elem, "")
        return f"({cast}_babel_get({self.expr(n[1])}, {self.expr(n[2])}))"

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        args = [self.val(a, p[1]) for a, p in zip(n[2], params)]
        return f"new {n[1]}({', '.join(args)})"

    def concat(self, parts: list) -> str:
        return "(" + " + ".join(code if t == STRING else self.show(code, t) for code, t in parts) + ")"

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        lt = self.tt(left)
        if lt == STRING and op in ("==", "!=", "<", "<=", ">", ">="):
            a, b = self.expr(left), self.expr(right)
            if op == "==":
                return f"{a}.equals({b})"
            if op == "!=":
                return f"(!{a}.equals({b}))"
            return f"({a}.compareTo({b}) {op} 0)"
        return super().compare(op, left, right)

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"{seq}.contains({item})"

    def str_contains(self, text: str, part: str) -> str:
        return f"{text}.contains({part})"

    def list_eq_codes(self, left: tuple, a: str, b: str) -> str:
        return f"{a}.equals({b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_babel_div((double) ({a}), (double) ({b}))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_mod_i({a}, {b})"
        return f"_babel_fmod((double) ({a}), (double) ({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_pow_i({a}, {b})"
        return f"_babel_pow((double) ({a}), (double) ({b}))"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        if fname == "MEM_NEW":
            return f"MEM_NEW({a[0]})"
        if fname == "MEM_GET":
            return f"((long) {a[0]}.get((int) ({a[1]})))"
        if fname == "MEM_SET":
            return f"MEM_SET({a[0]}, {a[1]}, {a[2]})"
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        if fname in ("abs", "min", "max"):
            return f"Math.{fname}({', '.join(a)})"
        return super().call_builtin(fname, args)


# ===========================================================================
# C++
# ===========================================================================

class CppEmitter(CLike):
    ext = "cpp"
    self_name = "this"
    sequencing = True
    reserved = {
        "alignas", "and", "asm", "auto", "bool", "break", "case", "catch", "char", "class", "const", "continue",
        "default", "delete", "do", "double", "else", "enum", "explicit", "export", "extern", "false", "float", "for",
        "friend", "goto", "if", "inline", "int", "long", "mutable", "namespace", "new", "not", "operator", "or",
        "private", "protected", "public", "register", "return", "short", "signed", "sizeof", "static", "struct",
        "switch", "template", "this", "throw", "true", "try", "typedef", "typename", "union", "unsigned", "using",
        "virtual", "void", "volatile", "while", "xor", "main", "std", "string", "vector", "cout", "endl", "min",
        "max", "abs", "pow", "floor", "round", "time", "rand", "exp", "log", "sin", "cos", "tan", "sqrt", "div",
    } | LIBC_NAMES

    def __init__(self, program: Any):
        super().__init__(program)
        self._tmp = 0

    def tmp(self, prefix: str) -> str:
        self._tmp += 1
        return f"_{prefix}{self._tmp}"

    # Lists and objects are shared references (std::shared_ptr), like Python.
    def tn(self, t: Any) -> str:
        if t == INT:
            return "long long"
        if t == FLOAT:
            return "double"
        if t == STRING:
            return "std::string"
        if t == BOOL:
            return "bool"
        if t == VOID:
            return "void"
        if is_list(t):
            return f"std::shared_ptr<std::vector<{self.tn(t[1])}>>"
        if is_obj(t):
            return f"std::shared_ptr<{t[1]}>"
        return "int"

    def default(self, t: Any) -> str:
        if t == INT:
            return "0"
        if t == FLOAT:
            return "0.0"
        if t == STRING:
            return 'std::string("")'
        if t == BOOL:
            return "false"
        if is_list(t):
            return f"std::make_shared<std::vector<{self.tn(t[1])}>>()"
        return "nullptr"

    def str_lit(self, value: str) -> str:
        return f"std::string({super().str_lit(value)})"

    def generate(self) -> str:
        for cls in self.ty.classes.values():
            self.w(f"class {cls.name};")
        for info in self.ty.funcs.values():
            self.w(f"{self.tn(info.ret)} {self.name(info.name)}({self.params_code(info)});")
        self.w()
        for name, t in self.ty.main.vars.items():
            self.w(f"{self.tn(t)} {self.name(name)} = {self.default(t)};")
        self.w()
        for cls in self.ty.classes.values():
            self.emit_class(cls)
            self.w()
        for info in self.ty.funcs.values():
            self.emit_function(info)
            self.w()
        self.scope = self.ty.main
        self.w("int main() {")
        self.level += 1
        self.block(self.top_level())
        self.w("return 0;")
        self.level -= 1
        self.w("}")
        body = "\n".join(self.out).rstrip()
        head = [f"#include {inc}" for inc in ("<iostream>", "<string>", "<vector>", "<memory>", "<cmath>", "<cstdio>", "<cstdlib>", "<algorithm>")]
        helpers = self.gate(self.helper_defs(), body)
        return "\n".join(head + [""] + helpers + [""]) + "\n" + body + "\n"

    def helper_defs(self) -> dict[str, list[str]]:
        return {
            "_babel_text": [
                "std::string _babel_text(const std::string& v) { return v; }",
                "std::string _babel_text(bool v) { return v ? \"true\" : \"false\"; }",
                "std::string _babel_text(int v) { return std::to_string(v); }",
                "std::string _babel_text(long long v) { return std::to_string(v); }",
                "std::string _babel_text(double v) {",
                "    if (v == std::floor(v) && std::fabs(v) < 1e15) { return std::to_string((long long) v); }",
                "    char buf[40];",
                "    for (int p = 1; p <= 17; p++) { snprintf(buf, sizeof buf, \"%.*g\", p, v); if (std::strtod(buf, nullptr) == v) { break; } }",
                "    return std::string(buf);",
                "}",
                "template <class T> std::string _babel_text(const std::shared_ptr<std::vector<T>>& v) {",
                "    std::string s = \"[\";",
                "    for (size_t i = 0; i < v->size(); i++) { if (i > 0) { s += \", \"; } s += _babel_text((*v)[i]); }",
                "    return s + \"]\";",
                "}",
            ],
            "_babel_len": ["long long _babel_len(const std::string& s) { long long n = 0; for (unsigned char c : s) { if ((c & 0xC0) != 0x80) { n++; } } return n; }"],
            "_babel_char": [
                "std::string _babel_char(const std::string& s, long long i) {",
                "    long long total = _babel_len(s);",
                "    if (i < 0) { i += total; }",
                "    if (i < 0 || i >= total) { std::cerr << \"text position out of range\" << std::endl; std::exit(1); }",
                "    size_t p = 0;",
                "    for (long long n = -1; p < s.size(); p++) { if (((unsigned char) s[p] & 0xC0) != 0x80 && ++n == i) { break; } }",
                "    size_t q = p + 1;",
                "    while (q < s.size() && ((unsigned char) s[q] & 0xC0) == 0x80) { q++; }",
                "    return s.substr(p, q - p);",
                "}",
            ],
            "_babel_die": [
                "[[noreturn]] void _babel_die(const char* message) { std::cerr << message << std::endl; std::exit(1); }",
            ],
            "_babel_add_i": ["long long _babel_add_i(long long a, long long b) { long long r; if (__builtin_add_overflow(a, b, &r)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
            "_babel_sub_i": ["long long _babel_sub_i(long long a, long long b) { long long r; if (__builtin_sub_overflow(a, b, &r)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
            "_babel_mul_i": ["long long _babel_mul_i(long long a, long long b) { long long r; if (__builtin_mul_overflow(a, b, &r)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
            "_babel_neg_i": ["long long _babel_neg_i(long long a) { if (a == (-9223372036854775807LL - 1)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return -a; }"],
            "_babel_abs_i": ["long long _babel_abs_i(long long a) { return a < 0 ? _babel_neg_i(a) : a; }"],
            "_babel_pow_i": [
                "long long _babel_pow_i(long long a, long long b) {",
                "    if (a == 0) { return b == 0 ? 1 : 0; }",
                "    if (a == 1) { return 1; }",
                "    if (a == -1) { return b % 2 == 0 ? 1 : -1; }",
                "    long long r = 1;",
                "    for (long long i = 0; i < b; i++) { r = _babel_mul_i(r, a); }",
                "    return r;",
                "}",
            ],
            "_babel_finite": [
                "double _babel_finite(double v) {",
                "    if (!std::isfinite(v)) { _babel_die(\"number too large: decimal result is not finite\"); }",
                "    return v;",
                "}",
            ],
            "_babel_add_f": ["double _babel_add_f(double a, double b) { return _babel_finite(a + b); }"],
            "_babel_sub_f": ["double _babel_sub_f(double a, double b) { return _babel_finite(a - b); }"],
            "_babel_mul_f": ["double _babel_mul_f(double a, double b) { return _babel_finite(a * b); }"],
            "_babel_div": [
                "double _babel_div(double a, double b) {",
                "    if (b == 0) { _babel_die(\"cannot divide by zero\"); }",
                "    return _babel_finite(a / b);",
                "}",
            ],
            "_babel_pow": [
                "double _babel_pow(double a, double b) {",
                "    if (a == 0 && b < 0) { _babel_die(\"cannot divide by zero (zero to a negative power)\"); }",
                "    double r = std::pow(a, b);",
                "    if (std::isnan(r)) { _babel_die(\"that power has no real-number answer\"); }",
                "    return _babel_finite(r);",
                "}",
            ],
            "_babel_mod": [
                "long long _babel_mod(long long a, long long b) {",
                "    if (b == 0) { _babel_die(\"cannot divide by zero (remainder by zero)\"); }",
                "    if (b == -1) { return 0; }",
                "    return ((a % b) + b) % b;",
                "}",
                "double _babel_mod(double a, double b) {",
                "    if (b == 0) { _babel_die(\"cannot divide by zero (remainder by zero)\"); }",
                "    double r = std::fmod(a, b);",
                "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
                "}",
            ],
            "_babel_concat_list": [
                "template <class T> std::shared_ptr<std::vector<T>> _babel_concat_list(const std::shared_ptr<std::vector<T>>& a, const std::shared_ptr<std::vector<T>>& b) {",
                "    auto r = std::make_shared<std::vector<T>>(*a);",
                "    r->insert(r->end(), b->begin(), b->end());",
                "    return r;",
                "}",
            ],
            "_babel_to_int": [
                "long long _babel_to_int(double v) {",
                "    if (v != std::floor(v) || v < -9223372036854775808.0 || v >= 9223372036854775808.0) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); }",
                "    return (long long) v;",
                "}",
            ],
            "_babel_range": [
                "std::shared_ptr<std::vector<long long>> _babel_range(long long start, long long end, long long step) {",
                "    auto values = std::make_shared<std::vector<long long>>();",
                "    if (step == 0) { std::cerr << \"RANGE step cannot be 0\" << std::endl; std::exit(1); }",
                "    for (long long v = start; step > 0 ? v <= end : v >= end; ) { values->push_back(v); if (step > 0 ? (unsigned long long) end - (unsigned long long) v < (unsigned long long) step : (unsigned long long) v - (unsigned long long) end < (unsigned long long) -step) { break; } v += step; }",
                "    return values;",
                "}",
            ],
            "MEM_NEW": ["std::shared_ptr<std::vector<long long>> MEM_NEW(long long size) { return std::make_shared<std::vector<long long>>(size, 0); }"],
            "MEM_SET": ["long long MEM_SET(const std::shared_ptr<std::vector<long long>>& b, long long i, long long v) { b->at(i) = v; return v; }"],
            "_babel_at": [
                "template <class T> typename std::vector<T>::reference _babel_at(const std::shared_ptr<std::vector<T>>& v, long long i) { return v->at(i < 0 ? (long long) v->size() + i : i); }",
            ],
            "_babel_eq": [
                "template <class T> bool _babel_eq(const T& a, const T& b) { return a == b; }",
                "template <class T> bool _babel_eq(const std::shared_ptr<std::vector<T>>& a, const std::shared_ptr<std::vector<T>>& b) {",
                "    if (a->size() != b->size()) { return false; }",
                "    for (size_t i = 0; i < a->size(); i++) { if (!_babel_eq(T((*a)[i]), T((*b)[i]))) { return false; } }",
                "    return true;",
                "}",
            ],
            "_babel_contains": [
                "template <class T> bool _babel_contains(const std::shared_ptr<std::vector<T>>& v, const T& x) { for (const auto& e : *v) { if (_babel_eq(e, x)) { return true; } } return false; }",
            ],
        }

    def params_code(self, info: FuncInfo) -> str:
        return ", ".join(f"{self.tn(p[1])} {self.name(p[0])}" for p in info.params)

    def emit_function(self, info: FuncInfo) -> None:
        self.scope = info
        self.w(f"{self.tn(info.ret)} {self.name(info.name)}({self.params_code(info)}) {{")
        self.level += 1
        self.locals_of(info)
        self.block(info.node.body)
        self.level -= 1
        self.w("}")

    def emit_class(self, cls: Any) -> None:
        self.w(f"class {cls.name} {{")
        self.w("public:")
        self.level += 1
        for fname, ft in cls.fields.items():
            self.w(f"{self.tn(ft)} {self.name(fname)} = {self.default(ft)};")
        if not cls.init or cls.init.params:
            self.w(f"{cls.name}() {{}}")
        if cls.init:
            self.scope = cls.init
            self.w(f"{cls.name}({self.params_code(cls.init)}) {{")
            self.level += 1
            self.locals_of(cls.init)
            self.block(cls.init.node.body)
            self.level -= 1
            self.w("}")
        for m in cls.methods.values():
            self.scope = m
            self.w(f"{self.tn(m.ret)} {self.name(m.name)}({self.params_code(m)}) {{")
            self.level += 1
            self.locals_of(m)
            self.block(m.node.body)
            self.level -= 1
            self.w("}")
        self.level -= 1
        self.w("};")

    def s_SetIndexStmt(self, s: Any) -> None:
        base = tree(s.name)
        value = tree(s.expr)
        bt = self.tt(base)
        elem = bt[1] if is_list(bt) else INT
        items = [(base, None), (tree(s.index), INT), (value, elem)]
        self.w(self.sequenced(items, lambda c: f"_babel_at({c[0]}, {c[1]}) = {c[2]}") + ";")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        items = [(target, None), (value, elem)]
        self.w(self.sequenced(items, lambda c: f"{c[0]}->push_back({c[1]})") + ";")

    def print_line(self, code: str) -> None:
        self.w(f"std::cout << {code} << std::endl;")

    def show(self, code: str, t: Any) -> str:
        return code if t == STRING else f"_babel_text({code})"

    def for_each(self, var: str, vt: Any, it: tuple, own: bool = True) -> None:
        # A snapshot copy: appending in the body does not extend the loop.
        holder, tmp = self.tmp("it"), self.tmp("x")
        lt = self.tt(it)
        self.w(f"std::vector<{self.tn(lt[1])}> {holder} = *{self.expr(it)};")
        self.w(f"for ({self.tn(vt)} {tmp} : {holder}) {{")
        self.level += 1
        self.w(f"{var} = {tmp};")

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(double)({code})"
        if dst == INT and src == FLOAT:
            return f"_babel_to_int({code})"
        return code

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_babel_add_i", "-": "_babel_sub_i", "*": "_babel_mul_i"}[op] + f"({a}, {b})"
        a = f"(double)({a})" if lt == INT else a
        b = f"(double)({b})" if rt == INT else b
        return {"+" : "_babel_add_f", "-": "_babel_sub_f", "*": "_babel_mul_f"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_babel_neg_i({a})"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        return f"_babel_concat_list({a}, {b})"

    def x_list(self, n: tuple) -> str:
        t = self.tt(n)
        elem = t[1]
        inner = f"std::vector<{self.tn(elem)}>"
        if not n[1]:
            return f"std::make_shared<{inner}>()"
        items = [(e, elem) for e in n[1]]
        return self.sequenced(items, lambda c: f"std::make_shared<{inner}>({inner}{{{', '.join(c)}}})")

    def x_num(self, n: tuple) -> str:
        if isinstance(n[1], int) and abs(n[1]) > 2 ** 63 - 1:
            raise CodegenError(f"whole number {n[1]} does not fit in signed 64 bits")
        return f"{n[1]}LL" if isinstance(n[1], int) else repr(n[1])

    def x_len(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return f"_babel_len({self.expr(n[1])})"
        return f"((long long) {self.expr(n[1])}->size())"

    def x_range(self, n: tuple) -> str:
        step = self.expr(n[3]) if n[3] is not None else "1"
        return f"_babel_range({self.expr(n[1])}, {self.expr(n[2])}, {step})"

    def x_index(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return self.sequenced([(n[1], None), (n[2], INT)], lambda c: f"_babel_char({c[0]}, {c[1]})")
        return self.sequenced([(n[1], None), (n[2], INT)], lambda c: f"_babel_at({c[0]}, {c[1]})")

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        items = [(a, p[1]) for a, p in zip(n[2], params)]
        return self.sequenced(items, lambda c: f"std::make_shared<{n[1]}>({', '.join(c)})")

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}->{self.name(n[2])}"

    def attr_code(self, base_code: str, field: str) -> str:
        return f"{base_code}->{self.name(field)}"

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        info = self.ty.classes[bt[1]].methods[method]
        items = [(base, None)] + [(a, p[1]) for a, p in zip(args, info.params)]
        return self.sequenced(items, lambda c: f"{c[0]}->{self.name(method)}({', '.join(c[1:])})")

    def concat(self, parts: list) -> str:
        return "(" + " + ".join(code if t == STRING else self.show(code, t) for code, t in parts) + ")"

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"_babel_contains({seq}, static_cast<{self.tn(seq_type[1])}>({item}))"

    def str_contains(self, text: str, part: str) -> str:
        return f"({text}.find({part}) != std::string::npos)"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_babel_div((double)({a}), (double)({b}))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_mod({a}, {b})"
        return f"_babel_mod((double)({a}), (double)({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_pow_i({a}, {b})"
        return f"_babel_pow((double)({a}), (double)({b}))"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        items = [(x, None) for x in args]
        if fname == "MEM_NEW":
            return f"MEM_NEW({a[0]})"
        if fname == "MEM_GET":
            return self.sequenced_codes(items, a, lambda c: f"{c[0]}->at({c[1]})")
        if fname == "MEM_SET":
            return self.sequenced_codes(items, a, lambda c: f"MEM_SET({c[0]}, {c[1]}, {c[2]})")
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        if fname == "abs":
            return f"_babel_abs_i({a[0]})" if self.tt(args[0]) == INT else f"std::abs({a[0]})"
        if fname in ("min", "max"):
            return self.sequenced_codes(items, a, lambda c: f"std::{fname}({', '.join(c)})")
        return super().call_builtin(fname, args)


def generate_java(program: Any) -> str:
    return JavaEmitter(program).generate()


def generate_cpp(program: Any) -> str:
    return CppEmitter(program).generate()


# ===========================================================================
# C
# ===========================================================================

_C_HEAD = ['#include <stdbool.h>', '#include <stdio.h>', '#include <stdlib.h>', '#include <string.h>', '#include <math.h>']

_C_HELPERS: dict[str, list[str]] = {
    # Arena: every allocation is registered and freed at exit, so generated
    # programs are leak-clean under LeakSanitizer instead of leaking by design.
    "_babel_alloc": [
        "static void** _babel_arena = NULL;",
        "static size_t _babel_arena_len = 0;",
        "static size_t _babel_arena_cap = 0;",
        "static void _babel_arena_free_all(void) {",
        "    for (size_t i = _babel_arena_len; i > 0; i--) { free(_babel_arena[i - 1]); }",
        "    free(_babel_arena);",
        "}",
        "static void* _babel_alloc(size_t n) {",
        "    void* p = malloc(n ? n : 1);",
        '    if (!p) { fprintf(stderr, "out of memory\\n"); exit(1); }',
        "    if (_babel_arena_len == _babel_arena_cap) {",
        "        _babel_arena_cap = _babel_arena_cap ? _babel_arena_cap * 2 : 64;",
        "        _babel_arena = (void**) realloc(_babel_arena, sizeof(void*) * _babel_arena_cap);",
        '        if (!_babel_arena) { fprintf(stderr, "out of memory\\n"); exit(1); }',
        "        if (_babel_arena_len == 0) { atexit(_babel_arena_free_all); }",
        "    }",
        "    _babel_arena[_babel_arena_len++] = p;",
        "    return p;",
        "}",
        "static void* _babel_calloc(size_t count, size_t size) {",
        "    void* p = _babel_alloc(count * size);",
        "    memset(p, 0, count * size);",
        "    return p;",
        "}",
        "static void* _babel_realloc(void* old, size_t n) {",
        "    if (!old) { return _babel_alloc(n); }",
        "    void* p = realloc(old, n ? n : 1);",
        '    if (!p) { fprintf(stderr, "out of memory\\n"); exit(1); }',
        "    for (size_t i = 0; i < _babel_arena_len; i++) {",
        "        if (_babel_arena[i] == old) { _babel_arena[i] = p; return p; }",
        "    }",
        "    if (_babel_arena_len == _babel_arena_cap) {",
        "        _babel_arena_cap = _babel_arena_cap ? _babel_arena_cap * 2 : 64;",
        "        _babel_arena = (void**) realloc(_babel_arena, sizeof(void*) * _babel_arena_cap);",
        '        if (!_babel_arena) { fprintf(stderr, "out of memory\\n"); exit(1); }',
        "    }",
        "    _babel_arena[_babel_arena_len++] = p;",
        "    return p;",
        "}",
    ],
    "_babel_die": [
        "static void _babel_die(const char* message) { fprintf(stderr, \"%s\\n\", message); exit(1); }",
    ],
    "_babel_add_i": ["static long long _babel_add_i(long long a, long long b) { long long r; if (__builtin_add_overflow(a, b, &r)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
    "_babel_sub_i": ["static long long _babel_sub_i(long long a, long long b) { long long r; if (__builtin_sub_overflow(a, b, &r)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
    "_babel_mul_i": ["static long long _babel_mul_i(long long a, long long b) { long long r; if (__builtin_mul_overflow(a, b, &r)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
    "_babel_neg_i": ["static long long _babel_neg_i(long long a) { if (a == (-9223372036854775807LL - 1)) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return -a; }"],
    "_babel_abs_i": ["static long long _babel_abs_i(long long a) { return a < 0 ? _babel_neg_i(a) : a; }"],
    "_babel_pow_i": [
        "static long long _babel_pow_i(long long a, long long b) {",
        "    if (a == 0) { return b == 0 ? 1 : 0; }",
        "    if (a == 1) { return 1; }",
        "    if (a == -1) { return b % 2 == 0 ? 1 : -1; }",
        "    long long r = 1;",
        "    for (long long i = 0; i < b; i++) { r = _babel_mul_i(r, a); }",
        "    return r;",
        "}",
    ],
    "_babel_finite": [
        "static double _babel_finite(double v) {",
        "    if (!isfinite(v)) { _babel_die(\"number too large: decimal result is not finite\"); }",
        "    return v;",
        "}",
    ],
    "_babel_add_f": ["static double _babel_add_f(double a, double b) { return _babel_finite(a + b); }"],
    "_babel_sub_f": ["static double _babel_sub_f(double a, double b) { return _babel_finite(a - b); }"],
    "_babel_mul_f": ["static double _babel_mul_f(double a, double b) { return _babel_finite(a * b); }"],
    "_babel_div": [
        "static double _babel_div(double a, double b) {",
        "    if (b == 0) { _babel_die(\"cannot divide by zero\"); }",
        "    return _babel_finite(a / b);",
        "}",
    ],
    "_babel_pow": [
        "static double _babel_pow(double a, double b) {",
        "    if (a == 0 && b < 0) { _babel_die(\"cannot divide by zero (zero to a negative power)\"); }",
        "    double r = pow(a, b);",
        "    if (isnan(r)) { _babel_die(\"that power has no real-number answer\"); }",
        "    return _babel_finite(r);",
        "}",
    ],
    "_babel_to_int": [
        "static long long _babel_to_int(double v) {",
        "    if (v != floor(v) || v < -9223372036854775808.0 || v >= 9223372036854775808.0) { _babel_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); }",
        "    return (long long) v;",
        "}",
    ],
    "_babel_dup": ["static char* _babel_dup(const char* s) { size_t n = strlen(s); char* r = (char*) _babel_alloc(n + 1); memcpy(r, s, n + 1); return r; }"],
    "_babel_cat": [
        "static char* _babel_cat(const char* a, const char* b) {",
        "    size_t n = strlen(a), m = strlen(b);",
        "    char* r = (char*) _babel_alloc(n + m + 1);",
        "    memcpy(r, a, n); memcpy(r + n, b, m + 1);",
        "    return r;",
        "}",
    ],
    "_babel_str_int": ['static char* _babel_str_int(long long v) { char buf[32]; snprintf(buf, sizeof buf, "%lld", v); return _babel_dup(buf); }'],
    "_babel_str_bool": ['static char* _babel_str_bool(bool v) { return _babel_dup(v ? "true" : "false"); }'],
    "_babel_str_dbl": [
        "static char* _babel_str_dbl(double v) {",
        "    char buf[64];",
        '    if (v == floor(v) && fabs(v) < 1e15) { snprintf(buf, sizeof buf, "%lld", (long long) v); return _babel_dup(buf); }',
        '    for (int p = 1; p <= 17; p++) { snprintf(buf, sizeof buf, "%.*g", p, v); if (strtod(buf, NULL) == v) { break; } }',
        "    return _babel_dup(buf);",
        "}",
    ],
    "_babel_len": ["static long long _babel_len(const char* s) { long long n = 0; for (; *s; s++) { if (((unsigned char) *s & 0xC0) != 0x80) { n++; } } return n; }"],
    "_babel_char": [
        "static char* _babel_char(const char* s, long long i) {",
        "    long long total = _babel_len(s);",
        "    if (i < 0) { i += total; }",
        '    if (i < 0 || i >= total) { fprintf(stderr, "text position out of range\\n"); exit(1); }',
        "    long long n = -1;",
        "    for (; *s; s++) { if (((unsigned char) *s & 0xC0) != 0x80 && ++n == i) { break; } }",
        "    char buf[8] = { 0 };",
        "    int k = 0;",
        "    do { buf[k++] = *s++; } while (k < 4 && ((unsigned char) *s & 0xC0) == 0x80);",
        "    return _babel_dup(buf);",
        "}",
    ],
    "_babel_mod_i": [
        "static long long _babel_mod_i(long long a, long long b) {",
        "    if (b == 0) { _babel_die(\"cannot divide by zero (remainder by zero)\"); }",
        "    if (b == -1) { return 0; }",
        "    return ((a % b) + b) % b;",
        "}",
    ],
    "_babel_mod_d": [
        "static double _babel_mod_d(double a, double b) {",
        "    if (b == 0) { _babel_die(\"cannot divide by zero (remainder by zero)\"); }",
        "    double r = fmod(a, b);",
        "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
        "}",
    ],
    "BABEL_EQ": ["#define BABEL_EQ(a, b) ((a) == (b))"],
    "BABEL_STR_EQ": ["#define BABEL_STR_EQ(a, b) (strcmp((a), (b)) == 0)"],
    "BABEL_STR_TEXT": ["#define BABEL_STR_TEXT(s) (s)"],
    "BABEL_OBJ_TEXT": ['#define BABEL_OBJ_TEXT(p) _babel_dup("<object>")'],
    "BABEL_LIST": [
        "#define BABEL_LIST(Name, T, TEXT, EQ) \\",
        "    typedef struct { T* data; int len; int cap; } Name; \\",
        "    static Name* Name##_new(void) { return (Name*) _babel_calloc(1, sizeof(Name)); } \\",
        "    static void Name##_push(Name* l, T v) { \\",
        "        if (l->len >= l->cap) { l->cap = l->cap ? l->cap * 2 : 4; l->data = (T*) _babel_realloc(l->data, sizeof(T) * l->cap); } \\",
        "        l->data[l->len++] = v; \\",
        "    } \\",
        "    static Name* Name##_from(T* items, int n) { Name* l = Name##_new(); for (int i = 0; i < n; i++) { Name##_push(l, items[i]); } return l; } \\",
        "    static Name* Name##_concat(Name* a, Name* b) { Name* l = Name##_new(); for (int i = 0; i < a->len; i++) { Name##_push(l, a->data[i]); } for (int i = 0; i < b->len; i++) { Name##_push(l, b->data[i]); } return l; } \\",
        "    static bool Name##_has(Name* l, T x) { for (int i = 0; i < l->len; i++) { if (EQ(l->data[i], x)) { return true; } } return false; } \\",
        "    static T* Name##_at(Name* l, long long i) { if (i < 0) { i += l->len; } if (i < 0 || i >= l->len) { fprintf(stderr, \"list position %lld is out of range\\n\", i); exit(1); } return &l->data[i]; } \\",
        "    static bool Name##_eq(Name* a, Name* b) { if (a->len != b->len) { return false; } for (int i = 0; i < a->len; i++) { if (!EQ(a->data[i], b->data[i])) { return false; } } return true; } \\",
        "    static char* _babel_text_##Name(Name* l) { \\",
        '        char* out = _babel_dup("["); \\',
        "        for (int i = 0; i < l->len; i++) { \\",
        '            if (i > 0) { out = _babel_cat(out, ", "); } \\',
        "            out = _babel_cat(out, TEXT(l->data[i])); \\",
        "        } \\",
        '        return _babel_cat(out, "]"); \\',
        "    }",
    ],
}

_C_RANGE_HELPERS: dict[str, list[str]] = {
    "_babel_range": [
        "static List_int* _babel_range(long long start, long long end, long long step) {",
        "    List_int* l = List_int_new();",
        '    if (step == 0) { fprintf(stderr, "RANGE step cannot be 0\\n"); exit(1); }',
        "    for (long long v = start; step > 0 ? v <= end : v >= end; ) { List_int_push(l, v); if (step > 0 ? (unsigned long long) end - (unsigned long long) v < (unsigned long long) step : (unsigned long long) v - (unsigned long long) end < (unsigned long long) -step) { break; } v += step; }",
        "    return l;",
        "}",
    ],
    "MEM_NEW": ["static List_int* MEM_NEW(long long n) { List_int* l = List_int_new(); for (long long i = 0; i < n; i++) { List_int_push(l, 0); } return l; }"],
    "MEM_GET": ["static long long MEM_GET(List_int* b, long long i) { if (i < 0 || i >= b->len) { fprintf(stderr, \"MEM_GET position %lld is out of range\\n\", i); exit(1); } return b->data[i]; }"],
    "MEM_SET": ["static long long MEM_SET(List_int* b, long long i, long long v) { if (i < 0 || i >= b->len) { fprintf(stderr, \"MEM_SET position %lld is out of range\\n\", i); exit(1); } b->data[i] = v; return v; }"],
}


class CEmitter(CLike):
    # Lists and objects are heap pointers, so they are shared like in Python.
    ext = "c"
    self_name = "self"
    sequencing = True
    reserved = {
        "auto", "break", "case", "char", "const", "continue", "default", "do", "double", "else", "enum", "extern",
        "float", "for", "goto", "if", "inline", "int", "long", "register", "restrict", "return", "short", "signed",
        "sizeof", "static", "struct", "switch", "typedef", "union", "unsigned", "void", "volatile", "while", "bool",
        "true", "false", "main", "abs", "pow", "floor", "fabs", "exit", "free", "malloc", "printf", "puts", "round",
        "time", "rand", "exp", "log", "sin", "cos", "tan", "sqrt", "div", "index", "remove", "rename", "signal",
        "min", "max", "data", "len", "cap",
    } | LIBC_NAMES

    def __init__(self, program: Any):
        super().__init__(program)
        self._tmp = 0
        self.lists: dict[str, tuple[str, str, str]] = {}   # name -> (C element type, text fn, eq macro)

    def tmp(self, prefix: str) -> str:
        self._tmp += 1
        return f"_{prefix}{self._tmp}"

    def lname(self, t: Any) -> str:
        # The C list type for a Babel list type; registers it (inner lists first).
        elem = t[1]
        if elem == INT:
            name, text, eq = "List_int", "_babel_str_int", "BABEL_EQ"
        elif elem == FLOAT:
            name, text, eq = "List_double", "_babel_str_dbl", "BABEL_EQ"
        elif elem == BOOL:
            name, text, eq = "List_bool", "_babel_str_bool", "BABEL_EQ"
        elif elem == STRING:
            name, text, eq = "List_str", "BABEL_STR_TEXT", "BABEL_STR_EQ"
        elif is_list(elem):
            inner = self.lname(elem)
            name, text, eq = f"List_of_{inner[5:]}", f"_babel_text_{inner}", f"{inner}_eq"
        elif is_obj(elem):
            name, text, eq = f"List_{elem[1]}", "BABEL_OBJ_TEXT", "BABEL_EQ"
        else:
            raise CodegenError("this kind of list is not supported on the C target")
        if name not in self.lists:
            self.lists[name] = (self.tn(elem), text, eq)
        return name

    ln = lname

    def tn(self, t: Any) -> str:
        if t == INT:
            return "long long"
        if t == FLOAT:
            return "double"
        if t == STRING:
            return "char*"
        if t == BOOL:
            return "bool"
        if t == VOID:
            return "void"
        if is_list(t):
            return f"{self.lname(t)}*"
        if is_obj(t):
            return f"{t[1]}*"
        return "int"

    def default(self, t: Any) -> str:
        if t == INT:
            return "0"
        if t == FLOAT:
            return "0.0"
        if t == STRING:
            return '""'
        if t == BOOL:
            return "false"
        if is_list(t):
            return f"{self.lname(t)}_new()"
        return "NULL"

    def generate(self) -> str:
        for cls in self.ty.classes.values():
            self.w(f"struct {cls.name} {{")
            for fname, ft in cls.fields.items():
                self.w(f"    {self.tn(ft)} {self.name(fname)};")
            if not cls.fields:
                self.w("    int _unused;")
            self.w("};")
        self.w()
        protos: list[str] = []
        for cls in self.ty.classes.values():
            ctor = self.params_code(cls.init) if cls.init and cls.init.params else "void"
            protos.append(f"{cls.name}* {cls.name}_new({ctor});")
            for m in cls.methods.values():
                protos.append(f"{self.tn(m.ret)} {cls.name}_{self.name(m.name)}({cls.name}* self{', ' + self.params_code(m) if m.params else ''});")
        for info in self.ty.funcs.values():
            protos.append(f"{self.tn(info.ret)} {self.name(info.name)}({self.params_code(info) or 'void'});")
        for p in protos:
            self.w(p)
        self.w()
        globals_to_init: list[tuple[str, Any]] = []
        for name, t in self.ty.main.vars.items():
            if is_list(t):
                self.w(f"{self.tn(t)} {self.name(name)} = NULL;")
                globals_to_init.append((name, t))
            else:
                self.w(f"{self.tn(t)} {self.name(name)} = {self.default(t)};")
        self.w()
        for cls in self.ty.classes.values():
            self.emit_class(cls)
        for info in self.ty.funcs.values():
            self.scope = info
            self.w(f"{self.tn(info.ret)} {self.name(info.name)}({self.params_code(info) or 'void'}) {{")
            self.level += 1
            self.locals_of(info)
            self.block(info.node.body)
            self.level -= 1
            self.w("}")
            self.w()
        self.scope = self.ty.main
        self.w("int main(void) {")
        self.level += 1
        for name, t in globals_to_init:
            self.w(f"{self.name(name)} = {self.default(t)};")
        self.block(self.top_level())
        self.w("return 0;")
        self.level -= 1
        self.w("}")
        body = "\n".join(self.out).rstrip()
        if re.search(r"\b(_babel_range|MEM_NEW|MEM_GET|MEM_SET)\b", body):
            self.lname(("list", INT))
        defs = [f"BABEL_LIST({name}, {ctype}, {text}, {eq})" for name, (ctype, text, eq) in self.lists.items()]
        used = body + "\n" + "\n".join(defs) + ("\nBABEL_LIST _babel_alloc" if defs else "")
        if "_babel_calloc" in body:
            used += "\n_babel_alloc"
        scalar = {n: h for n, h in _C_HELPERS.items()}
        scalar_lines = self.gate(scalar, used)
        range_lines = self.gate(_C_RANGE_HELPERS, body)
        typedefs = [f"typedef struct {cls.name} {cls.name};" for cls in self.ty.classes.values()]
        head = _C_HEAD + [""] + scalar_lines + [""] + typedefs + [""] + defs + [""] + range_lines
        return "\n".join(head) + "\n\n" + body + "\n"

    def params_code(self, info: FuncInfo) -> str:
        return ", ".join(f"{self.tn(p[1])} {self.name(p[0])}" for p in info.params)

    def decl_local(self, name: str, t: Any) -> None:
        self.w(f"{self.tn(t)} {self.name(name)} = {self.default(t)};")

    def temp_decl(self, name: str, t: Any) -> str:
        return f"{self.tn(t)} {name} = {self.default(t)};"

    def emit_class(self, cls: Any) -> None:
        init = cls.init
        self.scope = init if init else self.ty.main
        self.w(f"{cls.name}* {cls.name}_new({self.params_code(init) if init and init.params else 'void'}) {{")
        self.level += 1
        self.w(f"{cls.name}* self = ({cls.name}*) _babel_calloc(1, sizeof({cls.name}));")
        for fname, ft in cls.fields.items():
            if ft == STRING or is_list(ft):
                self.w(f"self->{self.name(fname)} = {self.default(ft)};")
        if init:
            self.locals_of(init)
            self.block(init.node.body)
        self.w("return self;")
        self.level -= 1
        self.w("}")
        self.w()
        for m in cls.methods.values():
            self.scope = m
            self.w(f"{self.tn(m.ret)} {cls.name}_{self.name(m.name)}({cls.name}* self{', ' + self.params_code(m) if m.params else ''}) {{")
            self.level += 1
            self.locals_of(m)
            self.block(m.node.body)
            self.level -= 1
            self.w("}")
            self.w()

    def s_ReturnStmt(self, s: Any) -> None:
        if self.scope.cls and self.scope.name.lower() in ("init", "constructor"):
            self.w("return self;")
            return
        super().s_ReturnStmt(s)

    def s_SetIndexStmt(self, s: Any) -> None:
        base = tree(s.name)
        value = tree(s.expr)
        bt = self.tt(base)
        elem = bt[1] if is_list(bt) else INT
        items = [(base, None), (tree(s.index), INT), (value, elem)]
        self.w(self.sequenced(items, lambda c: f"*{self.lname(bt)}_at({c[0]}, {c[1]}) = {c[2]}") + ";")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        items = [(target, None), (value, elem)]
        self.w(self.sequenced(items, lambda c: f"{self.lname(bt)}_push({c[0]}, {c[1]})") + ";")

    def print_line(self, code: str) -> None:
        self.w(f'printf("%s\\n", {code});')

    def show(self, code: str, t: Any) -> str:
        if t == STRING:
            return code
        if t == INT:
            return f"_babel_str_int({code})"
        if t == FLOAT:
            return f"_babel_str_dbl({code})"
        if t == BOOL:
            return f"_babel_str_bool({code})"
        if is_list(t):
            return f"_babel_text_{self.lname(t)}({code})"
        raise CodegenError("this value cannot be printed on the C target")

    def for_each(self, var: str, vt: Any, it: tuple, own: bool = True) -> None:
        # The length is captured once: appending in the body does not
        # extend the loop (the interpreter iterates a snapshot).
        holder, idx, count = self.tmp("it"), self.tmp("i"), self.tmp("count")
        lt = self.tt(it)
        self.w(f"{self.tn(lt)} {holder} = {self.expr(it)};")
        self.w(f"int {count} = {holder}->len;")
        self.w(f"for (int {idx} = 0; {idx} < {count}; {idx}++) {{")
        self.level += 1
        self.w(f"{var} = {holder}->data[{idx}];")

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(double)({code})"
        if dst == INT and src == FLOAT:
            return f"_babel_to_int({code})"
        return code

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_babel_add_i", "-": "_babel_sub_i", "*": "_babel_mul_i"}[op] + f"({a}, {b})"
        a = f"(double)({a})" if lt == INT else a
        b = f"(double)({b})" if rt == INT else b
        return {"+" : "_babel_add_f", "-": "_babel_sub_f", "*": "_babel_mul_f"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_babel_neg_i({a})"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        return f"{self.lname(lt)}_concat({a}, {b})"

    def x_num(self, n: tuple) -> str:
        if isinstance(n[1], int) and abs(n[1]) > 2 ** 63 - 1:
            raise CodegenError(f"whole number {n[1]} does not fit in signed 64 bits")
        return f"{n[1]}LL" if isinstance(n[1], int) else repr(n[1])

    def x_list(self, n: tuple) -> str:
        t = self.tt(n)
        if not n[1]:
            return f"{self.lname(t)}_new()"
        elem = t[1]
        items = [(e, elem) for e in n[1]]
        return self.sequenced(items, lambda c: f"{self.lname(t)}_from(({self.tn(elem)}[]){{{', '.join(c)}}}, {len(n[1])})")

    def x_len(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return f"_babel_len({self.expr(n[1])})"
        return f"({self.expr(n[1])}->len)"

    def x_range(self, n: tuple) -> str:
        self.lname(("list", INT))
        step = self.expr(n[3]) if n[3] is not None else "1"
        return f"_babel_range({self.expr(n[1])}, {self.expr(n[2])}, {step})"

    def x_index(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return self.sequenced([(n[1], None), (n[2], INT)], lambda c: f"_babel_char({c[0]}, {c[1]})")
        return self.sequenced([(n[1], None), (n[2], INT)],
                              lambda c: f"(*{self.lname(self.tt(n[1]))}_at({c[0]}, {c[1]}))")

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        items = [(a, p[1]) for a, p in zip(n[2], params)]
        return self.sequenced(items, lambda c: f"{n[1]}_new({', '.join(c)})")

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}->{self.name(n[2])}"

    def attr_code(self, base_code: str, field: str) -> str:
        return f"{base_code}->{self.name(field)}"

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        info = self.ty.classes[bt[1]].methods[method]
        items = [(base, None)] + [(a, p[1]) for a, p in zip(args, info.params)]
        return self.sequenced(items, lambda c: f"{bt[1]}_{self.name(method)}({', '.join(c)})")

    def concat(self, parts: list) -> str:
        pieces = [code if t == STRING else self.show(code, t) for code, t in parts]
        out = pieces[0]
        for piece in pieces[1:]:
            out = f"_babel_cat({out}, {piece})"
        return out

    def compare_codes(self, op: str, left: tuple, a: str, right: tuple, b: str) -> str:
        lt = self.tt(left)
        if lt == STRING and op in ("==", "!=", "<", "<=", ">", ">="):
            return f"(strcmp({a}, {b}) {op} 0)"
        return super().compare_codes(op, left, a, right, b)

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"{self.lname(seq_type)}_has({seq}, {item})"

    def str_contains(self, text: str, part: str) -> str:
        return f"(strstr({text}, {part}) != NULL)"

    def list_eq_codes(self, left: tuple, a: str, b: str) -> str:
        return f"{self.lname(self.tt(left))}_eq({a}, {b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_babel_div((double)({a}), (double)({b}))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_mod_i({a}, {b})"
        return f"_babel_mod_d((double)({a}), (double)({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_pow_i({a}, {b})"
        return f"_babel_pow((double)({a}), (double)({b}))"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        items = [(x, None) for x in args]
        if fname == "MEM_NEW":
            self.lname(("list", INT))
            return f"MEM_NEW({a[0]})"
        if fname == "MEM_GET":
            self.lname(("list", INT))
            return self.sequenced_codes(items, a, lambda c: f"MEM_GET({c[0]}, {c[1]})")
        if fname == "MEM_SET":
            return self.sequenced_codes(items, a, lambda c: f"MEM_SET({c[0]}, {c[1]}, {c[2]})")
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        t = self.tt(args[0])
        if fname == "abs":
            return f"({'fabs' if t == FLOAT else '_babel_abs_i'}({a[0]}))"
        if fname in ("min", "max"):
            op = "<" if fname == "min" else ">"
            return self.sequenced_codes(items, a, lambda c: f"(({c[0]}) {op} ({c[1]}) ? ({c[0]}) : ({c[1]}))")
        return super().call_builtin(fname, args)


def generate_c(program: Any) -> str:
    return CEmitter(program).generate()
