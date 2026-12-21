"""Java, C++ and C targets (typed). See unilingua_codegen.py for the shared walker."""

from __future__ import annotations

import re
from typing import Any

from unilingua_codegen import CodegenError, Emitter, is_list, is_obj
from unilingua_typer import BOOL, FLOAT, INT, NUMBER, STRING, VOID, FuncInfo, finalize, tree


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

    def concat_own_first(self, parts: list) -> str:
        return self.concat(parts)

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
        et = self.tt(node)
        if t == BOOL or et == BOOL:
            raise CodegenError("true/false is not a number: += needs numbers")
        if t == NUMBER or et == NUMBER:
            code = self.coerce(self.num_bin("+", self.name(s.name), t, self.expr(node), et), NUMBER, t)
        elif t in (INT, FLOAT) and et in (INT, FLOAT):
            result = FLOAT if FLOAT in (t, et) else INT
            code = self.coerce(self.arith("+", self.name(s.name), t, self.expr(node), et), result, t)
        elif t == STRING or et == STRING:
            code = self.coerce(self.concat_own_first([(self.name(s.name), t), (self.expr(node), et)]), STRING, t)
        elif is_list(t) and is_list(et):
            code = self.coerce(self.list_concat(self.name(s.name), self.expr(node), t), et, t)
        else:
            code = self.bad_value(self.expr(node), t, self._bad_msg(et, t))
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
            start_code, end_code = self.val(start, INT), self.val(end, INT)
            self.w(f"{self.tn(INT)} {lo} = {start_code};")
            self.w(f"{self.tn(INT)} {hi} = {end_code};")
            cmp = "<=" if step > 0 else ">="
            guard = self.loop_guard(counter, hi, step)
            self.w(f"{self.tn(BOOL)} {done} = false;")
            self.w(f"for ({self.tn(INT)} {counter} = {lo}; !{done} && {counter} {cmp} {hi}; "
                   f"{done} = {guard}, {counter} = {done} ? {counter} : {counter} + ({self.step_code(step)})) {{")
            self.level += 1
            self.w(f"{var} = {self.coerce(counter, INT, vt)};")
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
        if self.tt(n[1]) != BOOL:
            raise CodegenError("NOT needs a true/false value")
        return f"(!{self.expr(n[1])})"

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"({a} {op} {b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"((double)({a}) / (double)({b}))"

    # NUMBER: a tagged whole-or-decimal value (see unilingua_typer).
    def _wrap_num(self, code: str, t: Any) -> str:
        if t == INT:
            return f"_unilingua_num_i({code})"
        if t == FLOAT:
            return f"_unilingua_num_f({code})"
        return code

    def num_from_int(self, code: str) -> str:
        return f"_unilingua_num_i({code})"

    def num_from_float(self, code: str) -> str:
        return f"_unilingua_num_f({code})"

    def num_to_int(self, code: str) -> str:
        return f"_unilingua_num_to_int({code})"

    def num_to_float(self, code: str) -> str:
        return f"_unilingua_num_to_float({code})"

    def int_to_float(self, code: str) -> str:
        return f"(double) ({code})"

    def num_bin(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        wa, wb = self._wrap_num(a, lt), self._wrap_num(b, rt)
        if op == "/":
            return self.div(f"_unilingua_num_to_float({wa})", FLOAT, f"_unilingua_num_to_float({wb})", FLOAT)
        name = {"+": "_unilingua_num_add", "-": "_unilingua_num_sub", "*": "_unilingua_num_mul",
                "%": "_unilingua_num_mod", "**": "_unilingua_num_pow"}[op]
        return f"{name}({wa}, {wb})"

    def num_compare(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"(_unilingua_num_cmp({self._wrap_num(a, lt)}, {self._wrap_num(b, rt)}) {op} 0)"

    def num_neg(self, a: str) -> str:
        return f"_unilingua_num_neg({a})"

    def num_abs(self, a: str) -> str:
        return f"_unilingua_num_abs({a})"

    def num_minmax(self, fname: str, codes: list, types: list) -> str:
        out = self._wrap_num(codes[0], types[0])
        for code, t in zip(codes[1:], types[1:]):
            out = f"_unilingua_num_{fname}({out}, {self._wrap_num(code, t)})"
        return out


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
        # Unsigned difference: hi - counter cannot overflow in unsigned
        # arithmetic, even at the 64-bit boundaries (Round 6 R5-01).
        if step > 0:
            return f"(Long.compareUnsigned({hi} - {counter}, {step}L) < 0)"
        magnitude = "Long.MIN_VALUE" if step == -(2 ** 63) else f"{-step}L"
        return f"(Long.compareUnsigned({counter} - {hi}, {magnitude}) < 0)"

    def tn(self, t: Any) -> str:
        if t == INT:
            return "long"
        if t == FLOAT:
            return "double"
        if t == NUMBER:
            return "_UnilinguaNumber"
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
        if t == NUMBER:
            return "_unilingua_num_i(0)"
        if t == NUMBER:
            return "_unilingua_num_i(0)"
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
            "_unilingua_text": [
                "static String _unilingua_text(Object v) {",
                "    if (v instanceof _UnilinguaNumber) { _UnilinguaNumber n = (_UnilinguaNumber) v; return n.isInt ? String.valueOf(n.i) : _unilingua_text(n.f); }",
                "    if (v instanceof Double) { double d = (Double) v; if (d == Math.rint(d) && Math.abs(d) < 1e15) { return String.valueOf((long) d); } return String.valueOf(d); }",
                "    if (v instanceof ArrayList) {",
                "        StringBuilder b = new StringBuilder(\"[\");",
                "        ArrayList<?> items = (ArrayList<?>) v;",
                "        for (int i = 0; i < items.size(); i++) { if (i > 0) { b.append(\", \"); } b.append(_unilingua_text(items.get(i))); }",
                "        return b.append(\"]\").toString();",
                "    }",
                "    return String.valueOf(v);",
                "}",
            ],
            "_unilingua_len": ["static long _unilingua_len(String s) { return s.codePointCount(0, s.length()); }"],
            "_unilingua_char": ["static String _unilingua_char(String s, long i) { if (i < 0) { i += s.codePointCount(0, s.length()); } return new String(Character.toChars(s.codePointAt(s.offsetByCodePoints(0, (int) i)))); }"],
            "_unilingua_get": ["static <T> T _unilingua_get(ArrayList<T> l, long i) { return l.get((int) (i < 0 ? l.size() + i : i)); }"],
            "_unilingua_set": ["static <T> void _unilingua_set(ArrayList<T> l, long i, T v) { l.set((int) (i < 0 ? l.size() + i : i), v); }"],
            "_unilingua_overflow": [
                "static ArithmeticException _unilingua_overflow() { return new ArithmeticException(\"whole number overflow: whole numbers must fit in signed 64 bits\"); }",
            ],
            "_unilingua_add_i": ["static long _unilingua_add_i(long a, long b) { try { return Math.addExact(a, b); } catch (ArithmeticException e) { throw _unilingua_overflow(); } }"],
            "_unilingua_sub_i": ["static long _unilingua_sub_i(long a, long b) { try { return Math.subtractExact(a, b); } catch (ArithmeticException e) { throw _unilingua_overflow(); } }"],
            "_unilingua_mul_i": ["static long _unilingua_mul_i(long a, long b) { try { return Math.multiplyExact(a, b); } catch (ArithmeticException e) { throw _unilingua_overflow(); } }"],
            "_unilingua_neg_i": ["static long _unilingua_neg_i(long a) { try { return Math.negateExact(a); } catch (ArithmeticException e) { throw _unilingua_overflow(); } }"],
            "_unilingua_abs_i": ["static long _unilingua_abs_i(long a) { return a < 0 ? _unilingua_neg_i(a) : a; }"],
            "_unilingua_pow_i": [
                "static long _unilingua_pow_i(long a, long b) {",
                "    if (a == 0) { return b == 0 ? 1 : 0; }",
                "    if (a == 1) { return 1; }",
                "    if (a == -1) { return b % 2 == 0 ? 1 : -1; }",
                "    long r = 1;",
                "    for (long i = 0; i < b; i++) { r = _unilingua_mul_i(r, a); }",
                "    return r;",
                "}",
            ],
            "_unilingua_finite": [
                "static double _unilingua_finite(double v) {",
                "    if (!Double.isFinite(v)) { throw new ArithmeticException(\"number too large: decimal result is not finite\"); }",
                "    return v;",
                "}",
            ],
            "_unilingua_add_f": ["static double _unilingua_add_f(double a, double b) { return _unilingua_finite(a + b); }"],
            "_unilingua_sub_f": ["static double _unilingua_sub_f(double a, double b) { return _unilingua_finite(a - b); }"],
            "_unilingua_mul_f": ["static double _unilingua_mul_f(double a, double b) { return _unilingua_finite(a * b); }"],
            "_unilingua_div": [
                "static double _unilingua_div(double a, double b) {",
                "    if (b == 0) { throw new ArithmeticException(\"cannot divide by zero\"); }",
                "    return _unilingua_finite(a / b);",
                "}",
            ],
            "_unilingua_pow": [
                "static double _unilingua_pow(double a, double b) {",
                "    if (a == 0 && b < 0) { throw new ArithmeticException(\"cannot divide by zero (zero to a negative power)\"); }",
                "    double r = Math.pow(a, b);",
                "    if (Double.isNaN(r)) { throw new ArithmeticException(\"that power has no real-number answer\"); }",
                "    return _unilingua_finite(r);",
                "}",
            ],
            "_unilingua_mod_i": [
                "static long _unilingua_mod_i(long a, long b) {",
                "    if (b == 0) { throw new ArithmeticException(\"cannot divide by zero (remainder by zero)\"); }",
                "    if (b == -1) { return 0; }",
                "    return Math.floorMod(a, b);",
                "}",
            ],
            "_unilingua_fmod": [
                "static double _unilingua_fmod(double a, double b) {",
                "    if (b == 0) { throw new ArithmeticException(\"cannot divide by zero (remainder by zero)\"); }",
                "    double r = a % b;",
                "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
                "}",
            ],
            "_unilingua_concat_list": [
                "static <T> ArrayList<T> _unilingua_concat_list(ArrayList<T> a, ArrayList<T> b) {",
                "    ArrayList<T> r = new ArrayList<T>(a);",
                "    r.addAll(b);",
                "    return r;",
                "}",
            ],
            "_unilingua_to_int": [
                "static long _unilingua_to_int(double v) {",
                "    if (v != Math.rint(v) || v < -9223372036854775808.0 || v >= 9223372036854775808.0) { throw _unilingua_overflow(); }",
                "    return (long) v;",
                "}",
            ],
            "_unilingua_range": [
                "static ArrayList<Long> _unilingua_range(long start, long end, long step) {",
                "    ArrayList<Long> values = new ArrayList<Long>();",
                "    if (step == 0) { throw new IllegalArgumentException(\"RANGE step cannot be 0\"); }",
                "    for (long v = start; step > 0 ? v <= end : v >= end; ) { values.add(v); if (step > 0 ? Long.compareUnsigned(end - v, step) < 0 : Long.compareUnsigned(v - end, -step) < 0) { break; } v += step; }",
                "    return values;",
                "}",
            ],
            "MEM_NEW": ["static ArrayList<Long> MEM_NEW(long size) { if (size < 0) { throw new IllegalArgumentException(\"MEM_NEW size cannot be negative\"); } ArrayList<Long> b = new ArrayList<Long>(); for (long i = 0; i < size; i++) { b.add(0L); } return b; }"],
            "MEM_SET": ["static long MEM_SET(ArrayList<Long> b, long i, long v) { if (i < 0 || i >= b.size()) { throw new IndexOutOfBoundsException(\"MEM_SET position \" + i + \" is out of range\"); } b.set((int) i, v); return v; }"],
            "_unilingua_bad": ["static <T> T _unilingua_bad(Object v, String message) { throw new IllegalArgumentException(message); }"],
            "_unilingua_false": ["static <T, U> boolean _unilingua_false(T a, U b) { return false; }"],
            "_UnilinguaNumber": [
                "// A `number`: whole or decimal, decided at runtime (int ** int).",
                "static class _UnilinguaNumber {",
                "    final long i; final double f; final boolean isInt;",
                "    _UnilinguaNumber(long i) { this.i = i; this.f = i; this.isInt = true; }",
                "    _UnilinguaNumber(double f) { this.i = 0; this.f = f; this.isInt = false; }",
                "    public boolean equals(Object o) { return o instanceof _UnilinguaNumber && _unilingua_num_cmp(this, (_UnilinguaNumber) o) == 0; }",
                "    public int hashCode() { return Double.hashCode(isInt ? (double) i : f); }",
                "}",
                "static _UnilinguaNumber _unilingua_num_i(long v) { return new _UnilinguaNumber(v); }",
                "static _UnilinguaNumber _unilingua_num_f(double v) { return new _UnilinguaNumber(v); }",
                "static long _unilingua_num_to_int(_UnilinguaNumber v) { if (!v.isInt) { throw new IllegalArgumentException(\"type error: expected a whole number but got a decimal (annotations are enforced, not converted)\"); } return v.i; }",
                "static double _unilingua_num_to_float(_UnilinguaNumber v) { return v.isInt ? (double) v.i : v.f; }",
                "static int _unilingua_num_cmp(_UnilinguaNumber a, _UnilinguaNumber b) {",
                "    if (a.isInt && b.isInt) { return Long.compare(a.i, b.i); }",
                "    if (!a.isInt && !b.isInt) { return Double.compare(a.f, b.f); }",
                "    if (a.isInt) { return _unilingua_num_cmp_int_float(a.i, b.f); }",
                "    return -_unilingua_num_cmp_int_float(b.i, a.f);",
                "}",
                "static int _unilingua_num_cmp_int_float(long i, double f) {",
                "    if (f >= 9223372036854775808.0) { return -1; }",
                "    if (f < -9223372036854775808.0) { return 1; }",
                "    if (f == Math.rint(f)) { return Long.compare(i, (long) f); }",
                "    return i <= (long) Math.floor(f) ? -1 : 1;",
                "}",
                "static _UnilinguaNumber _unilingua_num_add(_UnilinguaNumber a, _UnilinguaNumber b) { return a.isInt && b.isInt ? _unilingua_num_i(_unilingua_add_i(a.i, b.i)) : _unilingua_num_f(_unilingua_add_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "static _UnilinguaNumber _unilingua_num_sub(_UnilinguaNumber a, _UnilinguaNumber b) { return a.isInt && b.isInt ? _unilingua_num_i(_unilingua_sub_i(a.i, b.i)) : _unilingua_num_f(_unilingua_sub_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "static _UnilinguaNumber _unilingua_num_mul(_UnilinguaNumber a, _UnilinguaNumber b) { return a.isInt && b.isInt ? _unilingua_num_i(_unilingua_mul_i(a.i, b.i)) : _unilingua_num_f(_unilingua_mul_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "static _UnilinguaNumber _unilingua_num_mod(_UnilinguaNumber a, _UnilinguaNumber b) { return a.isInt && b.isInt ? _unilingua_num_i(_unilingua_mod_i(a.i, b.i)) : _unilingua_num_f(_unilingua_fmod(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "static _UnilinguaNumber _unilingua_num_pow(_UnilinguaNumber a, _UnilinguaNumber b) {",
                "    if (a.isInt && b.isInt) {",
                "        if (b.i >= 0) { return _unilingua_num_i(_unilingua_pow_i(a.i, b.i)); }",
                "        return _unilingua_num_f(_unilingua_pow((double) a.i, (double) b.i));",
                "    }",
                "    return _unilingua_num_f(_unilingua_pow(_unilingua_num_to_float(a), _unilingua_num_to_float(b)));",
                "}",
                "static _UnilinguaNumber _unilingua_num_neg(_UnilinguaNumber a) { return a.isInt ? _unilingua_num_i(_unilingua_neg_i(a.i)) : _unilingua_num_f(_unilingua_finite(-a.f)); }",
                "static _UnilinguaNumber _unilingua_num_abs(_UnilinguaNumber a) { return a.isInt ? _unilingua_num_i(_unilingua_abs_i(a.i)) : _unilingua_num_f(Math.abs(a.f)); }",
                "static _UnilinguaNumber _unilingua_num_min(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) <= 0 ? a : b; }",
                "static _UnilinguaNumber _unilingua_num_max(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) >= 0 ? a : b; }",
            ],
            "_unilingua_list_map": ["static <T, U> ArrayList<T> _unilingua_list_map(ArrayList<U> v, java.util.function.Function<U, T> f) { ArrayList<T> r = new ArrayList<T>(); for (U x : v) { r.add(f.apply(x)); } return r; }"],
            "_unilingua_list_to_double": ["static ArrayList<Double> _unilingua_list_to_double(ArrayList<Long> v) { ArrayList<Double> r = new ArrayList<Double>(); for (Long x : v) { r.add((double) x); } return r; }"],
            "_unilingua_list_to_number_i": ["static ArrayList<_UnilinguaNumber> _unilingua_list_to_number_i(ArrayList<Long> v) { ArrayList<_UnilinguaNumber> r = new ArrayList<_UnilinguaNumber>(); for (Long x : v) { r.add(_unilingua_num_i(x)); } return r; }"],
            "_unilingua_list_to_number_f": ["static ArrayList<_UnilinguaNumber> _unilingua_list_to_number_f(ArrayList<Double> v) { ArrayList<_UnilinguaNumber> r = new ArrayList<_UnilinguaNumber>(); for (Double x : v) { r.add(_unilingua_num_f(x)); } return r; }"],
            "_unilingua_list_number_to_int": ["static ArrayList<Long> _unilingua_list_number_to_int(ArrayList<_UnilinguaNumber> v) { ArrayList<Long> r = new ArrayList<Long>(); for (_UnilinguaNumber x : v) { r.add(_unilingua_num_to_int(x)); } return r; }"],
            "_unilingua_list_number_to_double": ["static ArrayList<Double> _unilingua_list_number_to_double(ArrayList<_UnilinguaNumber> v) { ArrayList<Double> r = new ArrayList<Double>(); for (_UnilinguaNumber x : v) { r.add(_unilingua_num_to_float(x)); } return r; }"],
            "_unilingua_list_builtins": [
                "static long _unilingua_sum_int(ArrayList<Long> xs) { long t = 0; for (long v : xs) { t = _unilingua_add_i(t, v); } return t; }",
                "static double _unilingua_sum_float(ArrayList<Double> xs) { double t = 0; for (double v : xs) { t = _unilingua_add_f(t, v); } return t; }",
                "static _UnilinguaNumber _unilingua_sum_number(ArrayList<_UnilinguaNumber> xs) { _UnilinguaNumber t = _unilingua_num_i(0); for (_UnilinguaNumber v : xs) { t = _unilingua_num_add(t, v); } return t; }",
                "static long _unilingua_min_int(ArrayList<Long> xs) { if (xs.isEmpty()) { throw new IllegalArgumentException(\"min() of an empty list\"); } long m = xs.get(0); for (long v : xs) { if (v < m) { m = v; } } return m; }",
                "static long _unilingua_max_int(ArrayList<Long> xs) { if (xs.isEmpty()) { throw new IllegalArgumentException(\"max() of an empty list\"); } long m = xs.get(0); for (long v : xs) { if (v > m) { m = v; } } return m; }",
                "static double _unilingua_min_float(ArrayList<Double> xs) { if (xs.isEmpty()) { throw new IllegalArgumentException(\"min() of an empty list\"); } double m = xs.get(0); for (double v : xs) { if (v < m) { m = v; } } return m; }",
                "static double _unilingua_max_float(ArrayList<Double> xs) { if (xs.isEmpty()) { throw new IllegalArgumentException(\"max() of an empty list\"); } double m = xs.get(0); for (double v : xs) { if (v > m) { m = v; } } return m; }",
                "static _UnilinguaNumber _unilingua_min_number(ArrayList<_UnilinguaNumber> xs) { if (xs.isEmpty()) { throw new IllegalArgumentException(\"min() of an empty list\"); } _UnilinguaNumber m = xs.get(0); for (_UnilinguaNumber v : xs) { m = _unilingua_num_min(m, v); } return m; }",
                "static _UnilinguaNumber _unilingua_max_number(ArrayList<_UnilinguaNumber> xs) { if (xs.isEmpty()) { throw new IllegalArgumentException(\"max() of an empty list\"); } _UnilinguaNumber m = xs.get(0); for (_UnilinguaNumber v : xs) { m = _unilingua_num_max(m, v); } return m; }",
            ],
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
        self.w(f"_unilingua_set({self.expr(base)}, {self.val(tree(s.index), INT)}, {self.val(value, elem)});")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        self.w(f"{self.expr(target)}.add({self.val(value, elem)});")

    def print_line(self, code: str) -> None:
        self.w(f"System.out.println({code});")

    def show(self, code: str, t: Any) -> str:
        return code if t == STRING else f"_unilingua_text({code})"

    def for_each(self, var: str, vt: Any, it: tuple, own: bool = True) -> None:
        # A snapshot: appending in the body does not extend the loop.
        holder, tmp = self.tmp("it"), self.tmp("x")
        lt = self.tt(it)
        self.w(f"{self.tn(lt)} {holder} = new ArrayList<{self.boxed(lt[1])}>({self.expr(it)});")
        self.w(f"for ({self.boxed(lt[1])} {tmp} : {holder}) {{")
        self.level += 1
        self.w(f"{var} = {self.coerce(tmp, lt[1], vt)};")

    def bad_value(self, code: str, dst: Any, msg: str) -> str:
        return f"_unilingua_bad({code}, {self.str_lit(msg)})"

    def list_coerce(self, code: str, src: Any, dst: Any) -> str:
        se, de = src[1], dst[1]
        conv = {(INT, FLOAT): "_unilingua_list_to_double", (INT, NUMBER): "_unilingua_list_to_number_i",
                (FLOAT, NUMBER): "_unilingua_list_to_number_f", (NUMBER, INT): "_unilingua_list_number_to_int",
                (NUMBER, FLOAT): "_unilingua_list_number_to_double"}.get((se, de))
        if conv:
            return f"{conv}({code})"
        if is_list(se) and is_list(de):
            inner = self.coerce("x", se, de)
            return f"_unilingua_list_map({code}, x -> {inner})"
        return self.bad_value(code, dst, self._bad_msg(src, dst))

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_unilingua_add_i", "-": "_unilingua_sub_i", "*": "_unilingua_mul_i"}[op] + f"({a}, {b})"
        a = f"(double) ({a})" if lt == INT else a
        b = f"(double) ({b})" if rt == INT else b
        return {"+" : "_unilingua_add_f", "-": "_unilingua_sub_f", "*": "_unilingua_mul_f"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_unilingua_neg_i({a})"

    def int64_min(self) -> str:
        return "Long.MIN_VALUE"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        return f"_unilingua_concat_list({a}, {b})"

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
            return f"_unilingua_len({self.expr(n[1])})"
        return f"((long) {self.expr(n[1])}.size())"

    def x_range(self, n: tuple) -> str:
        step = self.val(n[3], INT) if n[3] is not None else "1"
        return f"_unilingua_range({self.val(n[1], INT)}, {self.val(n[2], INT)}, {step})"

    def x_index(self, n: tuple) -> str:
        bt = self.tt(n[1])
        if bt == STRING:
            return f"_unilingua_char({self.expr(n[1])}, {self.val(n[2], INT)})"
        elem = bt[1]
        cast = {INT: "(long) ", FLOAT: "(double) ", BOOL: "(boolean) "}.get(elem, "")
        return f"({cast}_unilingua_get({self.expr(n[1])}, {self.val(n[2], INT)}))"

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        args = [self.val(a, p[1]) for a, p in zip(n[2], params)]
        return f"new {n[1]}({', '.join(args)})"

    def concat(self, parts: list) -> str:
        return "(" + " + ".join(code if t == STRING else self.show(code, t) for code, t in parts) + ")"

    def false_after(self, a: str, b: str) -> str:
        return f"_unilingua_false({a}, {b})"

    def eq_code(self, lt: Any, a: str, rt: Any, b: str) -> str:
        if lt == STRING:
            return f"{a}.equals({b})"
        return super().eq_code(lt, a, rt, b)

    def order_code(self, op: str, lt: Any, a: str, rt: Any, b: str) -> str:
        if lt == STRING:
            return f"({a}.compareTo({b}) {op} 0)"
        return super().order_code(op, lt, a, rt, b)

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        lt = self.tt(left)
        if lt == STRING and self.tt(right) == STRING and op in ("==", "!=", "<", "<=", ">", ">="):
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

    def list_eq_codes(self, left: tuple, a: str, b: str, eq_type: Any = None) -> str:
        return f"{a}.equals({b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_unilingua_div((double) ({a}), (double) ({b}))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_mod_i({a}, {b})"
        return f"_unilingua_fmod((double) ({a}), (double) ({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_pow_i({a}, {b})"
        return f"_unilingua_pow((double) ({a}), (double) ({b}))"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        if fname == "MEM_NEW":
            return f"MEM_NEW({self.val(args[0], INT)})"
        if fname == "MEM_GET":
            return f"((long) {self.expr(args[0])}.get((int) ({self.val(args[1], INT)})))"
        if fname == "MEM_SET":
            return f"MEM_SET({self.expr(args[0])}, {self.val(args[1], INT)}, {self.val(args[2], INT)})"
        a = [self.expr(x) for x in args]
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        if fname == "abs":
            t = self.tt(args[0])
            if t == NUMBER:
                return self.num_abs(a[0])
            return f"_unilingua_abs_i({a[0]})" if t == INT else f"Math.abs({a[0]})"
        if fname == "sum":
            return self.list_builtin(fname, args)
        if fname in ("min", "max"):
            if len(args) == 1 and is_list(self.tt(args[0])):
                return self.list_builtin(fname, args)
        if fname in ("min", "max"):
            types = [self.tt(x) for x in args]
            if NUMBER in types:
                return self.num_minmax(fname, a, types)
            out = a[0]
            for c in a[1:]:
                out = f"Math.{fname}({out}, {c})"
            return out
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
        if t == NUMBER:
            return "_UnilinguaNumber"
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
        if t == NUMBER:
            return "_unilingua_num_i(0)"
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
            "_UnilinguaNumber": [
                "// A `number`: whole or decimal, decided at runtime (int ** int).",
                "// Equality lives in this block, not with the arithmetic helpers:",
                "// membership/equality on array[number] must compile even when no",
                "// number arithmetic is used (Round 4 finding R4-03).",
                "struct _UnilinguaNumber { long long i; double f; bool is_int; };",
                "_UnilinguaNumber _unilingua_num_i(long long v) { return _UnilinguaNumber{v, (double) v, true}; }",
                "_UnilinguaNumber _unilingua_num_f(double v) { return _UnilinguaNumber{0, v, false}; }",
                "int _unilingua_num_cmp_int_float(long long i, double f) {",
                "    if (f >= 9223372036854775808.0) { return -1; }",
                "    if (f < -9223372036854775808.0) { return 1; }",
                "    if (f == std::floor(f)) { long long j = (long long) f; return i < j ? -1 : (i > j ? 1 : 0); }",
                "    return i <= (long long) std::floor(f) ? -1 : 1;",
                "}",
                "int _unilingua_num_cmp(_UnilinguaNumber a, _UnilinguaNumber b) {",
                "    if (a.is_int && b.is_int) { return a.i < b.i ? -1 : (a.i > b.i ? 1 : 0); }",
                "    if (!a.is_int && !b.is_int) { return a.f < b.f ? -1 : (a.f > b.f ? 1 : 0); }",
                "    if (a.is_int) { return _unilingua_num_cmp_int_float(a.i, b.f); }",
                "    return -_unilingua_num_cmp_int_float(b.i, a.f);",
                "}",
                "bool operator==(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) == 0; }",
                "bool operator!=(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) != 0; }",
            ],
            "_unilingua_text": [
                "std::string _unilingua_text(const std::string& v) { return v; }",
                "std::string _unilingua_text(bool v) { return v ? \"true\" : \"false\"; }",
                "std::string _unilingua_text(int v) { return std::to_string(v); }",
                "std::string _unilingua_text(long long v) { return std::to_string(v); }",
                "std::string _unilingua_text(double v) {",
                "    if (v == std::floor(v) && std::fabs(v) < 1e15) { return std::to_string((long long) v); }",
                "    char buf[40];",
                "    for (int p = 1; p <= 17; p++) { snprintf(buf, sizeof buf, \"%.*g\", p, v); if (std::strtod(buf, nullptr) == v) { break; } }",
                "    return std::string(buf);",
                "}",
                "std::string _unilingua_text(_UnilinguaNumber v) { return v.is_int ? _unilingua_text(v.i) : _unilingua_text(v.f); }",
                "template <class T> std::string _unilingua_text(const std::shared_ptr<std::vector<T>>& v) {",
                "    std::string s = \"[\";",
                "    for (size_t i = 0; i < v->size(); i++) { if (i > 0) { s += \", \"; } s += _unilingua_text(T((*v)[i])); }",
                "    return s + \"]\";",
                "}",
            ],
            "_unilingua_len": ["long long _unilingua_len(const std::string& s) { long long n = 0; for (unsigned char c : s) { if ((c & 0xC0) != 0x80) { n++; } } return n; }"],
            "_unilingua_char": [
                "std::string _unilingua_char(const std::string& s, long long i) {",
                "    long long total = _unilingua_len(s);",
                "    if (i < 0) { i += total; }",
                "    if (i < 0 || i >= total) { std::cerr << \"text position out of range\" << std::endl; std::exit(1); }",
                "    size_t p = 0;",
                "    for (long long n = -1; p < s.size(); p++) { if (((unsigned char) s[p] & 0xC0) != 0x80 && ++n == i) { break; } }",
                "    size_t q = p + 1;",
                "    while (q < s.size() && ((unsigned char) s[q] & 0xC0) == 0x80) { q++; }",
                "    return s.substr(p, q - p);",
                "}",
            ],
            "_unilingua_die": [
                "[[noreturn]] void _unilingua_die(const char* message) { std::cerr << message << std::endl; std::exit(1); }",
            ],
            "_unilingua_add_i": ["long long _unilingua_add_i(long long a, long long b) { long long r; if (__builtin_add_overflow(a, b, &r)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
            "_unilingua_sub_i": ["long long _unilingua_sub_i(long long a, long long b) { long long r; if (__builtin_sub_overflow(a, b, &r)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
            "_unilingua_mul_i": ["long long _unilingua_mul_i(long long a, long long b) { long long r; if (__builtin_mul_overflow(a, b, &r)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
            "_unilingua_neg_i": ["long long _unilingua_neg_i(long long a) { if (a == (-9223372036854775807LL - 1)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return -a; }"],
            "_unilingua_abs_i": ["long long _unilingua_abs_i(long long a) { return a < 0 ? _unilingua_neg_i(a) : a; }"],
            "_unilingua_pow_i": [
                "long long _unilingua_pow_i(long long a, long long b) {",
                "    if (a == 0) { return b == 0 ? 1 : 0; }",
                "    if (a == 1) { return 1; }",
                "    if (a == -1) { return b % 2 == 0 ? 1 : -1; }",
                "    long long r = 1;",
                "    for (long long i = 0; i < b; i++) { r = _unilingua_mul_i(r, a); }",
                "    return r;",
                "}",
            ],
            "_unilingua_finite": [
                "double _unilingua_finite(double v) {",
                "    if (!std::isfinite(v)) { _unilingua_die(\"number too large: decimal result is not finite\"); }",
                "    return v;",
                "}",
            ],
            "_unilingua_add_f": ["double _unilingua_add_f(double a, double b) { return _unilingua_finite(a + b); }"],
            "_unilingua_sub_f": ["double _unilingua_sub_f(double a, double b) { return _unilingua_finite(a - b); }"],
            "_unilingua_mul_f": ["double _unilingua_mul_f(double a, double b) { return _unilingua_finite(a * b); }"],
            "_unilingua_div": [
                "double _unilingua_div(double a, double b) {",
                "    if (b == 0) { _unilingua_die(\"cannot divide by zero\"); }",
                "    return _unilingua_finite(a / b);",
                "}",
            ],
            "_unilingua_pow": [
                "double _unilingua_pow(double a, double b) {",
                "    if (a == 0 && b < 0) { _unilingua_die(\"cannot divide by zero (zero to a negative power)\"); }",
                "    double r = std::pow(a, b);",
                "    if (std::isnan(r)) { _unilingua_die(\"that power has no real-number answer\"); }",
                "    return _unilingua_finite(r);",
                "}",
            ],
            "_unilingua_mod": [
                "long long _unilingua_mod(long long a, long long b) {",
                "    if (b == 0) { _unilingua_die(\"cannot divide by zero (remainder by zero)\"); }",
                "    if (b == -1) { return 0; }",
                "    long long r = a % b;",
                "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
                "}",
                "double _unilingua_mod(double a, double b) {",
                "    if (b == 0) { _unilingua_die(\"cannot divide by zero (remainder by zero)\"); }",
                "    double r = std::fmod(a, b);",
                "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
                "}",
            ],
            "_unilingua_num_add": [
                "long long _unilingua_num_to_int(_UnilinguaNumber v) { if (!v.is_int) { _unilingua_die(\"type error: expected a whole number but got a decimal (annotations are enforced, not converted)\"); } return v.i; }",
                "double _unilingua_num_to_float(_UnilinguaNumber v) { return v.is_int ? (double) v.i : v.f; }",
                "_UnilinguaNumber _unilingua_num_add(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_add_i(a.i, b.i)) : _unilingua_num_f(_unilingua_add_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "_UnilinguaNumber _unilingua_num_sub(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_sub_i(a.i, b.i)) : _unilingua_num_f(_unilingua_sub_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "_UnilinguaNumber _unilingua_num_mul(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_mul_i(a.i, b.i)) : _unilingua_num_f(_unilingua_mul_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "_UnilinguaNumber _unilingua_num_mod(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_mod(a.i, b.i)) : _unilingua_num_f(_unilingua_mod(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
                "_UnilinguaNumber _unilingua_num_pow(_UnilinguaNumber a, _UnilinguaNumber b) {",
                "    if (a.is_int && b.is_int) {",
                "        if (b.i >= 0) { return _unilingua_num_i(_unilingua_pow_i(a.i, b.i)); }",
                "        return _unilingua_num_f(_unilingua_pow((double) a.i, (double) b.i));",
                "    }",
                "    return _unilingua_num_f(_unilingua_pow(_unilingua_num_to_float(a), _unilingua_num_to_float(b)));",
                "}",
                "_UnilinguaNumber _unilingua_num_neg(_UnilinguaNumber a) { return a.is_int ? _unilingua_num_i(_unilingua_neg_i(a.i)) : _unilingua_num_f(_unilingua_finite(-a.f)); }",
                "_UnilinguaNumber _unilingua_num_abs(_UnilinguaNumber a) { return a.is_int ? _unilingua_num_i(_unilingua_abs_i(a.i)) : _unilingua_num_f(std::abs(a.f)); }",
                "_UnilinguaNumber _unilingua_num_min(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) <= 0 ? a : b; }",
                "_UnilinguaNumber _unilingua_num_max(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) >= 0 ? a : b; }",
            ],
            "_unilingua_list_convert": [
                "template <class T, class U, class F> std::shared_ptr<std::vector<T>> _unilingua_list_convert(const std::shared_ptr<std::vector<U>>& v, F f) {",
                "    auto r = std::make_shared<std::vector<T>>();",
                "    for (const auto& x : *v) { r->push_back(f(x)); }",
                "    return r;",
                "}",
            ],
            "_unilingua_concat_list": [
                "template <class T> std::shared_ptr<std::vector<T>> _unilingua_concat_list(const std::shared_ptr<std::vector<T>>& a, const std::shared_ptr<std::vector<T>>& b) {",
                "    auto r = std::make_shared<std::vector<T>>(*a);",
                "    r->insert(r->end(), b->begin(), b->end());",
                "    return r;",
                "}",
            ],
            "_unilingua_to_int": [
                "long long _unilingua_to_int(double v) {",
                "    if (v != std::floor(v) || v < -9223372036854775808.0 || v >= 9223372036854775808.0) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); }",
                "    return (long long) v;",
                "}",
            ],
            "_unilingua_range": [
                "std::shared_ptr<std::vector<long long>> _unilingua_range(long long start, long long end, long long step) {",
                "    auto values = std::make_shared<std::vector<long long>>();",
                "    if (step == 0) { std::cerr << \"RANGE step cannot be 0\" << std::endl; std::exit(1); }",
                "    for (long long v = start; step > 0 ? v <= end : v >= end; ) { values->push_back(v); if (step > 0 ? (unsigned long long) end - (unsigned long long) v < (unsigned long long) step : (unsigned long long) v - (unsigned long long) end < (0ULL - (unsigned long long) step)) { break; } v += step; }",
                "    return values;",
                "}",
            ],
            "MEM_NEW": ["std::shared_ptr<std::vector<long long>> MEM_NEW(long long size) { if (size < 0) { _unilingua_die(\"MEM_NEW size cannot be negative\"); } return std::make_shared<std::vector<long long>>(size, 0); }"],
            "MEM_SET": ["long long MEM_SET(const std::shared_ptr<std::vector<long long>>& b, long long i, long long v) { b->at(i) = v; return v; }"],
            "_unilingua_at": [
                "template <class T> typename std::vector<T>::reference _unilingua_at(const std::shared_ptr<std::vector<T>>& v, long long i) { return v->at(i < 0 ? (long long) v->size() + i : i); }",
            ],
            "_unilingua_eq": [
                "template <class T> bool _unilingua_eq(const T& a, const T& b) { return a == b; }",
                "template <class T> bool _unilingua_eq(const std::shared_ptr<std::vector<T>>& a, const std::shared_ptr<std::vector<T>>& b) {",
                "    if (a->size() != b->size()) { return false; }",
                "    for (size_t i = 0; i < a->size(); i++) { if (!_unilingua_eq(T((*a)[i]), T((*b)[i]))) { return false; } }",
                "    return true;",
                "}",
            ],
            "_unilingua_contains": [
                "template <class T> bool _unilingua_contains(const std::shared_ptr<std::vector<T>>& v, const T& x) { for (const auto& e : *v) { if (_unilingua_eq(T(e), x)) { return true; } } return false; }",
            ],
            "_unilingua_list_builtins": [
                "long long _unilingua_sum_int(const std::shared_ptr<std::vector<long long>>& xs) { long long t = 0; for (long long v : *xs) { t = _unilingua_add_i(t, v); } return t; }",
                "double _unilingua_sum_float(const std::shared_ptr<std::vector<double>>& xs) { double t = 0; for (double v : *xs) { t = _unilingua_add_f(t, v); } return t; }",
                "_UnilinguaNumber _unilingua_sum_number(const std::shared_ptr<std::vector<_UnilinguaNumber>>& xs) { _UnilinguaNumber t = _unilingua_num_i(0); for (_UnilinguaNumber v : *xs) { t = _unilingua_num_add(t, v); } return t; }",
                "long long _unilingua_min_int(const std::shared_ptr<std::vector<long long>>& xs) { if (xs->empty()) { _unilingua_die(\"min() of an empty list\"); } long long m = (*xs)[0]; for (long long v : *xs) { if (v < m) { m = v; } } return m; }",
                "long long _unilingua_max_int(const std::shared_ptr<std::vector<long long>>& xs) { if (xs->empty()) { _unilingua_die(\"max() of an empty list\"); } long long m = (*xs)[0]; for (long long v : *xs) { if (v > m) { m = v; } } return m; }",
                "double _unilingua_min_float(const std::shared_ptr<std::vector<double>>& xs) { if (xs->empty()) { _unilingua_die(\"min() of an empty list\"); } double m = (*xs)[0]; for (double v : *xs) { if (v < m) { m = v; } } return m; }",
                "double _unilingua_max_float(const std::shared_ptr<std::vector<double>>& xs) { if (xs->empty()) { _unilingua_die(\"max() of an empty list\"); } double m = (*xs)[0]; for (double v : *xs) { if (v > m) { m = v; } } return m; }",
                "_UnilinguaNumber _unilingua_min_number(const std::shared_ptr<std::vector<_UnilinguaNumber>>& xs) { if (xs->empty()) { _unilingua_die(\"min() of an empty list\"); } _UnilinguaNumber m = (*xs)[0]; for (_UnilinguaNumber v : *xs) { m = _unilingua_num_min(m, v); } return m; }",
                "_UnilinguaNumber _unilingua_max_number(const std::shared_ptr<std::vector<_UnilinguaNumber>>& xs) { if (xs->empty()) { _unilingua_die(\"max() of an empty list\"); } _UnilinguaNumber m = (*xs)[0]; for (_UnilinguaNumber v : *xs) { m = _unilingua_num_max(m, v); } return m; }",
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
        if info.ret_declared and info.ret != VOID:
            self.w(f'_unilingua_die("`{info.name}` ended without RETURN");')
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
            if m.ret_declared and m.ret != VOID:
                self.w(f'_unilingua_die("`{m.name}` ended without RETURN");')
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
        self.w(self.sequenced(items, lambda c: f"_unilingua_at({c[0]}, {c[1]}) = {c[2]}") + ";")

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
        return code if t == STRING else f"_unilingua_text({code})"

    def for_each(self, var: str, vt: Any, it: tuple, own: bool = True) -> None:
        # A snapshot copy: appending in the body does not extend the loop.
        holder, tmp = self.tmp("it"), self.tmp("x")
        lt = self.tt(it)
        self.w(f"std::vector<{self.tn(lt[1])}> {holder} = *{self.expr(it)};")
        self.w(f"for ({self.tn(lt[1])} {tmp} : {holder}) {{")
        self.level += 1
        self.w(f"{var} = {self.coerce(tmp, lt[1], vt)};")

    def bad_value(self, code: str, dst: Any, msg: str) -> str:
        import json as _json
        return f"(({code}), _unilingua_die({_json.dumps(msg)}), {self.default(dst)})"

    def list_coerce(self, code: str, src: Any, dst: Any) -> str:
        se, de = src[1], dst[1]
        conv = {(INT, FLOAT): ("double", "[](long long x) { return (double) x; }"),
                (INT, NUMBER): ("_UnilinguaNumber", "[](long long x) { return _unilingua_num_i(x); }"),
                (FLOAT, NUMBER): ("_UnilinguaNumber", "[](double x) { return _unilingua_num_f(x); }"),
                (NUMBER, INT): ("long long", "[](_UnilinguaNumber x) { return _unilingua_num_to_int(x); }"),
                (NUMBER, FLOAT): ("double", "[](_UnilinguaNumber x) { return _unilingua_num_to_float(x); }")}.get((se, de))
        if conv:
            return f"_unilingua_list_convert<{conv[0]}>({code}, {conv[1]})"
        if is_list(se) and is_list(de):
            inner = self.coerce("x", se, de)
            return f"_unilingua_list_convert<{self.tn(de)}>({code}, []({self.tn(se)} x) {{ return {inner}; }})"
        return self.bad_value(code, dst, self._bad_msg(src, dst))

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_unilingua_add_i", "-": "_unilingua_sub_i", "*": "_unilingua_mul_i"}[op] + f"({a}, {b})"
        a = f"(double)({a})" if lt == INT else a
        b = f"(double)({b})" if rt == INT else b
        return {"+" : "_unilingua_add_f", "-": "_unilingua_sub_f", "*": "_unilingua_mul_f"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_unilingua_neg_i({a})"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        return f"_unilingua_concat_list({a}, {b})"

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
            return f"_unilingua_len({self.expr(n[1])})"
        return f"((long long) {self.expr(n[1])}->size())"

    def x_range(self, n: tuple) -> str:
        step = self.val(n[3], INT) if n[3] is not None else "1"
        return f"_unilingua_range({self.val(n[1], INT)}, {self.val(n[2], INT)}, {step})"

    def x_index(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return self.sequenced([(n[1], None), (n[2], INT)], lambda c: f"_unilingua_char({c[0]}, {c[1]})")
        return self.sequenced([(n[1], None), (n[2], INT)], lambda c: f"_unilingua_at({c[0]}, {c[1]})")

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        items = [(a, p[1]) for a, p in zip(n[2], params)]
        return self.sequenced(items, lambda c: f"std::make_shared<{n[1]}>({', '.join(c)})")

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}->{self.name(n[2])}"

    def concat_own_first(self, parts: list) -> str:
        return self.concat(parts)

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
        return f"_unilingua_contains({seq}, static_cast<{self.tn(seq_type[1])}>({item}))"

    def str_contains(self, text: str, part: str) -> str:
        return f"({text}.find({part}) != std::string::npos)"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_unilingua_div((double)({a}), (double)({b}))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_mod({a}, {b})"
        return f"_unilingua_mod((double)({a}), (double)({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_pow_i({a}, {b})"
        return f"_unilingua_pow((double)({a}), (double)({b}))"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        items = [(x, None) for x in args]
        if fname == "MEM_NEW":
            return f"MEM_NEW({self.val(args[0], INT)})"
        if fname == "MEM_GET":
            items = [(args[0], None), (args[1], INT)]
            codes = [a[0], self.val(args[1], INT)]
            return self.sequenced_codes(items, codes, lambda c: f"{c[0]}->at({c[1]})")
        if fname == "MEM_SET":
            items = [(args[0], None), (args[1], INT), (args[2], INT)]
            codes = [a[0], self.val(args[1], INT), self.val(args[2], INT)]
            return self.sequenced_codes(items, codes, lambda c: f"MEM_SET({c[0]}, {c[1]}, {c[2]})")
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        if fname == "abs":
            t = self.tt(args[0])
            if t == NUMBER:
                return self.num_abs(a[0])
            return f"_unilingua_abs_i({a[0]})" if t == INT else f"std::abs({a[0]})"
        if fname == "sum":
            return self.list_builtin(fname, args)
        if fname in ("min", "max"):
            if len(args) == 1 and is_list(self.tt(args[0])):
                return self.list_builtin(fname, args)
        if fname in ("min", "max"):
            types = [self.tt(x) for x in args]
            if NUMBER in types:
                return self.sequenced_codes(items, a, lambda c: self.num_minmax(fname, c, types))
            if FLOAT in types:
                a = [f"(double)({c})" if t == INT else c for c, t in zip(a, types)]
            def fold(codes):
                out = codes[0]
                for c in codes[1:]:
                    out = f"std::{fname}({out}, {c})"
                return out
            return self.sequenced_codes(items, a, fold)
        return super().call_builtin(fname, args)


def generate_java(program: Any) -> str:
    return JavaEmitter(program).generate()


def generate_cpp(program: Any) -> str:
    return CppEmitter(program).generate()


# ===========================================================================

# ===========================================================================
# C
# ===========================================================================

_C_HEAD = ['#include <stdbool.h>', '#include <stdio.h>', '#include <stdlib.h>', '#include <string.h>', '#include <math.h>']

_C_HELPERS: dict[str, list[str]] = {
    # Arena: every allocation carries an intrusive header (next pointer +
    # size) and is linked into a list in O(1); all are freed at exit, so
    # generated programs are leak-clean under LeakSanitizer. Reallocation
    # copies into a fresh block and leaves the old one registered until
    # exit: no registry search (the old linear scan made allocation-heavy
    # programs quadratic), and aliases to the old buffer stay valid.
    # Retained intermediate buffers from geometric list growth sum to a
    # bounded multiple of the final size.
    "_unilingua_alloc": [
        "typedef struct _UnilinguaAlloc { struct _UnilinguaAlloc* next; size_t size; long refs; size_t len; } _UnilinguaAlloc;",
        "static _UnilinguaAlloc* _unilingua_arena_head = NULL;",
        "static void _unilingua_arena_free_all(void) {",
        "    while (_unilingua_arena_head) { _UnilinguaAlloc* next = _unilingua_arena_head->next; free(_unilingua_arena_head); _unilingua_arena_head = next; }",
        "}",
        "static void* _unilingua_alloc(size_t n) {",
        "    size_t payload = n ? n : 1;",
        "    _UnilinguaAlloc* block = (_UnilinguaAlloc*) malloc(sizeof(_UnilinguaAlloc) + payload);",
        '    if (!block) { fprintf(stderr, "out of memory\\n"); exit(1); }',
        "    block->size = payload;\n    block->refs = 1;\n    block->len = (size_t) -1;",
        "    block->next = _unilingua_arena_head;",
        "    _unilingua_arena_head = block;",
        "    if (!block->next) { atexit(_unilingua_arena_free_all); }",
        "    return (void*) (block + 1);",
        "}",
        "static void* _unilingua_calloc(size_t count, size_t size) {",
        "    void* p = _unilingua_alloc(count * size);",
        "    memset(p, 0, count * size);",
        "    return p;",
        "}",
        "static void* _unilingua_realloc(void* old, size_t n) {",
        "    if (!old) { return _unilingua_alloc(n); }",
        "    _UnilinguaAlloc* old_block = ((_UnilinguaAlloc*) old) - 1;",
        "    void* p = _unilingua_alloc(n);",
        "    memcpy(p, old, old_block->size < n ? old_block->size : n);",
        "    return p;",
        "}",
    ],
    "_unilingua_die": [
        "static void _unilingua_die(const char* message) { fprintf(stderr, \"%s\\n\", message); exit(1); }",
    ],
    "_unilingua_add_i": ["static long long _unilingua_add_i(long long a, long long b) { long long r; if (__builtin_add_overflow(a, b, &r)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
    "_unilingua_sub_i": ["static long long _unilingua_sub_i(long long a, long long b) { long long r; if (__builtin_sub_overflow(a, b, &r)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
    "_unilingua_mul_i": ["static long long _unilingua_mul_i(long long a, long long b) { long long r; if (__builtin_mul_overflow(a, b, &r)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return r; }"],
    "_unilingua_neg_i": ["static long long _unilingua_neg_i(long long a) { if (a == (-9223372036854775807LL - 1)) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); } return -a; }"],
    "_unilingua_abs_i": ["static long long _unilingua_abs_i(long long a) { return a < 0 ? _unilingua_neg_i(a) : a; }"],
    "_unilingua_pow_i": [
        "static long long _unilingua_pow_i(long long a, long long b) {",
        "    if (a == 0) { return b == 0 ? 1 : 0; }",
        "    if (a == 1) { return 1; }",
        "    if (a == -1) { return b % 2 == 0 ? 1 : -1; }",
        "    long long r = 1;",
        "    for (long long i = 0; i < b; i++) { r = _unilingua_mul_i(r, a); }",
        "    return r;",
        "}",
    ],
    "_unilingua_finite": [
        "static double _unilingua_finite(double v) {",
        "    if (!isfinite(v)) { _unilingua_die(\"number too large: decimal result is not finite\"); }",
        "    return v;",
        "}",
    ],
    "_unilingua_add_f": ["static double _unilingua_add_f(double a, double b) { return _unilingua_finite(a + b); }"],
    "_unilingua_sub_f": ["static double _unilingua_sub_f(double a, double b) { return _unilingua_finite(a - b); }"],
    "_unilingua_mul_f": ["static double _unilingua_mul_f(double a, double b) { return _unilingua_finite(a * b); }"],
    "_unilingua_div": [
        "static double _unilingua_div(double a, double b) {",
        "    if (b == 0) { _unilingua_die(\"cannot divide by zero\"); }",
        "    return _unilingua_finite(a / b);",
        "}",
    ],
    "_unilingua_pow": [
        "static double _unilingua_pow(double a, double b) {",
        "    if (a == 0 && b < 0) { _unilingua_die(\"cannot divide by zero (zero to a negative power)\"); }",
        "    double r = pow(a, b);",
        "    if (isnan(r)) { _unilingua_die(\"that power has no real-number answer\"); }",
        "    return _unilingua_finite(r);",
        "}",
    ],
    "_unilingua_to_int": [
        "static long long _unilingua_to_int(double v) {",
        "    if (v != floor(v) || v < -9223372036854775808.0 || v >= 9223372036854775808.0) { _unilingua_die(\"whole number overflow: whole numbers must fit in signed 64 bits\"); }",
        "    return (long long) v;",
        "}",
    ],
    "_UnilinguaNumber": [
        "typedef struct { long long i; double f; bool is_int; } _UnilinguaNumber;",
        "static _UnilinguaNumber _unilingua_num_i(long long v) { _UnilinguaNumber r; r.i = v; r.f = (double) v; r.is_int = true; return r; }",
        "static _UnilinguaNumber _unilingua_num_f(double v) { _UnilinguaNumber r; r.i = 0; r.f = v; r.is_int = false; return r; }",
        "static long long _unilingua_num_to_int(_UnilinguaNumber v) { if (!v.is_int) { _unilingua_die(\"type error: expected a whole number but got a decimal (annotations are enforced, not converted)\"); } return v.i; }",
        "static double _unilingua_num_to_float(_UnilinguaNumber v) { return v.is_int ? (double) v.i : v.f; }",
        "static int _unilingua_num_cmp_int_float(long long i, double f) {",
        "    if (f >= 9223372036854775808.0) { return -1; }",
        "    if (f < -9223372036854775808.0) { return 1; }",
        "    if (f == floor(f)) { long long j = (long long) f; return i < j ? -1 : (i > j ? 1 : 0); }",
        "    return i <= (long long) floor(f) ? -1 : 1;",
        "}",
        "static int _unilingua_num_cmp(_UnilinguaNumber a, _UnilinguaNumber b) {",
        "    if (a.is_int && b.is_int) { return a.i < b.i ? -1 : (a.i > b.i ? 1 : 0); }",
        "    if (!a.is_int && !b.is_int) { return a.f < b.f ? -1 : (a.f > b.f ? 1 : 0); }",
        "    if (a.is_int) { return _unilingua_num_cmp_int_float(a.i, b.f); }",
        "    return -_unilingua_num_cmp_int_float(b.i, a.f);",
        "}",
        "static bool _unilingua_num_eq(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) == 0; }",
    ],
    "_unilingua_dup": [
        "static char* _unilingua_dup(const char* s) { size_t n = strlen(s); char* r = (char*) _unilingua_alloc(n + 1); memcpy(r, s, n + 1); ((_UnilinguaAlloc*) r - 1)->len = n; return r; }",
        # Length of an arena string, cached in its header: measuring a
        # growing frame string with strlen on every append is quadratic
        # even when the copy is not (Round 4 review). Every Unilingua string
        # is an arena block, so the header read is always valid here.
        "static size_t _unilingua_slen(const char* s) { _UnilinguaAlloc* hdr = (_UnilinguaAlloc*) s - 1; if (hdr->len == (size_t) -1) { hdr->len = strlen(s); } return hdr->len; }",
    ],
    # Strings are arena blocks with a refcount in the header. Sharing a
    # string (assignment, argument, field, list element, return) retains
    # it; _unilingua_cat_own may then grow a uniquely-owned string in place
    # (geometric capacity), which keeps frame-building loops
    # `line = line + pixel` linear instead of quadratic. A shared string
    # is never mutated: cat_own copies it first. Every Unilingua string is an
    # arena block (literals are duplicated at emission), so the header
    # read in retain/cat_own is always valid.
    "_unilingua_retain": ["static char* _unilingua_retain(char* s) { ((_UnilinguaAlloc*) s - 1)->refs++; return s; } /* _unilingua_alloc */"],
    "_unilingua_cat": [
        "static char* _unilingua_cat(const char* a, const char* b) {",
        "    size_t n = _unilingua_slen(a), m = _unilingua_slen(b);",
        "    size_t cap = n + m + 1;",
        "    if (cap < 2 * (n + 1)) { cap = 2 * (n + 1); }",
        "    char* r = (char*) _unilingua_alloc(cap);",
        "    memcpy(r, a, n); memcpy(r + n, b, m + 1);",
        "    ((_UnilinguaAlloc*) r - 1)->len = n + m;",
        "    return r;",
        "}",
        "static char* _unilingua_cat_own(char* a, const char* b) {",
        "    size_t n = _unilingua_slen(a), m = _unilingua_slen(b);",
        "    _UnilinguaAlloc* hdr = (_UnilinguaAlloc*) a - 1;",
        "    if (hdr->refs == 1 && hdr->size >= n + m + 1) { memmove(a + n, b, m + 1); hdr->len = n + m; return a; }",
        "    size_t cap = n + m + 1;",
        "    if (cap < 2 * (n + 1)) { cap = 2 * (n + 1); }",
        "    char* r = (char*) _unilingua_alloc(cap);",
        "    memcpy(r, a, n); memcpy(r + n, b, m + 1);",
        "    ((_UnilinguaAlloc*) r - 1)->len = n + m;",
        "    return r;",
        "}",
    ],
    "_unilingua_str_int": ['static char* _unilingua_str_int(long long v) { char buf[32]; snprintf(buf, sizeof buf, "%lld", v); return _unilingua_dup(buf); }'],
    "_unilingua_str_bool": ['static char* _unilingua_str_bool(bool v) { return _unilingua_dup(v ? "true" : "false"); }'],
    "_unilingua_str_dbl": [
        "static char* _unilingua_str_dbl(double v) {",
        "    char buf[64];",
        '    if (v == floor(v) && fabs(v) < 1e15) { snprintf(buf, sizeof buf, "%lld", (long long) v); return _unilingua_dup(buf); }',
        '    for (int p = 1; p <= 17; p++) { snprintf(buf, sizeof buf, "%.*g", p, v); if (strtod(buf, NULL) == v) { break; } }',
        "    return _unilingua_dup(buf);",
        "}",
    ],
    "_unilingua_str_num": [
        "static char* _unilingua_str_num(_UnilinguaNumber v) { return v.is_int ? _unilingua_str_int(v.i) : _unilingua_str_dbl(v.f); }",
    ],
    "_unilingua_len": ["static long long _unilingua_len(const char* s) { long long n = 0; for (; *s; s++) { if (((unsigned char) *s & 0xC0) != 0x80) { n++; } } return n; }"],
    "_unilingua_char": [
        "static char* _unilingua_char(const char* s, long long i) {",
        "    long long total = _unilingua_len(s);",
        "    if (i < 0) { i += total; }",
        '    if (i < 0 || i >= total) { fprintf(stderr, "text position out of range\\n"); exit(1); }',
        "    long long n = -1;",
        "    for (; *s; s++) { if (((unsigned char) *s & 0xC0) != 0x80 && ++n == i) { break; } }",
        "    char buf[8] = { 0 };",
        "    int k = 0;",
        "    do { buf[k++] = *s++; } while (k < 4 && ((unsigned char) *s & 0xC0) == 0x80);",
        "    return _unilingua_dup(buf);",
        "}",
    ],
    "_unilingua_mod_i": [
        "static long long _unilingua_mod_i(long long a, long long b) {",
        "    if (b == 0) { _unilingua_die(\"cannot divide by zero (remainder by zero)\"); }",
        "    if (b == -1) { return 0; }",
        "    long long r = a % b;",
        "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
        "}",
    ],
    "_unilingua_mod_d": [
        "static double _unilingua_mod_d(double a, double b) {",
        "    if (b == 0) { _unilingua_die(\"cannot divide by zero (remainder by zero)\"); }",
        "    double r = fmod(a, b);",
        "    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;",
        "}",
    ],
    "_unilingua_num_add": [
        "static _UnilinguaNumber _unilingua_num_add(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_add_i(a.i, b.i)) : _unilingua_num_f(_unilingua_add_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
        "static _UnilinguaNumber _unilingua_num_sub(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_sub_i(a.i, b.i)) : _unilingua_num_f(_unilingua_sub_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
        "static _UnilinguaNumber _unilingua_num_mul(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_mul_i(a.i, b.i)) : _unilingua_num_f(_unilingua_mul_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
        "static _UnilinguaNumber _unilingua_num_mod(_UnilinguaNumber a, _UnilinguaNumber b) { return a.is_int && b.is_int ? _unilingua_num_i(_unilingua_mod_i(a.i, b.i)) : _unilingua_num_f(_unilingua_mod_d(_unilingua_num_to_float(a), _unilingua_num_to_float(b))); }",
        "static _UnilinguaNumber _unilingua_num_pow(_UnilinguaNumber a, _UnilinguaNumber b) {",
        "    if (a.is_int && b.is_int) {",
        "        if (b.i >= 0) { return _unilingua_num_i(_unilingua_pow_i(a.i, b.i)); }",
        "        return _unilingua_num_f(_unilingua_pow((double) a.i, (double) b.i));",
        "    }",
        "    return _unilingua_num_f(_unilingua_pow(_unilingua_num_to_float(a), _unilingua_num_to_float(b)));",
        "}",
        "static _UnilinguaNumber _unilingua_num_neg(_UnilinguaNumber a) { return a.is_int ? _unilingua_num_i(_unilingua_neg_i(a.i)) : _unilingua_num_f(_unilingua_finite(-a.f)); }",
        "static _UnilinguaNumber _unilingua_num_abs(_UnilinguaNumber a) { return a.is_int ? _unilingua_num_i(_unilingua_abs_i(a.i)) : _unilingua_num_f(fabs(a.f)); }",
        "static _UnilinguaNumber _unilingua_num_min(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) <= 0 ? a : b; }",
        "static _UnilinguaNumber _unilingua_num_max(_UnilinguaNumber a, _UnilinguaNumber b) { return _unilingua_num_cmp(a, b) >= 0 ? a : b; }",
    ],
    "UNILINGUA_LIST_CONVERT": [
        "#define UNILINGUA_LIST_CONVERT(Name, Src, Dst, CONV) \\",
        "    static Dst* Name(Src* v) { Dst* r = Dst##_new(); for (int i = 0; i < v->len; i++) { Dst##_push(r, CONV(v->data[i])); } return r; }",
    ],
    "_unilingua_int_to_double": ["static double _unilingua_int_to_double(long long v) { return (double) v; }"],
    "UNILINGUA_EQ": ["#define UNILINGUA_EQ(a, b) ((a) == (b))"],
    "UNILINGUA_STR_EQ": ["#define UNILINGUA_STR_EQ(a, b) (strcmp((a), (b)) == 0)"],
    "UNILINGUA_STR_TEXT": ["#define UNILINGUA_STR_TEXT(s) (s)"],
    "UNILINGUA_OBJ_TEXT": ['#define UNILINGUA_OBJ_TEXT(p) _unilingua_dup("<object>")'],
    "UNILINGUA_IDENTITY": ["#define UNILINGUA_IDENTITY(x) (x)"],
    "UNILINGUA_LIST": [
        "#define UNILINGUA_LIST(Name, T, TEXT, EQ, RETAIN) \\",
        "    typedef struct { T* data; int len; int cap; } Name; \\",
        "    static Name* Name##_new(void) { return (Name*) _unilingua_calloc(1, sizeof(Name)); } \\",
        "    static void Name##_push(Name* l, T v) { \\",
        "        if (l->len >= l->cap) { l->cap = l->cap ? l->cap * 2 : 4; l->data = (T*) _unilingua_realloc(l->data, sizeof(T) * l->cap); } \\",
        "        l->data[l->len++] = RETAIN(v); \\",
        "    } \\",
        "    static Name* Name##_from(T* items, int n) { Name* l = Name##_new(); for (int i = 0; i < n; i++) { Name##_push(l, items[i]); } return l; } \\",
        "    static Name* Name##_concat(Name* a, Name* b) { Name* l = Name##_new(); for (int i = 0; i < a->len; i++) { Name##_push(l, a->data[i]); } for (int i = 0; i < b->len; i++) { Name##_push(l, b->data[i]); } return l; } \\",
        "    static bool Name##_has(Name* l, T x) { for (int i = 0; i < l->len; i++) { if (EQ(l->data[i], x)) { return true; } } return false; } \\",
        "    static T* Name##_at(Name* l, long long i) { if (i < 0) { i += l->len; } if (i < 0 || i >= l->len) { fprintf(stderr, \"list position %lld is out of range\\n\", i); exit(1); } return &l->data[i]; } \\",
        "    static bool Name##_eq(Name* a, Name* b) { if (a->len != b->len) { return false; } for (int i = 0; i < a->len; i++) { if (!EQ(a->data[i], b->data[i])) { return false; } } return true; } \\",
        "    static char* _unilingua_text_##Name(Name* l) { \\",
        '        char* out = _unilingua_dup("["); \\',
        "        for (int i = 0; i < l->len; i++) { \\",
        '            if (i > 0) { out = _unilingua_cat_own(out, _unilingua_dup(", ")); } \\',
        "            out = _unilingua_cat_own(out, TEXT(l->data[i])); \\",
        "        } \\",
        '        return _unilingua_cat_own(out, _unilingua_dup("]")); \\',
        "    }",
    ],
}

_C_RANGE_HELPERS: dict[str, list[str]] = {
    "_unilingua_range": [
        "static List_int* _unilingua_range(long long start, long long end, long long step) {",
        "    List_int* l = List_int_new();",
        '    if (step == 0) { fprintf(stderr, "RANGE step cannot be 0\\n"); exit(1); }',
        "    for (long long v = start; step > 0 ? v <= end : v >= end; ) { List_int_push(l, v); if (step > 0 ? (unsigned long long) end - (unsigned long long) v < (unsigned long long) step : (unsigned long long) v - (unsigned long long) end < (0ULL - (unsigned long long) step)) { break; } v += step; }",
        "    return l;",
        "}",
    ],
    "MEM_NEW": ["static List_int* MEM_NEW(long long n) { if (n < 0) { fprintf(stderr, \"MEM_NEW size cannot be negative\\n\"); exit(1); } List_int* l = List_int_new(); for (long long i = 0; i < n; i++) { List_int_push(l, 0); } return l; }"],
    "MEM_GET": ["static long long MEM_GET(List_int* b, long long i) { if (i < 0 || i >= b->len) { fprintf(stderr, \"MEM_GET position %lld is out of range\\n\", i); exit(1); } return b->data[i]; }"],
    "MEM_SET": ["static long long MEM_SET(List_int* b, long long i, long long v) { if (i < 0 || i >= b->len) { fprintf(stderr, \"MEM_SET position %lld is out of range\\n\", i); exit(1); } b->data[i] = v; return v; }"],
    "_unilingua_list_builtins": [
        "static long long _unilingua_sum_int(List_int* xs) { long long t = 0; for (int i = 0; i < xs->len; i++) { t = _unilingua_add_i(t, xs->data[i]); } return t; }",
        "static double _unilingua_sum_float(List_double* xs) { double t = 0; for (int i = 0; i < xs->len; i++) { t = _unilingua_add_f(t, xs->data[i]); } return t; }",
        "static _UnilinguaNumber _unilingua_sum_number(List_number* xs) { _UnilinguaNumber t = _unilingua_num_i(0); for (int i = 0; i < xs->len; i++) { t = _unilingua_num_add(t, xs->data[i]); } return t; }",
        "static long long _unilingua_min_int(List_int* xs) { if (xs->len == 0) { _unilingua_die(\"min() of an empty list\"); } long long m = xs->data[0]; for (int i = 0; i < xs->len; i++) { if (xs->data[i] < m) { m = xs->data[i]; } } return m; }",
        "static long long _unilingua_max_int(List_int* xs) { if (xs->len == 0) { _unilingua_die(\"max() of an empty list\"); } long long m = xs->data[0]; for (int i = 0; i < xs->len; i++) { if (xs->data[i] > m) { m = xs->data[i]; } } return m; }",
        "static double _unilingua_min_float(List_double* xs) { if (xs->len == 0) { _unilingua_die(\"min() of an empty list\"); } double m = xs->data[0]; for (int i = 0; i < xs->len; i++) { if (xs->data[i] < m) { m = xs->data[i]; } } return m; }",
        "static double _unilingua_max_float(List_double* xs) { if (xs->len == 0) { _unilingua_die(\"max() of an empty list\"); } double m = xs->data[0]; for (int i = 0; i < xs->len; i++) { if (xs->data[i] > m) { m = xs->data[i]; } } return m; }",
        "static _UnilinguaNumber _unilingua_min_number(List_number* xs) { if (xs->len == 0) { _unilingua_die(\"min() of an empty list\"); } _UnilinguaNumber m = xs->data[0]; for (int i = 0; i < xs->len; i++) { m = _unilingua_num_min(m, xs->data[i]); } return m; }",
        "static _UnilinguaNumber _unilingua_max_number(List_number* xs) { if (xs->len == 0) { _unilingua_die(\"max() of an empty list\"); } _UnilinguaNumber m = xs->data[0]; for (int i = 0; i < xs->len; i++) { m = _unilingua_num_max(m, xs->data[i]); } return m; }",
    ],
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
        self.lists: dict[str, tuple[str, str, str, str]] = {}  # name -> (elem type, text fn, eq, retain)
        self.conversions: dict[str, tuple[str, str, str]] = {}  # fn -> (src list, dst list, elem conv)

    def tmp(self, prefix: str) -> str:
        self._tmp += 1
        return f"_{prefix}{self._tmp}"

    def lname(self, t: Any) -> str:
        # The C list type for a Unilingua list type; registers it (inner lists first).
        elem = t[1]
        if elem == INT:
            name, text, eq = "List_int", "_unilingua_str_int", "UNILINGUA_EQ"
        elif elem == FLOAT:
            name, text, eq = "List_double", "_unilingua_str_dbl", "UNILINGUA_EQ"
        elif elem == BOOL:
            name, text, eq = "List_bool", "_unilingua_str_bool", "UNILINGUA_EQ"
        elif elem == STRING:
            name, text, eq = "List_str", "UNILINGUA_STR_TEXT", "UNILINGUA_STR_EQ"
        elif elem == NUMBER:
            name, text, eq = "List_number", "_unilingua_str_num", "_unilingua_num_eq"
        elif is_list(elem):
            inner = self.lname(elem)
            name, text, eq = f"List_of_{inner[5:]}", f"_unilingua_text_{inner}", f"{inner}_eq"
        elif is_obj(elem):
            name, text, eq = f"List_{elem[1]}", "UNILINGUA_OBJ_TEXT", "UNILINGUA_EQ"
        else:
            raise CodegenError("this kind of list is not supported on the C target")
        if name not in self.lists:
            retain = "_unilingua_retain" if elem == STRING else "UNILINGUA_IDENTITY"
            self.lists[name] = (self.tn(elem), text, eq, retain)
        return name

    ln = lname

    def tn(self, t: Any) -> str:
        if t == INT:
            return "long long"
        if t == FLOAT:
            return "double"
        if t == NUMBER:
            return "_UnilinguaNumber"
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
        if t == NUMBER:
            return "_unilingua_num_i(0)"
        if t == STRING:
            return '_unilingua_dup("")'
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
            elif t == NUMBER or t == STRING:
                self.w(f"{self.tn(t)} {self.name(name)};")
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
            if info.ret_declared and info.ret != VOID:
                self.w(f'_unilingua_die("`{info.name}` ended without RETURN");')
                self.w(f"return {self.default(info.ret)};")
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
        if re.search(r"\b(_unilingua_range|MEM_NEW|MEM_GET|MEM_SET)\b", body):
            self.lname(("list", INT))
        defs = [f"UNILINGUA_LIST({name}, {ctype}, {text}, {eq}, {retain})" for name, (ctype, text, eq, retain) in self.lists.items()]
        conv_defs = [f"UNILINGUA_LIST_CONVERT({fn}, {src}, {dst}, {conv})"
                     for fn, (src, dst, conv) in self.conversions.items()]
        defs = defs + conv_defs
        used = body + "\n" + "\n".join(defs) + ("\nUNILINGUA_LIST _unilingua_alloc" if defs else "")
        if "_unilingua_calloc" in body:
            used += "\n_unilingua_alloc"
        range_lines = self.gate(_C_RANGE_HELPERS, body)
        used += "\n" + "\n".join(range_lines)
        scalar = {n: h for n, h in _C_HELPERS.items()}
        scalar_lines = self.gate(scalar, used)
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
        self.w(f"{cls.name}* self = ({cls.name}*) _unilingua_calloc(1, sizeof({cls.name}));")
        for fname, ft in cls.fields.items():
            if ft == STRING or ft == NUMBER or is_list(ft):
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
            if m.ret_declared and m.ret != VOID:
                self.w(f'_unilingua_die("`{m.name}` ended without RETURN");')
                self.w(f"return {self.default(m.ret)};")
            self.level -= 1
            self.w("}")
            self.w()

    # -- string sharing (copy-on-write; see _unilingua_cat_own) ------------------
    def _share(self, node: tuple, code: str, t: Any) -> str:
        """Retain an existing string being shared into a new owner."""
        if t != STRING:
            return code
        if node[0] in ("name", "attr") or (node[0] == "index" and self.tt(node[1]) != STRING):
            return f"_unilingua_retain({code})"
        return code

    def x_str(self, n: tuple) -> str:
        return f"_unilingua_dup({self.str_lit(n[1])})"

    def s_AssignStmt(self, s: Any) -> None:
        t = self.scope.vars.get(s.name)
        node = tree(s.expr)
        if t == STRING and node[0] == "bin" and node[1] == "+":
            # s = s + piece + ... grows the uniquely-owned string in place.
            rights = []
            cur = node
            while cur[0] == "bin" and cur[1] == "+":
                rights.append(cur[3])
                cur = cur[2]
            if cur[0] == "name" and cur[1] == s.name:
                code = self.name(s.name)
                for right in reversed(rights):
                    rt = self.tt(right)
                    piece = self.expr(right) if rt == STRING else self.show(self.expr(right), rt)
                    code = f"_unilingua_cat_own({code}, {piece})"
                self.w(f"{self.name(s.name)} = {code};")
                return
        code = self._share(node, self.val(node, t), t)
        self.w(f"{self.name(s.name)} = {code};")

    def s_SetAttrStmt(self, s: Any) -> None:
        node = tree(s.expr)
        target = tree(s.target)
        if target[0] == "attr":
            tt = self.tt(target)
            items = [(target[1], None), (node, tt)]
            self.w(self.sequenced(items, lambda c: f"{self.attr_code(c[0], target[2])} = {self._share(node, c[1], tt)}") + ";")
        else:
            self.w(f"{self.expr(target)} = {self._share(node, self.val(node, self.tt(target)), self.tt(target))};")

    def call_user(self, fname: str, args: list[tuple]) -> str:
        info = self.ty.funcs[fname]
        items = [(a, p[1]) for a, p in zip(args, info.params)]
        def build(codes):
            shared = [self._share(a, c, p[1]) for a, c, p in zip(args, codes, info.params)]
            return f"{self.name(fname)}({', '.join(shared)})"
        return self.sequenced(items, build)

    def s_ReturnStmt(self, s: Any) -> None:
        if self.scope.cls and self.scope.name.lower() in ("init", "constructor"):
            self.w("return self;")
            return
        if s.expr and self.scope.ret == STRING:
            node = tree(s.expr)
            self.w(f"return {self._share(node, self.val(node, STRING), STRING)};")
            return
        super().s_ReturnStmt(s)

    def s_SetIndexStmt(self, s: Any) -> None:
        base = tree(s.name)
        value = tree(s.expr)
        bt = self.tt(base)
        elem = bt[1] if is_list(bt) else INT
        items = [(base, None), (tree(s.index), INT), (value, elem)]
        self.w(self.sequenced(items, lambda c: f"*{self.lname(bt)}_at({c[0]}, {c[1]}) = {self._share(value, c[2], elem)}") + ";")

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
            return f"_unilingua_str_int({code})"
        if t == FLOAT:
            return f"_unilingua_str_dbl({code})"
        if t == NUMBER:
            return f"_unilingua_str_num({code})"
        if t == BOOL:
            return f"_unilingua_str_bool({code})"
        if is_list(t):
            return f"_unilingua_text_{self.lname(t)}({code})"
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
        elem_code = self.coerce(f"{holder}->data[{idx}]", lt[1], vt)
        if vt == STRING and lt[1] == STRING:
            elem_code = f"_unilingua_retain({elem_code})"
        self.w(f"{var} = {elem_code};")

    def bad_value(self, code: str, dst: Any, msg: str) -> str:
        import json as _json
        return f"(({code}), _unilingua_die({_json.dumps(msg)}), {self.default(dst)})"

    def _list_conv_fn(self, src: Any, dst: Any) -> Any:
        """Name of a generated list-conversion function, or None."""
        se, de = src[1], dst[1]
        elem_conv = {(INT, FLOAT): "_unilingua_int_to_double", (INT, NUMBER): "_unilingua_num_i",
                     (FLOAT, NUMBER): "_unilingua_num_f", (NUMBER, INT): "_unilingua_num_to_int",
                     (NUMBER, FLOAT): "_unilingua_num_to_float"}.get((se, de))
        if elem_conv is None and is_list(se) and is_list(de):
            elem_conv = self._list_conv_fn(se, de)
        if elem_conv is None:
            return None
        src_name, dst_name = self.lname(src), self.lname(dst)
        fn = f"_unilingua_conv_{src_name}_to_{dst_name}"
        if fn not in self.conversions:
            self.conversions[fn] = (src_name, dst_name, elem_conv)
        return fn

    def list_coerce(self, code: str, src: Any, dst: Any) -> str:
        fn = self._list_conv_fn(src, dst)
        if fn:
            return f"{fn}({code})"
        return self.bad_value(code, dst, self._bad_msg(src, dst))

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_unilingua_add_i", "-": "_unilingua_sub_i", "*": "_unilingua_mul_i"}[op] + f"({a}, {b})"
        a = f"(double)({a})" if lt == INT else a
        b = f"(double)({b})" if rt == INT else b
        return {"+" : "_unilingua_add_f", "-": "_unilingua_sub_f", "*": "_unilingua_mul_f"}[op] + f"({a}, {b})"

    def neg_int(self, a: str) -> str:
        return f"_unilingua_neg_i({a})"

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
            return f"_unilingua_len({self.expr(n[1])})"
        return f"({self.expr(n[1])}->len)"

    def x_range(self, n: tuple) -> str:
        self.lname(("list", INT))
        step = self.val(n[3], INT) if n[3] is not None else "1"
        return f"_unilingua_range({self.val(n[1], INT)}, {self.val(n[2], INT)}, {step})"

    def x_index(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return self.sequenced([(n[1], None), (n[2], INT)], lambda c: f"_unilingua_char({c[0]}, {c[1]})")
        return self.sequenced([(n[1], None), (n[2], INT)],
                              lambda c: f"(*{self.lname(self.tt(n[1]))}_at({c[0]}, {c[1]}))")

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        items = [(a, p[1]) for a, p in zip(n[2], params)]
        def build(codes):
            shared = [self._share(a, c, p[1]) for a, c, p in zip(n[2], codes, params)]
            return f"{n[1]}_new({', '.join(shared)})"
        return self.sequenced(items, build)

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}->{self.name(n[2])}"

    def concat_own_first(self, parts: list) -> str:
        return self.concat(parts)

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
        for i, piece in enumerate(pieces[1:]):
            # First join copies (the left string may be shared); the
            # intermediate result is uniquely owned, so later joins grow.
            out = f"_unilingua_cat({out}, {piece})" if i == 0 else f"_unilingua_cat_own({out}, {piece})"
        return out

    def concat_own_first(self, parts: list) -> str:
        pieces = [code if t == STRING else self.show(code, t) for code, t in parts]
        out = pieces[0]
        for piece in pieces[1:]:
            out = f"_unilingua_cat_own({out}, {piece})"
        return out

    def compare_codes(self, op: str, left: tuple, a: str, right: tuple, b: str) -> str:
        lt = self.tt(left)
        if lt == STRING and self.tt(right) == STRING and op in ("==", "!=", "<", "<=", ">", ">="):
            return f"(strcmp({a}, {b}) {op} 0)"
        return super().compare_codes(op, left, a, right, b)

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"{self.lname(seq_type)}_has({seq}, {item})"

    def str_contains(self, text: str, part: str) -> str:
        return f"(strstr({text}, {part}) != NULL)"

    def list_eq_codes(self, left: tuple, a: str, b: str, eq_type: Any = None) -> str:
        # The helper is chosen by the common comparison type, not the
        # left operand's type: array[int] == array[float] compares as
        # array[number] on both sides (Round 6 R5-04).
        return f"{self.lname(eq_type or self.tt(left))}_eq({a}, {b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_unilingua_div((double)({a}), (double)({b}))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_mod_i({a}, {b})"
        return f"_unilingua_mod_d((double)({a}), (double)({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_pow_i({a}, {b})"
        return f"_unilingua_pow((double)({a}), (double)({b}))"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        items = [(x, None) for x in args]
        if fname == "MEM_NEW":
            self.lname(("list", INT))
            return f"MEM_NEW({self.val(args[0], INT)})"
        if fname == "MEM_GET":
            self.lname(("list", INT))
            items = [(args[0], None), (args[1], INT)]
            codes = [a[0], self.val(args[1], INT)]
            return self.sequenced_codes(items, codes, lambda c: f"MEM_GET({c[0]}, {c[1]})")
        if fname == "MEM_SET":
            items = [(args[0], None), (args[1], INT), (args[2], INT)]
            codes = [a[0], self.val(args[1], INT), self.val(args[2], INT)]
            return self.sequenced_codes(items, codes, lambda c: f"MEM_SET({c[0]}, {c[1]}, {c[2]})")
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        t = self.tt(args[0])
        if fname == "abs":
            if t == NUMBER:
                return self.num_abs(a[0])
            return f"({'fabs' if t == FLOAT else '_unilingua_abs_i'}({a[0]}))"
        if fname == "sum" or (fname in ("min", "max") and len(args) == 1 and is_list(self.tt(args[0]))):
            for elem in (INT, FLOAT, NUMBER):
                self.lname(("list", elem))
            return self.list_builtin(fname, args)
        if fname in ("min", "max"):
            types = [self.tt(x) for x in args]
            if NUMBER in types:
                return self.sequenced_codes(items, a, lambda c: self.num_minmax(fname, c, types))
            op = "<" if fname == "min" else ">"
            def fold(codes):
                out = codes[0]
                for c in codes[1:]:
                    out = f"(({out}) {op} ({c}) ? ({out}) : ({c}))"
                return out
            return self.sequenced_codes(items, a, fold)
        return super().call_builtin(fname, args)


def generate_c(program: Any) -> str:
    return CEmitter(program).generate()
