"""Rust target (typed). See babel_codegen.py for the shared walker.

Ownership rules the generator follows so any Babel program compiles:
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

from babel_codegen import CodegenError, Emitter, is_list, is_obj
from babel_typer import BOOL, FLOAT, INT, STRING, VOID, FuncInfo, tree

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
    "_babel_char": [
        "fn _babel_char(s: &str, i: i64) -> String {",
        "    let k = if i < 0 { s.chars().count() as i64 + i } else { i };",
        "    s.chars().nth(k as usize).expect(\"text position out of range\").to_string()",
        "}",
    ],
    "_babel_add_i": ["fn _babel_add_i(a: i64, b: i64) -> i64 { a.checked_add(b).expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_babel_sub_i": ["fn _babel_sub_i(a: i64, b: i64) -> i64 { a.checked_sub(b).expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_babel_mul_i": ["fn _babel_mul_i(a: i64, b: i64) -> i64 { a.checked_mul(b).expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_babel_neg_i": ["fn _babel_neg_i(a: i64) -> i64 { a.checked_neg().expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_babel_abs_i": ["fn _babel_abs_i(a: i64) -> i64 { a.checked_abs().expect(\"whole number overflow: whole numbers must fit in signed 64 bits\") }"],
    "_babel_pow_i": [
        "fn _babel_pow_i(a: i64, b: i64) -> i64 {",
        "    if a == 0 { return if b == 0 { 1 } else { 0 }; }",
        "    if a == 1 { return 1; }",
        "    if a == -1 { return if b % 2 == 0 { 1 } else { -1 }; }",
        "    let mut r: i64 = 1;",
        "    for _ in 0..b { r = _babel_mul_i(r, a); }",
        "    r",
        "}",
    ],
    "_babel_finite": [
        "fn _babel_finite(v: f64) -> f64 {",
        "    if !v.is_finite() { panic!(\"number too large: decimal result is not finite\"); }",
        "    v",
        "}",
    ],
    "_babel_add_f": ["fn _babel_add_f(a: f64, b: f64) -> f64 { _babel_finite(a + b) }"],
    "_babel_sub_f": ["fn _babel_sub_f(a: f64, b: f64) -> f64 { _babel_finite(a - b) }"],
    "_babel_mul_f": ["fn _babel_mul_f(a: f64, b: f64) -> f64 { _babel_finite(a * b) }"],
    "_babel_div": [
        "fn _babel_div(a: f64, b: f64) -> f64 {",
        "    if b == 0.0 { panic!(\"cannot divide by zero\"); }",
        "    _babel_finite(a / b)",
        "}",
    ],
    "_babel_pow": [
        "fn _babel_pow(a: f64, b: f64) -> f64 {",
        "    if a == 0.0 && b < 0.0 { panic!(\"cannot divide by zero (zero to a negative power)\"); }",
        "    let r = a.powf(b);",
        "    if r.is_nan() { panic!(\"that power has no real-number answer\"); }",
        "    _babel_finite(r)",
        "}",
    ],
    "_babel_mod": [
        "fn _babel_mod(a: i64, b: i64) -> i64 {",
        "    if b == 0 { panic!(\"cannot divide by zero (remainder by zero)\"); }",
        "    if b == -1 { return 0; }",
        "    ((a % b) + b) % b",
        "}",
    ],
    "_babel_fmod": [
        "fn _babel_fmod(a: f64, b: f64) -> f64 {",
        "    if b == 0.0 { panic!(\"cannot divide by zero (remainder by zero)\"); }",
        "    let r = a % b;",
        "    if r != 0.0 && ((r < 0.0) != (b < 0.0)) { r + b } else { r }",
        "}",
    ],
    "_babel_to_int": [
        "fn _babel_to_int(v: f64) -> i64 {",
        "    if v != v.floor() || v < -9223372036854775808.0 || v >= 9223372036854775808.0 {",
        "        panic!(\"whole number overflow: whole numbers must fit in signed 64 bits\");",
        "    }",
        "    v as i64",
        "}",
    ],
    "_babel_range": [
        "fn _babel_range(start: i64, end: i64, step: i64) -> Rc<RefCell<Vec<i64>>> {",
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
    "_babel_set": ["fn _babel_set(b: &Rc<RefCell<Vec<i64>>>, i: i64, v: i64) -> i64 { b.borrow_mut()[i as usize] = v; v }"],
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
        if t == STRING:
            return "String::new()"
        if t == BOOL:
            return "false"
        if is_list(t):
            return "Rc::new(RefCell::new(Vec::new()))"
        return f"Rc::new(RefCell::new({t[1]}::default()))"

    @staticmethod
    def copy_type(t: Any) -> bool:
        return t in (INT, FLOAT, BOOL, VOID)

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
        used = body + ("\nShow" if "Show::show" in body else "") + ("\nbat" if ".bat_mut(" in body else "")
        helpers = self.gate(_HELPERS, used)
        return "\n".join(head + helpers + [""]) + "\n" + body + "\n"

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
        return f"(*{self.rc(n[1])}.borrow().bat({self.expr(n[2])}))"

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
            return f"_babel_char(&{self.expr(n[1])}, {self.expr(n[2])})"
        return self.element(n)

    def coerce(self, code: str, src: Any, dst: Any) -> str:
        if dst == FLOAT and src == INT:
            return f"(({code}) as f64)"
        if dst == INT and src == FLOAT:
            return f"_babel_to_int({code})"
        return code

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

    def compare_codes(self, op: str, left: tuple, a: str, right: tuple, b: str) -> str:
        if op in ("in", "not in"):
            rt = self.tt(right)
            code = self.str_contains(b, a) if rt == STRING else self.contains(b, rt, a)
            return code if op == "in" else f"(!{code})"
        if op in ("==", "!=") and is_list(self.tt(left)):
            code = f"({a} == {b})"
            return code if op == "==" else f"(!{code})"
        lt = self.tt(left)
        if is_obj(lt) and op in ("==", "!="):
            same = f"Rc::ptr_eq(&{a}, &{b})"
            return same if op == "==" else f"(!{same})"
        a2, b2 = self.num_pair(a, lt, b, self.tt(right))
        return f"({a2} {op} {b2})"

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
        self.w(f"{{ let {holder} = {self.rc(base)}.clone(); let {i} = {self.expr(tree(s.index))}; let {v} = {self.val(value, elem)}; *{holder}.borrow_mut().bat_mut({i}) = {v}; }}")

    def s_AddStmt(self, s: Any) -> None:
        node = tree(s.expr)
        t = self.scope.vars.get(s.name) or self.ty.main.vars.get(s.name)
        if t in (INT, FLOAT) and self.tt(node) in (INT, FLOAT):
            code = self.arith("+", self.name(s.name), t, self.expr(node), self.tt(node))
            self.w(f"{self.name(s.name)} = {code};")
        else:
            self.w(f"{self.name(s.name)} += {self.val(node, t)};")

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
            lo, hi = self.expr(start), self.expr(end)
            if "borrow" in lo or "borrow" in hi:
                # A borrow temporary in the range expression would live for
                # the whole loop and panic when the body mutates the list
                # (for i in 0 to LENGTH OF xs - 1 / SET xs[i] TO ...).
                # Bind the bounds first so the borrow ends before the loop.
                lo_name, hi_name = self.tmp("lo"), self.tmp("hi")
                self.w(f"let {lo_name} = {lo};")
                self.w(f"let {hi_name} = {hi};")
                lo, hi = lo_name, hi_name
            if step > 0:
                seq = f"({lo}..={hi})" + (f".step_by({step})" if step != 1 else "")
            else:
                seq = f"({hi}..={lo}).rev()" + (f".step_by({-step})" if step != -1 else "")
            self.w(f"for {loop_name} in {seq} {{")
        else:
            holder = self.tmp("it")
            self.w(f"let {holder} = {self.rc(it)}.borrow().clone();")
            self.w(f"for {loop_name} in {holder} {{")
        self.level += 1
        self.w(f"{var} = {loop_name};")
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
        return f"_babel_neg_i({a})"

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
        step = self.expr(n[3]) if n[3] is not None else "1"
        return f"_babel_range({self.expr(n[1])}, {self.expr(n[2])}, {step})"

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
            return {"+" : "_babel_add_i", "-": "_babel_sub_i", "*": "_babel_mul_i"}[op] + f"({a}, {b})"
        a, b = self.num_pair(a, lt, b, rt)
        return {"+" : "_babel_add_f", "-": "_babel_sub_f", "*": "_babel_mul_f"}[op] + f"({a}, {b})"

    def div(self, a: str, lt: Any, b: str, rt: Any) -> str:
        return f"_babel_div((({a}) as f64), (({b}) as f64))"

    def mod(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_mod({a}, {b})"
        return f"_babel_fmod((({a}) as f64), (({b}) as f64))"

    def power(self, a: str, lt: Any, b: str, rt: Any) -> str:
        if lt == INT and rt == INT:
            return f"_babel_pow_i({a}, {b})"
        return f"_babel_pow((({a}) as f64), (({b}) as f64))"

    def concat(self, parts: list) -> str:
        pieces = [code if t == STRING else self.show(code, t) for code, t in parts]
        return 'format!("' + "{}" * len(pieces) + '", ' + ", ".join(pieces) + ")"

    def compare(self, op: str, left: tuple, right: tuple) -> str:
        lt = self.tt(left)
        a = self.rc(left) if is_obj(lt) and op in ("==", "!=") else self.expr(left)
        b = self.rc(right) if is_obj(lt) and op in ("==", "!=") else self.expr(right)
        return self.compare_codes(op, left, a, right, b)

    def contains(self, seq: str, seq_type: Any, item: str) -> str:
        return f"{seq}.borrow().contains(&{item})"

    def str_contains(self, text: str, part: str) -> str:
        return f"{text}.contains({part}.as_str())"

    def list_eq_codes(self, left: tuple, a: str, b: str) -> str:
        return f"({a} == {b})"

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
            return f"Rc::new(RefCell::new(vec![0; ({a[0]}) as usize]))"
        if fname == "MEM_GET":
            return f"{self.rc(args[0])}.borrow()[({a[1]}) as usize]"
        if fname == "MEM_SET":
            return f"_babel_set(&{self.rc(args[0])}, {a[1]}, {a[2]})"
        if fname in ("MEM_LEN", "len"):
            return self.x_len(("len", args[0]))
        t = self.tt(args[0])
        cast = "f64" if t == FLOAT else "i64"
        if fname == "abs":
            if t == INT:
                return f"_babel_abs_i({a[0]})"
            return f"(({a[0]}) as {cast}).abs()"
        if fname in ("min", "max"):
            return f"(({a[0]}) as {cast}).{fname}(({a[1]}) as {cast})"
        return super().call_builtin(fname, args)


def generate_rust(program: Any) -> str:
    return RustEmitter(program).generate()
