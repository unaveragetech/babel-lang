"""Rust target (typed). See unilingua_codegen.py for the shared walker.

Ownership rules the generator follows so any Unilingua program compiles:
  * lists and objects are shared references, `Rc<RefCell<..>>`, exactly like Python:
    assigning, passing or returning one shares it, and a change is seen everywhere;
  * strings and numbers are plain values;
  * a function, method or constructor that reads a global gets it as an extra
    by-value parameter (they never change globals, so the value is exact).
Every mutation computes its value first and borrows second, so a RefCell is never
borrowed twice at once.
"""

from __future__ import annotations

from typing import Any

from unilingua_codegen import CodegenError, Emitter, is_list, is_obj
from unilingua_typer import BOOL, FLOAT, INT, NUMBER, STRING, VOID, FuncInfo, tree

_SHOW = [
    "trait Show { fn show(&self) -> String; }",
    "impl Show for i64 { fn show(&self) -> String { self.to_string() } }",
    "impl Show for bool { fn show(&self) -> String { self.to_string() } }",
    "impl Show for String { fn show(&self) -> String { self.clone() } }",
    "impl Show for f64 {",
    "    fn show(&self) -> String {",
    '        if self.fract() == 0.0 && self.abs() < 1e15 { format!("{}", *self as i64) } else { format!("{}", self) }',
    "    }",
    "}",
    "impl<T: Show> Show for Vec<T> {",
    "    fn show(&self) -> String {",
    "        let parts: Vec<String> = self.iter().map(|v| v.show()).collect();",
    '        format!("[{}]", parts.join(", "))',
    "    }",
    "}",
    "impl<T: Show> Show for Rc<RefCell<T>> { fn show(&self) -> String { self.borrow().show() } }",
    "impl Show for _UnilinguaNumber { fn show(&self) -> String { if self.is_int { self.i.show() } else { self.f.show() } } }",
]

_HELPERS: dict[str, list[str]] = {
    "Show": _SHOW,
    "bat": [
        "// list positions; a negative one counts from the end",
        "trait At<T> { fn bat(&self, i: i64) -> &T; fn bat_mut(&mut self, i: i64) -> &mut T; }",
        "impl<T> At<T> for Vec<T> {",
        "    fn bat(&self, i: i64) -> &T { let k = if i < 0 { self.len() as i64 + i } else { i }; &self[k as usize] }",
        "    fn bat_mut(&mut self, i: i64) -> &mut T { let k = if i < 0 { self.len() as i64 + i } else { i }; &mut self[k as usize] }",
        "}",
    ],
    "_unilingua_char": [
        "fn _unilingua_char(s: &str, i: i64) -> String {",
        "    let k = if i < 0 { s.chars().count() as i64 + i } else { i };",
        "    s.chars().nth(k as usize).expect(\"text position out of range\").to_string()",
        "}",
    ],
    "_unilingua_add_i": ["fn _unilingua_add_i(a: i64, b: i64) -> i64 { a.checked_add(b).expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_unilingua_sub_i": ["fn _unilingua_sub_i(a: i64, b: i64) -> i64 { a.checked_sub(b).expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_unilingua_mul_i": ["fn _unilingua_mul_i(a: i64, b: i64) -> i64 { a.checked_mul(b).expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_unilingua_neg_i": ["fn _unilingua_neg_i(a: i64) -> i64 { a.checked_neg().expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_unilingua_abs_i": ["fn _unilingua_abs_i(a: i64) -> i64 { a.checked_abs().expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_unilingua_pow_i": [
        "fn _unilingua_pow_i(a: i64, b: i64) -> i64 {",
        "    if a == 0 { return if b == 0 { 1 } else { 0 }; }",
        "    if a == 1 { return 1; }",
        "    if a == -1 { return if b % 2 == 0 { 1 } else { -1 }; }",
        "    let mut r: i64 = 1;",
        "    for _ in 0..b { r = _unilingua_mul_i(r, a); }",
        "    r",
        "}",
    ],
    "_unilingua_finite": [
        "fn _unilingua_finite(v: f64) -> f64 {",
        "    if !v.is_finite() { panic!(\"number too large: decimal result is not finite\"); }",
        "    v",
        "}",
    ],
    "_unilingua_add_f": ["fn _unilingua_add_f(a: f64, b: f64) -> f64 { _unilingua_finite(a + b) }"],
    "_unilingua_sub_f": ["fn _unilingua_sub_f(a: f64, b: f64) -> f64 { _unilingua_finite(a - b) }"],
    "_unilingua_mul_f": ["fn _unilingua_mul_f(a: f64, b: f64) -> f64 { _unilingua_finite(a * b) }"],
    "_unilingua_div": [
        "fn _unilingua_div(a: f64, b: f64) -> f64 {",
        "    if b == 0.0 { panic!(\"cannot divide by zero\"); }",
        "    _unilingua_finite(a / b)",
        "}",
    ],
    "_unilingua_pow": [
        "fn _unilingua_pow(a: f64, b: f64) -> f64 {",
        "    if a == 0.0 && b < 0.0 { panic!(\"cannot divide by zero (zero to a negative power)\"); }",
        "    let r = a.powf(b);",
        "    if r.is_nan() { panic!(\"that power has no real-number answer\"); }",
        "    _unilingua_finite(r)",
        "}",
    ],
    "_unilingua_mod": [
        "fn _unilingua_mod(a: i64, b: i64) -> i64 {",
        "    if b == 0 { panic!(\"cannot divide by zero (remainder by zero)\"); }",
        "    if b == -1 { return 0; }",
        "    let r = a % b;",
        "    if r != 0 && ((r < 0) != (b < 0)) { r + b } else { r }",
        "}",
    ],
    "_unilingua_fmod": [
        "fn _unilingua_fmod(a: f64, b: f64) -> f64 {",
        "    if b == 0.0 { panic!(\"cannot divide by zero (remainder by zero)\"); }",
        "    let r = a % b;",
        "    if r != 0.0 && ((r < 0.0) != (b < 0.0)) { r + b } else { r }",
        "}",
    ],
    "_unilingua_to_int": [
        "fn _unilingua_to_int(v: f64) -> i64 {",
        "    if v != v.floor() || v < -9223372036854775808.0 || v >= 9223372036854775808.0 {",
        "        panic!(\"whole number overflow: whole numbers must fit in signed 64 bits\");",
        "    }",
        "    v as i64",
        "}",
    ],
    "_unilingua_range": [
        "fn _unilingua_range(start: i64, end: i64, step: i64) -> Rc<RefCell<Vec<i64>>> {",
        "    let mut values = Vec::new();",
        '    if step == 0 { panic!("RANGE step cannot be 0"); }',
        "    let mut v = start;",
        "    while if step > 0 { v <= end } else { v >= end } {",
        "        values.push(v);",
        "        if (end as i128 - v as i128).abs() < (step as i128).abs() { break; }",
        "        v += step;",
        "    }",
        "    Rc::new(RefCell::new(values))",
        "}",
    ],
    "_unilingua_set": ["fn _unilingua_set(b: &Rc<RefCell<Vec<i64>>>, i: i64, v: i64) -> i64 { b.borrow_mut()[i as usize] = v; v }"],
    "_unilingua_false": ["fn _unilingua_false<T, U>(_: &T, _: &U) -> bool { false }"],
    "_unilingua_mem_new": [
        "fn _unilingua_mem_new(size: i64) -> Rc<RefCell<Vec<i64>>> {",
        "    if size < 0 { panic!(\"MEM_NEW size cannot be negative\"); }",
        "    Rc::new(RefCell::new(vec![0; size as usize]))",
        "}",
    ],
    "_UnilinguaNumber": [
        "// A `number`: whole or decimal, decided at runtime (int ** int).",
        "#[derive(Clone, Copy)]",
        "struct _UnilinguaNumber { i: i64, f: f64, is_int: bool }",
        "impl Default for _UnilinguaNumber { fn default() -> Self { _unilingua_num_i(0) } }",
        "impl PartialEq for _UnilinguaNumber { fn eq(&self, other: &Self) -> bool { _unilingua_num_cmp(*self, *other) == 0 } }",
        "fn _unilingua_num_i(v: i64) -> _UnilinguaNumber { _UnilinguaNumber { i: v, f: v as f64, is_int: true } }",
        "fn _unilingua_num_f(v: f64) -> _UnilinguaNumber { _UnilinguaNumber { i: 0, f: v, is_int: false } }",
        "fn _unilingua_num_to_int(v: _UnilinguaNumber) -> i64 { if !v.is_int { panic!(\"type error: expected a whole number but got a decimal (annotations are enforced, not converted)\"); } v.i }",
        "fn _unilingua_num_to_float(v: _UnilinguaNumber) -> f64 { if v.is_int { v.i as f64 } else { v.f } }",
        "fn _unilingua_num_cmp_int_float(i: i64, f: f64) -> i64 {",
        "    if f >= 9223372036854775808.0 { return -1; }",
        "    if f < -9223372036854775808.0 { return 1; }",
        "    if f == f.floor() { let j = f as i64; return if i < j { -1 } else if i > j { 1 } else { 0 }; }",
        "    if i <= f.floor() as i64 { -1 } else { 1 }",
        "}",
        "fn _unilingua_num_cmp(a: _UnilinguaNumber, b: _UnilinguaNumber) -> i64 {",
        "    if a.is_int && b.is_int { return if a.i < b.i { -1 } else if a.i > b.i { 1 } else { 0 }; }",
        "    if !a.is_int && !b.is_int { return if a.f < b.f { -1 } else if a.f > b.f { 1 } else { 0 }; }",
        "    if a.is_int { return _unilingua_num_cmp_int_float(a.i, b.f); }",
        "    -_unilingua_num_cmp_int_float(b.i, a.f)",
        "}",
    ],
    "_unilingua_num_add": [
        "fn _unilingua_num_add(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber { if a.is_int && b.is_int { _unilingua_num_i(_unilingua_add_i(a.i, b.i)) } else { _unilingua_num_f(_unilingua_add_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))) } }",
        "fn _unilingua_num_sub(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber { if a.is_int && b.is_int { _unilingua_num_i(_unilingua_sub_i(a.i, b.i)) } else { _unilingua_num_f(_unilingua_sub_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))) } }",
        "fn _unilingua_num_mul(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber { if a.is_int && b.is_int { _unilingua_num_i(_unilingua_mul_i(a.i, b.i)) } else { _unilingua_num_f(_unilingua_mul_f(_unilingua_num_to_float(a), _unilingua_num_to_float(b))) } }",
        "fn _unilingua_num_mod(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber { if a.is_int && b.is_int { _unilingua_num_i(_unilingua_mod(a.i, b.i)) } else { _unilingua_num_f(_unilingua_fmod(_unilingua_num_to_float(a), _unilingua_num_to_float(b))) } }",
        "fn _unilingua_num_pow(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber {",
        "    if a.is_int && b.is_int {",
        "        if b.i >= 0 { return _unilingua_num_i(_unilingua_pow_i(a.i, b.i)); }",
        "        return _unilingua_num_f(_unilingua_pow(a.i as f64, b.i as f64));",
        "    }",
        "    _unilingua_num_f(_unilingua_pow(_unilingua_num_to_float(a), _unilingua_num_to_float(b)))",
        "}",
        "fn _unilingua_num_neg(a: _UnilinguaNumber) -> _UnilinguaNumber { if a.is_int { _unilingua_num_i(_unilingua_neg_i(a.i)) } else { _unilingua_num_f(_unilingua_finite(-a.f)) } }",
        "fn _unilingua_num_abs(a: _UnilinguaNumber) -> _UnilinguaNumber { if a.is_int { _unilingua_num_i(_unilingua_abs_i(a.i)) } else { _unilingua_num_f(a.f.abs()) } }",
        "fn _unilingua_num_min(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber { if _unilingua_num_cmp(a, b) <= 0 { a } else { b } }",
        "fn _unilingua_num_max(a: _UnilinguaNumber, b: _UnilinguaNumber) -> _UnilinguaNumber { if _unilingua_num_cmp(a, b) >= 0 { a } else { b } }",
    ],
    "_unilingua_list_convert": [
        "fn _unilingua_list_convert<T, U, F: Fn(&U) -> T>(v: Rc<RefCell<Vec<U>>>, f: F) -> Rc<RefCell<Vec<T>>> {",
        "    Rc::new(RefCell::new(v.borrow().iter().map(|x| f(x)).collect()))",
        "}",
    ],
    "_unilingua_list_builtins": [
        "fn _unilingua_sum_int(xs: &Rc<RefCell<Vec<i64>>>) -> i64 { let mut t = 0; for v in xs.borrow().iter() { t = _unilingua_add_i(t, *v); } t }",
        "fn _unilingua_sum_float(xs: &Rc<RefCell<Vec<f64>>>) -> f64 { let mut t = 0.0; for v in xs.borrow().iter() { t = _unilingua_add_f(t, *v); } t }",
        "fn _unilingua_sum_number(xs: &Rc<RefCell<Vec<_UnilinguaNumber>>>) -> _UnilinguaNumber { let mut t = _unilingua_num_i(0); for v in xs.borrow().iter() { t = _unilingua_num_add(t, *v); } t }",
        "fn _unilingua_min_int(xs: &Rc<RefCell<Vec<i64>>>) -> i64 { let xs = xs.borrow(); if xs.is_empty() { panic!(\"min() of an empty list\"); } let mut m = xs[0]; for v in xs.iter() { if *v < m { m = *v; } } m }",
        "fn _unilingua_max_int(xs: &Rc<RefCell<Vec<i64>>>) -> i64 { let xs = xs.borrow(); if xs.is_empty() { panic!(\"max() of an empty list\"); } let mut m = xs[0]; for v in xs.iter() { if *v > m { m = *v; } } m }",
        "fn _unilingua_min_float(xs: &Rc<RefCell<Vec<f64>>>) -> f64 { let xs = xs.borrow(); if xs.is_empty() { panic!(\"min() of an empty list\"); } let mut m = xs[0]; for v in xs.iter() { if *v < m { m = *v; } } m }",
        "fn _unilingua_max_float(xs: &Rc<RefCell<Vec<f64>>>) -> f64 { let xs = xs.borrow(); if xs.is_empty() { panic!(\"max() of an empty list\"); } let mut m = xs[0]; for v in xs.iter() { if *v > m { m = *v; } } m }",
        "fn _unilingua_min_number(xs: &Rc<RefCell<Vec<_UnilinguaNumber>>>) -> _UnilinguaNumber { let xs = xs.borrow(); if xs.is_empty() { panic!(\"min() of an empty list\"); } let mut m = xs[0]; for v in xs.iter() { m = _unilingua_num_min(m, *v); } m }",
        "fn _unilingua_max_number(xs: &Rc<RefCell<Vec<_UnilinguaNumber>>>) -> _UnilinguaNumber { let xs = xs.borrow(); if xs.is_empty() { panic!(\"max() of an empty list\"); } let mut m = xs[0]; for v in xs.iter() { m = _unilingua_num_max(m, *v); } m }",
    ],
}


class RustEmitter(Emitter):
    ext = "rs"
    self_name = "self"
    reserved = {
        "as", "async", "await", "break", "const", "continue", "crate", "dyn", "else", "enum", "extern", "false",
        "fn", "for", "if", "impl", "in", "let", "loop", "match", "mod", "move", "mut", "pub", "ref", "return",
        "self", "Self", "static", "struct", "super", "trait", "true", "type", "unsafe", "use", "where", "while",
        "abstract", "become", "box", "do", "final", "macro", "override", "priv", "typeof", "unsized", "virtual",
        "yield", "try", "main", "Show", "String", "Vec", "Option", "Some", "None", "Box", "Default", "Clone", "Rc",
        "RefCell",
    }

    def __init__(self, program: Any):
        super().__init__(program)
        self._tmp = 0
        self._eq_helpers: dict[str, list[str]] = {}
        self._has_helpers: dict[str, list[str]] = {}

    def tmp(self, prefix: str) -> str:
        self._tmp += 1
        return f"_{prefix}{self._tmp}"

    def comment(self, text: str) -> str:
        return "// " + text.replace("\n", " ")

    # -- types -----------------------------------------------------------------
    def tn(self, t: Any) -> str:
        if t == INT:
            return "i64"
        if t == FLOAT:
            return "f64"
        if t == NUMBER:
            return "_UnilinguaNumber"
        if t == STRING:
            return "String"
        if t == BOOL:
            return "bool"
        if t == VOID:
            return "()"
        if is_list(t):
            return f"Rc<RefCell<Vec<{self.tn(t[1])}>>>"
        if is_obj(t):
            return f"Rc<RefCell<{t[1]}>>"
        return "i64"

    def default(self, t: Any) -> str:
        if t == INT:
            return "0"
        if t == FLOAT:
            return "0.0"
        if t == NUMBER:
            return "_unilingua_num_i(0)"
        if t == STRING:
            return "String::new()"
        if t == BOOL:
            return "false"
        if is_list(t):
            return "Rc::new(RefCell::new(Vec::new()))"
        return f"Rc::new(RefCell::new({t[1]}::default()))"

    @staticmethod
    def copy_type(t: Any) -> bool:
        return t in (INT, FLOAT, NUMBER, BOOL, VOID)

    # -- program -----------------------------------------------------------------
    def generate(self) -> str:
        for cls in self.ty.classes.values():
            self.emit_class(cls)
            self.w()
        for info in self.ty.funcs.values():
            self.emit_function(info)
            self.w()
        self.scope = self.ty.main
        self.w("fn main() {")
        self.level += 1
        for name, t in self.ty.main.vars.items():
            self.w(f"let mut {self.name(name)}: {self.tn(t)} = {self.default(t)};")
        self.block(self.top_level())
        self.level -= 1
        self.w("}")
        body = "\n".join(self.out).rstrip()
        head = ["#![allow(warnings)]", "use std::cell::RefCell;", "use std::rc::Rc;", ""]
        generated = [line for lines in list(self._eq_helpers.values()) + list(self._has_helpers.values())
                     for line in lines]
        used = body + "\n" + "\n".join(generated) + ("\nShow" if "Show::show" in body else "") + ("\nbat" if ".bat_mut(" in body else "")
        helpers = self.gate(_HELPERS, used)
        return "\n".join(head + helpers + generated + [""]) + "\n" + body + "\n"

    def params_code(self, info: FuncInfo) -> str:
        parts = [f"mut {self.name(name)}: {self.tn(t)}" for name, t in info.params]
        for g in sorted(info.reads):
            parts.append(f"mut {self.name(g)}: {self.tn(self.ty.main.vars[g])}")
        return ", ".join(parts)

    def hidden_args(self, info: FuncInfo) -> list[str]:
        return [self.name(g) + ("" if self.copy_type(self.ty.main.vars[g]) else ".clone()") for g in sorted(info.reads)]

    def locals_of(self, info: FuncInfo) -> None:
        params = {p[0] for p in info.params}
        for name, t in info.vars.items():
            if name in params or name == "self":
                continue
            self.w(f"let mut {self.name(name)}: {self.tn(t)} = {self.default(t)};")

    def body(self, info: FuncInfo) -> None:
        self.scope = info
        self.level += 1
        self.locals_of(info)
        self.block(info.node.body)
        if info.ret != VOID and not (info.node.body and type(info.node.body[-1]).__name__ == "ReturnStmt"):
            self.w(f'panic!("function `{info.name}` ended without RETURN");')
        self.level -= 1

    def emit_function(self, info: FuncInfo) -> None:
        self.self_name = "self"
        ret = "" if info.ret == VOID else f" -> {self.tn(info.ret)}"
        self.w(f"fn {self.name(info.name)}({self.params_code(info)}){ret} {{")
        self.body(info)
        self.w("}")

    def emit_class(self, cls: Any) -> None:
        self.w("#[derive(Default, Clone)]")
        self.w(f"struct {cls.name} {{")
        for fname, ft in cls.fields.items():
            self.w(f"    {self.name(fname)}: {self.tn(ft)},")
        self.w("}")
        self.w(f"impl {cls.name} {{")
        self.level += 1
        wrap = f"Rc<RefCell<{cls.name}>>"
        if cls.init:
            self.self_name = "obj"
            self.w(f"fn new({self.params_code(cls.init)}) -> {wrap} {{")
            self.level += 1
            self.w(f"let mut obj = {cls.name}::default();")
            self.level -= 1
            self.body(cls.init)
            self.level += 1
            self.w("Rc::new(RefCell::new(obj))")
            self.level -= 1
            self.w("}")
        else:
            self.w(f"fn new() -> {wrap} {{ Rc::new(RefCell::new({cls.name}::default())) }}")
        self.self_name = "self"
        for m in cls.methods.values():
            ret = "" if m.ret == VOID else f" -> {self.tn(m.ret)}"
            params = self.params_code(m)
            self.w(f"fn {self.name(m.name)}(&mut self{', ' + params if params else ''}){ret} {{")
            self.body(m)
            self.w("}")
        self.level -= 1
        self.w("}")

    # -- places and values -------------------------------------------------------
    def is_self(self, node: tuple) -> bool:
        return node[0] == "name" and node[1] in ("self", "this")

    def rc(self, node: tuple) -> str:
        """An Rc (list or object) place, without cloning it."""
        kind = node[0]
        if kind == "name":
            return self.x_name(node)
        if kind == "attr":
            return self.field(node)
        if kind == "index":
            return self.element(node)
        return self.expr(node)

    def field(self, n: tuple) -> str:
        if self.is_self(n[1]):
            return f"{self.self_name}.{self.name(n[2])}"
        return f"{self.rc(n[1])}.borrow().{self.name(n[2])}"

    def element(self, n: tuple) -> str:
        return f"(*{self.rc(n[1])}.borrow().bat({self.val(n[2], INT)}))"

    def expr(self, node: tuple) -> str:
        code = super().expr(node)
        if node[0] in ("name", "attr", "index") and not self.copy_type(self.tt(node)):
            return f"{code}.clone()"
        return code

    def x_name(self, n: tuple) -> str:
        if n[1] in ("self", "this"):
            return self.self_name
        return self.name(n[1])

    def x_attr(self, n: tuple) -> str:
        return self.field(n)

    def x_index(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return f"_unilingua_char(&{self.expr(n[1])}, {self.val(n[2], INT)})"
        return self.element(n)

    def int_to_float(self, code: str) -> str:
        return f"(({code}) as f64)"

    def bad_value(self, code: str, dst: Any, msg: str) -> str:
        import json as _json
        return "{ let _ = (" + code + "); panic!(" + _json.dumps(msg) + ") }"

    def list_coerce(self, code: str, src: Any, dst: Any) -> str:
        se, de = src[1], dst[1]
        conv = {(INT, FLOAT): "|x: &i64| *x as f64",
                (INT, NUMBER): "|x: &i64| _unilingua_num_i(*x)",
                (FLOAT, NUMBER): "|x: &f64| _unilingua_num_f(*x)",
                (NUMBER, INT): "|x: &_UnilinguaNumber| _unilingua_num_to_int(*x)",
                (NUMBER, FLOAT): "|x: &_UnilinguaNumber| _unilingua_num_to_float(*x)"}.get((se, de))
        if conv:
            return f"_unilingua_list_convert({code}, {conv})"
        if is_list(se) and is_list(de):
            inner = self.coerce("x.clone()", se, de)
            return f"_unilingua_list_convert({code}, |x: &{self.tn(se)}| {inner})"
        return self.bad_value(code, dst, self._bad_msg(src, dst))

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

    def num_bin(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        wa, wb = self._wrap_num(a, lt), self._wrap_num(b, rt)
        if op == "/":
            return f"_unilingua_div(_unilingua_num_to_float({wa}), _unilingua_num_to_float({wb}))"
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

    def x_cmp(self, n: tuple) -> str:
        if len(n[2]) == 1:
            op, right = n[2][0]
            return self.compare(op, n[1], right)
        operands = [n[1]] + [right for _, right in n[2]]
        temps = [self.tmp("s") for _ in operands]
        expr = self.compare_codes(n[2][-1][0], operands[-2], temps[-2], operands[-1], temps[-1])
        for i in range(len(n[2]) - 2, -1, -1):
            expr = f"({self.compare_codes(n[2][i][0], operands[i], temps[i], operands[i + 1], temps[i + 1])} && {{ let {temps[i + 2]} = {self.expr(operands[i + 2])}; {expr} }})"
        return f"{{ let {temps[0]} = {self.expr(operands[0])}; let {temps[1]} = {self.expr(operands[1])}; {expr} }}"

    def false_after(self, a: str, b: str) -> str:
        return f"_unilingua_false(&({a}), &({b}))"

    def eq_code(self, lt: Any, a: str, rt: Any, b: str) -> str:
        if is_obj(lt):
            # Class instances compare by identity, as in the reference.
            return f"Rc::ptr_eq(&{a}, &{b})"
        a2, b2 = self.num_pair(a, lt, b, rt)
        return f"({a2} == {b2})"

    def order_code(self, op: str, lt: Any, a: str, rt: Any, b: str) -> str:
        a2, b2 = self.num_pair(a, lt, b, rt)
        return f"({a2} {op} {b2})"

    # -- typed equality/membership helpers -----------------------------------
    # Vec::contains and == need PartialEq on the element type, which class
    # instances (Rc<RefCell<P>>) do not have: [[a]] contains [a] failed to
    # compile (Round 6 R5-03). Generate one helper per list type instead,
    # applying identity semantics to instances at any nesting depth.
    def _mangle(self, t: Any) -> str:
        if is_list(t):
            return "list_" + self._mangle(t[1])
        if is_obj(t):
            return "obj_" + t[1]
        return str(t)

    def _elem_eq(self, elem: Any, x: str, y: str) -> str:
        if is_obj(elem):
            return f"Rc::ptr_eq({x}, {y})"
        if is_list(elem):
            return f"{self._eq_helper(elem)}({x}, {y})"
        return f"({x} == {y})"

    def _eq_helper(self, t: Any) -> str:
        name = "_unilingua_eq_" + self._mangle(t)
        if name not in self._eq_helpers:
            self._eq_helpers[name] = []  # reserve first: nested helpers register after
            elem = t[1]
            self._eq_helpers[name] = [
                f"fn {name}(a: &{self.tn(t)}, b: &{self.tn(t)}) -> bool {{",
                "    let a = a.borrow();",
                "    let b = b.borrow();",
                f"    a.len() == b.len() && a.iter().zip(b.iter()).all(|(x, y)| {self._elem_eq(elem, 'x', 'y')})",
                "}",
            ]
        return name

    def _has_helper(self, t: Any) -> str:
        name = "_unilingua_has_" + self._mangle(t)
        if name not in self._has_helpers:
            self._has_helpers[name] = []
            elem = t[1]
            self._has_helpers[name] = [
                f"fn {name}(seq: &{self.tn(t)}, item: &{self.tn(elem)}) -> bool {{",
                f"    seq.borrow().iter().any(|e| {self._elem_eq(elem, 'e', 'item')})",
                "}",
            ]
        return name

    # -- statements ----------------------------------------------------------------
    def s_ReturnStmt(self, s: Any) -> None:
        if self.scope.cls and self.scope.name.lower() in ("init", "constructor"):
            self.w("return Rc::new(RefCell::new(obj));")
            return
        if s.expr:
            node = tree(s.expr)
            self.w(f"return {self.val(node, self.scope.ret)};")
        else:
            self.w("return;")

    def s_AssignStmt(self, s: Any) -> None:
        node = tree(s.expr)
        self.w(f"{self.name(s.name)} = {self.val(node, self.scope.vars.get(s.name))};")

    def s_SetAttrStmt(self, s: Any) -> None:
        node = tree(s.expr)
        target = tree(s.target)
        if target[0] != "attr":
            raise CodegenError("cannot assign to this target")
        v = self.tmp("v")
        value = self.val(node, self.tt(target))
        if self.is_self(target[1]):
            self.w(f"{{ let {v} = {value}; {self.self_name}.{self.name(target[2])} = {v}; }}")
        else:
            holder = self.tmp("base")
            self.w(f"{{ let {holder} = {self.rc(target[1])}.clone(); let {v} = {value}; {holder}.borrow_mut().{self.name(target[2])} = {v}; }}")

    def s_SetIndexStmt(self, s: Any) -> None:
        base = tree(s.name)
        value = tree(s.expr)
        bt = self.tt(base)
        elem = bt[1] if is_list(bt) else INT
        i, v, holder = self.tmp("i"), self.tmp("v"), self.tmp("base")
        self.w(f"{{ let {holder} = {self.rc(base)}.clone(); let {i} = {self.val(tree(s.index), INT)}; let {v} = {self.val(value, elem)}; *{holder}.borrow_mut().bat_mut({i}) = {v}; }}")

    def s_AddStmt(self, s: Any) -> None:
        node = tree(s.expr)
        t = self.scope.vars.get(s.name) or self.ty.main.vars.get(s.name)
        et = self.tt(node)
        if t == BOOL or et == BOOL:
            raise CodegenError("true/false is not a number: += needs numbers")
        if t == NUMBER or et == NUMBER:
            code = self.coerce(self.num_bin("+", self.name(s.name), t, self.expr(node), et), NUMBER, t)
        elif t in (INT, FLOAT) and et in (INT, FLOAT):
            result = FLOAT if FLOAT in (t, et) else INT
            code = self.coerce(self.arith("+", self.name(s.name), t, self.expr(node), et), result, t)
        elif t == STRING or et == STRING:
            code = self.coerce(self.concat([(self.name(s.name), t), (self.expr(node), et)]), STRING, t)
        elif is_list(t) and is_list(et):
            code = self.coerce(self.list_concat(self.name(s.name), self.expr(node), t), et, t)
        else:
            code = self.bad_value(self.expr(node), t, self._bad_msg(et, t))
        self.w(f"{self.name(s.name)} = {code};")

    def s_AppendStmt(self, s: Any) -> None:
        value = tree(s.expr)
        target = tree(s.name)
        bt = self.tt(target)
        elem = bt[1] if is_list(bt) else INT
        v, holder = self.tmp("v"), self.tmp("base")
        self.w(f"{{ let {holder} = {self.rc(target)}.clone(); let {v} = {self.val(value, elem)}; {holder}.borrow_mut().push({v}); }}")

    def s_PrintStmt(self, s: Any) -> None:
        node = tree(s.expr)
        self.w(f'println!("{{}}", {self.show(self.expr(node), self.tt(node))});')

    def show(self, code: str, t: Any) -> str:
        return code if t == STRING else f"Show::show(&({code}))"

    def s_ForStmt(self, s: Any) -> None:
        it = tree(s.iterable)
        var = self.name(s.var)
        parts = self.range_parts(it)
        loop_name = self.tmp("x")
        if parts:
            start, end, step = parts
            lo, hi = self.val(start, INT), self.val(end, INT)
            if "borrow" in lo or "borrow" in hi:
                # A borrow temporary in the range expression would live for
                # the whole loop and panic when the body mutates the list
                # (for i in 0 to LENGTH OF xs - 1 / SET xs[i] TO ...).
                # Bind the bounds first so the borrow ends before the loop.
                lo_name, hi_name = self.tmp("lo"), self.tmp("hi")
                self.w(f"let {lo_name} = {lo};")
                self.w(f"let {hi_name} = {hi};")
                lo, hi = lo_name, hi_name
            counter, done, hi_name = self.tmp("n"), self.tmp("done"), self.tmp("hi")
            cmp = "<=" if step > 0 else ">="
            self.w(f"let mut {counter}: i64 = {lo};")
            self.w(f"let {hi_name}: i64 = {hi};")
            self.w(f"let mut {done} = false;")
            self.w(f"while !{done} && {counter} {cmp} {hi_name} {{")
            self.level += 1
            self.w(f"let {loop_name} = {counter};")
            self.w(f"if ({hi_name} as i128 - {counter} as i128).abs() < ({step} as i128).abs() {{ {done} = true; }} else {{ {counter} += {step}; }}")
            self.level -= 1
        else:
            holder = self.tmp("it")
            self.w(f"let {holder} = {self.rc(it)}.borrow().clone();")
            self.w(f"for {loop_name} in {holder} {{")
        self.level += 1
        vt = self.scope.vars.get(s.var)
        if parts:
            elem = INT
        else:
            it_type = self.tt(it)
            elem = it_type[1] if is_list(it_type) else None
        self.w(f"{var} = {self.coerce(loop_name, elem, vt) if elem is not None else loop_name};")
        self.block(s.body)
        self.level -= 1
        self.w("}")

    # -- expressions -----------------------------------------------------------------
    def x_num(self, n: tuple) -> str:
        if isinstance(n[1], int) and abs(n[1]) > 2 ** 63 - 1:
            raise CodegenError(f"whole number {n[1]} does not fit in signed 64 bits")
        return repr(n[1])

    def int64_min(self) -> str:
        return "i64::MIN"

    def neg_int(self, a: str) -> str:
        return f"_unilingua_neg_i({a})"

    def list_concat(self, a: str, b: str, lt: Any) -> str:
        left, right, out = self.tmp("a"), self.tmp("b"), self.tmp("v")
        return ("{ let " + left + " = " + a + "; let " + right + " = " + b +
                "; let mut " + out + " = " + left + ".borrow().clone(); " +
                out + ".extend(" + right + ".borrow().iter().cloned()); Rc::new(RefCell::new(" + out + ")) }")

    def str_lit(self, value: str) -> str:
        return f"String::from({super().str_lit(value)})"

    def x_list(self, n: tuple) -> str:
        elem = self.tt(n)[1]
        if not n[1]:
            return "Rc::new(RefCell::new(Vec::new()))"
        return "Rc::new(RefCell::new(vec![" + ", ".join(self.val(e, elem) for e in n[1]) + "]))"

    def x_len(self, n: tuple) -> str:
        if self.tt(n[1]) == STRING:
            return f"({self.expr(n[1])}.chars().count() as i64)"
        return f"({self.rc(n[1])}.borrow().len() as i64)"

    def x_range(self, n: tuple) -> str:
        step = self.val(n[3], INT) if n[3] is not None else "1"
        return f"_unilingua_range({self.val(n[1], INT)}, {self.val(n[2], INT)}, {step})"

    def x_new(self, n: tuple) -> str:
        cls = self.ty.classes[n[1]]
        params = cls.init.params if cls.init else []
        args = [self.val(a, p[1]) for a, p in zip(n[2], params)]
        if cls.init:
            args += self.hidden_args(cls.init)
        return f"{n[1]}::new({', '.join(args)})"

    def num_pair(self, a: str, lt: Any, b: str, rt: Any):
        if lt == FLOAT and rt == INT:
            return a, f"(({b}) as f64)"
        if lt == INT and rt == FLOAT:
            return f"(({a}) as f64)", b
        return a, b

    def arith(self, op: str, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return {"+" : "_unilingua_add_i", "-": "_unilingua_sub_i", "*": "_unilingua_mul_i"}[op] + f"({a}, {b})"
        a, b = self.num_pair(a, lt, b, rt)
        return {"+" : "_unilingua_add_f", "-": "_unilingua_sub_f", "*": "_unilingua_mul_f"}[op] + f"({a}, {b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_unilingua_div((({a}) as f64), (({b}) as f64))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_mod({a}, {b})"
        return f"_unilingua_fmod((({a}) as f64), (({b}) as f64))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_unilingua_pow_i({a}, {b})"
        return f"_unilingua_pow((({a}) as f64), (({b}) as f64))"

    def concat(self, parts: list) -> str:
        pieces = [code if t == STRING else self.show(code, t) for code, t in parts]
        return 'format!("' + "{}" * len(pieces) + '", ' + ", ".join(pieces) + ")"

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        lt = self.tt(left)
        a = self.rc(left) if is_obj(lt) and op in ("==", "!=") else self.expr(left)
        b = self.rc(right) if is_obj(lt) and op in ("==", "!=") else self.expr(right)
        return self.compare_codes(op, left, a, right, b)

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"{self._has_helper(seq_type)}(&({seq}), &({item}))"

    def str_contains(self, text: str, part: str) -> str:
        return f"{text}.contains({part}.as_str())"

    def list_eq_codes(self, left: tuple, a: str, b: str, eq_type: Any = None) -> str:
        return f"{self._eq_helper(eq_type or self.tt(left))}(&({a}), &({b}))"

    def lend(self, codes: list[str], build) -> str:
        """Evaluate arguments into temporaries first, so a borrow of `db[i]` has ended
        before the callee borrows `db` again (RefCell would otherwise panic)."""
        if not any("borrow" in c for c in codes):
            return build(codes)
        names = [self.tmp("a") for _ in codes]
        lets = " ".join(f"let {n} = {c};" for n, c in zip(names, codes))
        return "{ " + lets + " " + build(names) + " }"

    def call_user(self, fname: str, args: list[tuple]) -> str:
        info = self.ty.funcs[fname]
        codes = [self.val(a, p[1]) for a, p in zip(args, info.params)]
        return self.lend(codes, lambda c: f"{self.name(fname)}({', '.join(c + self.hidden_args(info))})")

    def call_method(self, base: tuple, method: str, args: list[tuple]) -> str:
        bt = self.tt(base)
        info = self.ty.classes[bt[1]].methods[method]
        codes = [self.val(a, p[1]) for a, p in zip(args, info.params)]
        if self.is_self(base):
            return self.lend(codes, lambda c: f"{self.self_name}.{self.name(method)}({', '.join(c + self.hidden_args(info))})")
        # Receiver first, then arguments in order, each into a temporary so
        # no RefCell borrow is held while the next piece is worked out.
        recv_name = self.tmp("r")
        names = [self.tmp("a") for _ in codes]
        lets = " ".join(f"let {n} = {c};" for n, c in zip(names, codes))
        call_args = ", ".join(names + self.hidden_args(info))
        return (f"{{ let {recv_name} = {self.rc(base)}.clone(); {lets} "
                f"let mut {recv_name}_g = {recv_name}.borrow_mut(); {recv_name}_g.{self.name(method)}({call_args}) }}")

    def call_builtin(self, fname: str, args: list[tuple]) -> str:
        a = [self.expr(x) for x in args]
        if fname == "MEM_NEW":
            return f"_unilingua_mem_new({self.val(args[0], INT)})"
        if fname == "MEM_GET":
            return f"{self.rc(args[0])}.borrow()[({self.val(args[1], INT)}) as usize]"
        if fname == "MEM_SET":
            return f"_unilingua_set(&{self.rc(args[0])}, {self.val(args[1], INT)}, {self.val(args[2], INT)})"
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        t = self.tt(args[0])
        cast = "f64" if t == FLOAT else "i64"
        if fname == "abs":
            if t == NUMBER:
                return self.num_abs(a[0])
            if t == INT:
                return f"_unilingua_abs_i({a[0]})"
            return f"(({a[0]}) as {cast}).abs()"
        if fname == "sum" or (fname in ("min", "max") and len(args) == 1 and is_list(self.tt(args[0]))):
            elem = self.tt(args[0])[1] or INT
            name = {INT: "int", FLOAT: "float", NUMBER: "number"}[elem]
            return f"_unilingua_{fname}_{name}(&{self.val(args[0], ('list', elem))})"
        if fname in ("min", "max"):
            types = [self.tt(x) for x in args]
            if NUMBER in types:
                return self.num_minmax(fname, a, types)
            cast = "f64" if FLOAT in types else "i64"
            out = f"(({a[0]}) as {cast})"
            for c in a[1:]:
                out = f"{out}.{fname}(({c}) as {cast})"
            return out
        return super().call_builtin(fname, args)


def generate_rust(program: Any) -> str:
    return RustEmitter(program).generate()
