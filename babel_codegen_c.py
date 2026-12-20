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

    def locals_of(self, info: FuncInfo) -> None:
        params = {p[0] for p in info.params}
        for name, t in info.vars.items():
            if name in params or info.owns_loop_var(name) or name == "self":
                continue
            self.decl_local(name, t)

    def s_AssignStmt(self, s: Any) -> None:
        t = self.scope.vars.get(s.name)
        node = tree(s.expr)
        self.w(f"{self.name(s.name)} = {self.val(node, t)};")

    def s_SetAttrStmt(self, s: Any) -> None:
        node = tree(s.expr)
        target = tree(s.target)
        self.w(f"{self.expr(target)} = {self.val(node, self.tt(target))};")

    def s_AddStmt(self, s: Any) -> None:
        node = tree(s.expr)
        self.w(f"{self.name(s.name)} += {self.expr(node)};")

    def s_PrintStmt(self, s: Any) -> None:
        node = tree(s.expr)
        self.print_line(self.show(self.expr(node), self.tt(node)))

    def s_ForStmt(self, s: Any) -> None:
        it = tree(s.iterable)
        var = self.name(s.var)
        vt = self.scope.vars.get(s.var, INT)
        parts = self.range_parts(it)
        if parts:
            start, end, step = parts
            cmp = "<=" if step > 0 else ">="
            inc = f"{var} += {step}" if step > 0 else f"{var} -= {-step}"
            if self.scope.owns_loop_var(s.var):
                self.w(f"for ({self.tn(INT)} {var} = {self.expr(start)}; {var} {cmp} {self.expr(end)}; {inc}) {{")
                self.level += 1
            else:
                t = self.tmp("n")
                inc = inc.replace(var, t, 1)
                self.w(f"for ({self.tn(INT)} {t} = {self.expr(start)}; {t} {cmp} {self.expr(end)}; {inc}) {{")
                self.level += 1
                self.w(f"{var} = {t};")
        else:
            self.for_each(var, vt, it, self.scope.owns_loop_var(s.var))
        self.block(s.body)
        self.close_for()
        self.level -= 1
        self.w("}")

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
            if not self.ty.main.owns_loop_var(name):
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
            "_babel_fmod": ["static double _babel_fmod(double a, double b) { return a - b * Math.floor(a / b); }"],
            "_babel_range": [
                "static ArrayList<Long> _babel_range(long start, long end, long step) {",
                "    ArrayList<Long> values = new ArrayList<Long>();",
                "    if (step == 0) { throw new IllegalArgumentException(\"RANGE step cannot be 0\"); }",
                "    if (step > 0) { for (long v = start; v <= end; v += step) { values.add(v); } }",
                "    else { for (long v = start; v >= end; v += step) { values.add(v); } }",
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
        if own:
            self.w(f"for ({self.tn(vt)} {var} : {self.expr(it)}) {{")
            self.level += 1
        else:
            tmp = self.tmp("x")
            self.w(f"for ({self.boxed(vt)} {tmp} : {self.expr(it)}) {{")
            self.level += 1
            self.w(f"{var} = {tmp};")

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(double) ({code})"
        return code

    # expressions
    def x_num(self, n: tuple) -> str:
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

    def list_eq(self, left: tuple, right: tuple) -> str:
        return f"{self.expr(left)}.equals({self.expr(right)})"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"Math.floorMod({a}, {b})"
        return f"_babel_fmod({a}, {b})"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"((long) Math.pow({a}, {b}))"
        return f"Math.pow({a}, {b})"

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
            if not self.ty.main.owns_loop_var(name):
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
                "    if (i < 0) { for (unsigned char c : s) { if ((c & 0xC0) != 0x80) { i++; } } }",
                "    size_t p = 0;",
                "    for (long long n = -1; p < s.size(); p++) { if (((unsigned char) s[p] & 0xC0) != 0x80 && ++n == i) { break; } }",
                "    size_t q = p + 1;",
                "    while (q < s.size() && ((unsigned char) s[q] & 0xC0) == 0x80) { q++; }",
                "    return s.substr(p, q - p);",
                "}",
            ],
            "_babel_mod": [
                "long long _babel_mod(long long a, long long b) { return ((a % b) + b) % b; }",
                "double _babel_mod(double a, double b) { return a - b * std::floor(a / b); }",
            ],
            "_babel_range": [
                "std::shared_ptr<std::vector<long long>> _babel_range(long long start, long long end, long long step) {",
                "    auto values = std::make_shared<std::vector<long long>>();",
                "    if (step == 0) { std::cerr << \"RANGE step cannot be 0\" << std::endl; std::exit(1); }",
                "    if (step > 0) { for (long long v = start; v <= end; v += step) { values->push_back(v); } }",
                "    else { for (long long v = start; v >= end; v += step) { values->push_back(v); } }",
                "    return values;",
                "}",
            ],
            "MEM_NEW": ["std::shared_ptr<std::vector<long long>> MEM_NEW(long long size) { return std::make_shared<std::vector<long long>>(size, 0); }"],
            "MEM_SET": ["long long MEM_SET(const std::shared_ptr<std::vector<long long>>& b, long long i, long long v) { (*b)[i] = v; return v; }"],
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
        self.w(f"_babel_at({self.expr(base)}, {self.expr(tree(s.index))}) = {self.val(value, elem)};")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        self.w(f"{self.expr(target)}->push_back({self.val(value, elem)});")

    def print_line(self, code: str) -> None:
        self.w(f"std::cout << {code} << std::endl;")

    def show(self, code: str, t: Any) -> str:
        return code if t == STRING else f"_babel_text({code})"

    def for_each(self, var: str, vt: Any, it: tuple, own: bool = True) -> None:
        holder = self.tmp("it")
        self.w(f"auto {holder} = {self.expr(it)};")
        if own:
            self.w(f"for ({self.tn(vt)} {var} : *{holder}) {{")
            self.level += 1
        else:
            tmp = self.tmp("x")
            self.w(f"for ({self.tn(vt)} {tmp} : *{holder}) {{")
            self.level += 1
            self.w(f"{var} = {tmp};")

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(double)({code})"
        return code

    def x_list(self, n: tuple) -> str:
        t = self.tt(n)
        elem = t[1]
        items = ", ".join(self.val(e, elem) for e in n[1])
        inner = f"std::vector<{self.tn(elem)}>"
        if not n[1]:
            return f"std::make_shared<{inner}>()"
        return f"std::make_shared<{inner}>({inner}{{{items}}})"

    def x_num(self, n: tuple) -> str:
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
            return f"_babel_char({self.expr(n[1])}, {self.expr(n[2])})"
        return f"_babel_at({self.expr(n[1])}, {self.expr(n[2])})"

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        args = [self.val(a, p[1]) for a, p in zip(n[2], params)]
        return f"std::make_shared<{n[1]}>({', '.join(args)})"

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}->{self.name(n[2])}"

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        info = self.ty.classes[bt[1]].methods[method]
        parts = [self.val(a, p[1]) for a, p in zip(args, info.params)]
        return f"{self.expr(base)}->{self.name(method)}({', '.join(parts)})"

    def concat(self, parts: list) -> str:
        return "(" + " + ".join(code if t == STRING else self.show(code, t) for code, t in parts) + ")"

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"_babel_contains({seq}, static_cast<{self.tn(seq_type[1])}>({item}))"

    def str_contains(self, text: str, part: str) -> str:
        return f"({text}.find({part}) != std::string::npos)"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_mod({a}, {b})"
        return f"_babel_mod((double)({a}), (double)({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"((long long) std::pow({a}, {b}))"
        return f"std::pow({a}, {b})"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        if fname == "MEM_NEW":
            return f"MEM_NEW({a[0]})"
        if fname == "MEM_GET":
            return f"{a[0]}->at({a[1]})"
        if fname == "MEM_SET":
            return f"MEM_SET({a[0]}, {a[1]}, {a[2]})"
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        if fname == "abs":
            return f"std::abs({a[0]})"
        if fname in ("min", "max"):
            return f"std::{fname}({', '.join(a)})"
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
    "_babel_dup": ["static char* _babel_dup(const char* s) { size_t n = strlen(s); char* r = (char*) malloc(n + 1); memcpy(r, s, n + 1); return r; }"],
    "_babel_cat": [
        "static char* _babel_cat(const char* a, const char* b) {",
        "    size_t n = strlen(a), m = strlen(b);",
        "    char* r = (char*) malloc(n + m + 1);",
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
        "    if (i < 0) { for (const char* c = s; *c; c++) { if (((unsigned char) *c & 0xC0) != 0x80) { i++; } } }",
        "    long long n = -1;",
        "    for (; *s; s++) { if (((unsigned char) *s & 0xC0) != 0x80 && ++n == i) { break; } }",
        "    char buf[8] = { 0 };",
        "    int k = 0;",
        "    do { buf[k++] = *s++; } while (k < 4 && ((unsigned char) *s & 0xC0) == 0x80);",
        "    return _babel_dup(buf);",
        "}",
    ],
    "_babel_mod_i": ["static long long _babel_mod_i(long long a, long long b) { return ((a % b) + b) % b; }"],
    "_babel_mod_d": ["static double _babel_mod_d(double a, double b) { return a - b * floor(a / b); }"],
    "BABEL_EQ": ["#define BABEL_EQ(a, b) ((a) == (b))"],
    "BABEL_STR_EQ": ["#define BABEL_STR_EQ(a, b) (strcmp((a), (b)) == 0)"],
    "BABEL_STR_TEXT": ["#define BABEL_STR_TEXT(s) (s)"],
    "BABEL_OBJ_TEXT": ['#define BABEL_OBJ_TEXT(p) _babel_dup("<object>")'],
    "BABEL_LIST": [
        "#define BABEL_LIST(Name, T, TEXT, EQ) \\",
        "    typedef struct { T* data; int len; int cap; } Name; \\",
        "    static Name* Name##_new(void) { return (Name*) calloc(1, sizeof(Name)); } \\",
        "    static void Name##_push(Name* l, T v) { \\",
        "        if (l->len >= l->cap) { l->cap = l->cap ? l->cap * 2 : 4; l->data = (T*) realloc(l->data, sizeof(T) * l->cap); } \\",
        "        l->data[l->len++] = v; \\",
        "    } \\",
        "    static Name* Name##_from(T* items, int n) { Name* l = Name##_new(); for (int i = 0; i < n; i++) { Name##_push(l, items[i]); } return l; } \\",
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
        "    if (step > 0) { for (long long v = start; v <= end; v += step) { List_int_push(l, v); } }",
        "    else { for (long long v = start; v >= end; v += step) { List_int_push(l, v); } }",
        "    return l;",
        "}",
    ],
    "MEM_NEW": ["static List_int* MEM_NEW(long long n) { List_int* l = List_int_new(); for (long long i = 0; i < n; i++) { List_int_push(l, 0); } return l; }"],
    "MEM_SET": ["static long long MEM_SET(List_int* b, long long i, long long v) { *List_int_at(b, i) = v; return v; }"],
}


class CEmitter(CLike):
    # Lists and objects are heap pointers, so they are shared like in Python.
    ext = "c"
    self_name = "self"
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
            if self.ty.main.owns_loop_var(name):
                continue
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
        if re.search(r"\b(_babel_range|MEM_NEW|MEM_SET)\b", body):
            self.lname(("list", INT))
        defs = [f"BABEL_LIST({name}, {ctype}, {text}, {eq})" for name, (ctype, text, eq) in self.lists.items()]
        used = body + "\n" + "\n".join(defs) + ("\nBABEL_LIST" if defs else "")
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

    def emit_class(self, cls: Any) -> None:
        init = cls.init
        self.scope = init if init else self.ty.main
        self.w(f"{cls.name}* {cls.name}_new({self.params_code(init) if init and init.params else 'void'}) {{")
        self.level += 1
        self.w(f"{cls.name}* self = ({cls.name}*) calloc(1, sizeof({cls.name}));")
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
        self.w(f"*{self.lname(bt)}_at({self.expr(base)}, {self.expr(tree(s.index))}) = {self.val(value, elem)};")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        self.w(f"{self.lname(bt)}_push({self.expr(target)}, {self.val(value, elem)});")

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
        holder, idx = self.tmp("it"), self.tmp("i")
        lt = self.tt(it)
        self.w(f"{self.tn(lt)} {holder} = {self.expr(it)};")
        self.w(f"for (int {idx} = 0; {idx} < {holder}->len; {idx}++) {{")
        self.level += 1
        self.w(f"{self.tn(vt) + ' ' if own else ''}{var} = {holder}->data[{idx}];")

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(double)({code})"
        return code

    def x_num(self, n: tuple) -> str:
        return f"{n[1]}LL" if isinstance(n[1], int) else repr(n[1])

    def x_list(self, n: tuple) -> str:
        t = self.tt(n)
        if not n[1]:
            return f"{self.lname(t)}_new()"
        elem = t[1]
        items = ", ".join(self.val(e, elem) for e in n[1])
        return f"{self.lname(t)}_from(({self.tn(elem)}[]){{{items}}}, {len(n[1])})"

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
            return f"_babel_char({self.expr(n[1])}, {self.expr(n[2])})"
        return f"(*{self.lname(self.tt(n[1]))}_at({self.expr(n[1])}, {self.expr(n[2])}))"

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        args = [self.val(a, p[1]) for a, p in zip(n[2], params)]
        return f"{n[1]}_new({', '.join(args)})"

    def x_attr(self, n: tuple) -> str:
        return f"{self.expr(n[1])}->{self.name(n[2])}"

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        info = self.ty.classes[bt[1]].methods[method]
        parts = [self.val(a, p[1]) for a, p in zip(args, info.params)]
        return f"{bt[1]}_{self.name(method)}({', '.join([self.expr(base)] + parts)})"

    def concat(self, parts: list) -> str:
        pieces = [code if t == STRING else self.show(code, t) for code, t in parts]
        out = pieces[0]
        for piece in pieces[1:]:
            out = f"_babel_cat({out}, {piece})"
        return out

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        lt = self.tt(left)
        if lt == STRING and op in ("==", "!=", "<", "<=", ">", ">="):
            return f"(strcmp({self.expr(left)}, {self.expr(right)}) {op} 0)"
        return super().compare(op, left, right)

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"{self.lname(seq_type)}_has({seq}, {item})"

    def str_contains(self, text: str, part: str) -> str:
        return f"(strstr({text}, {part}) != NULL)"

    def list_eq(self, left: tuple, right: tuple) -> str:
        return f"{self.lname(self.tt(left))}_eq({self.expr(left)}, {self.expr(right)})"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_mod_i({a}, {b})"
        return f"_babel_mod_d((double)({a}), (double)({b}))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"((long long) pow({a}, {b}))"
        return f"pow({a}, {b})"

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        if fname == "MEM_NEW":
            self.lname(("list", INT))
            return f"MEM_NEW({a[0]})"
        if fname == "MEM_GET":
            return f"(*List_int_at({a[0]}, {a[1]}))"
        if fname == "MEM_SET":
            return f"MEM_SET({a[0]}, {a[1]}, {a[2]})"
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        t = self.tt(args[0])
        if fname == "abs":
            return f"({'fabs' if t == FLOAT else 'llabs'}({a[0]}))"
        if fname in ("min", "max"):
            op = "<" if fname == "min" else ">"
            return f"(({a[0]}) {op} ({a[1]}) ? ({a[0]}) : ({a[1]}))"
        return super().call_builtin(fname, args)


def generate_c(program: Any) -> str:
    return CEmitter(program).generate()
