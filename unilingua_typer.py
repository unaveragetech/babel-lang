"""Static type inference for Unilingua programs.

Every statically typed target (Java, C++, C, Rust, TypeScript) needs to know the
type of every variable, parameter, field and return value. This module works
them out once, from the expression trees in unilingua_expr, so the code generators
never have to guess from text.

Types are plain values:
    "int" "float" "string" "bool" "void"
    "number"              a whole number or a decimal, decided at run time:
                          the result of int ** int, whose exponent can turn
                          negative (2 ** -1 is 0.5) or stay whole (3 ** 34
                          is exact). Typed targets carry it as a tagged value
                          so neither case loses precision.
    ("list", elem)        elem is a type
    ("obj", "ClassName")

Rules: a variable takes the type of its first assignment; int widens to float;
`x: int = ...` pins a type; an unannotated parameter takes its type from the
first call; an empty list takes its element type from the first APPEND.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from unilingua_expr import ExprError, parse_expression

Type = Any

INT, FLOAT, STRING, BOOL, VOID, NUMBER = "int", "float", "string", "bool", "void", "number"


class TypeProblem(Exception):
    pass


_tree_cache: dict[str, tuple] = {}


def tree(text: str) -> tuple:
    node = _tree_cache.get(text)
    if node is None:
        try:
            node = parse_expression(text)
        except ExprError as exc:
            raise TypeProblem(f"`{text}` is not valid: {exc}") from exc
        _tree_cache[text] = node
    return node


@dataclass
class FuncInfo:
    name: str
    params: list[list[Any]]            # [name, type-or-None]
    ret: Type = None
    ret_declared: bool = False
    declared_params: set[str] = field(default_factory=set)  # params with a written annotation
    vars: dict[str, Type] = field(default_factory=dict)
    pinned: set[str] = field(default_factory=set)
    # Names whose list value may alias a list with a written element
    # contract (declared variable/parameter/return/field). Appending a
    # wider element type must not widen these: the contract belongs to
    # the object, so the append is an error, not a conversion copy that
    # silently detaches the alias (Round 3 finding R3-04).
    declared_alias: set[str] = field(default_factory=set)
    declared_loop_types: dict[str, Type] = field(default_factory=dict)
    ret_alias: bool = False  # returns a list carrying a written contract
    loop_vars: set[str] = field(default_factory=set)
    plain: set[str] = field(default_factory=set)       # names also set outside a FOR header
    reads: set[str] = field(default_factory=set)       # globals read
    calls: set[str] = field(default_factory=set)       # user functions called
    method_calls: set[tuple] = field(default_factory=set)  # (class, method) called
    new_classes: set[str] = field(default_factory=set)     # classes constructed
    node: Any = None
    cls: Optional[str] = None
    is_main: bool = False

    def owns_loop_var(self, name: str) -> bool:
        """True when `name` exists only as a FOR variable (so the loop declares it)."""
        return name in self.loop_vars and name not in self.plain and name not in self.params_names()


@dataclass
class ClassInfo:
    name: str
    fields: dict[str, Type] = field(default_factory=dict)
    declared_fields: set[str] = field(default_factory=set)  # fields assigned a declared-contract list
    methods: dict[str, FuncInfo] = field(default_factory=dict)
    init: Optional[FuncInfo] = None
    node: Any = None


def parse_type(text: Optional[str], classes: set[str]) -> Type:
    if not text:
        return None
    t = text.strip()
    low = t.lower()
    if low in ("int", "integer"):
        return INT
    if low in ("float", "double"):
        return FLOAT
    if low == "number":
        return NUMBER
    if low in ("string", "str", "text"):
        return STRING
    if low in ("bool", "boolean"):
        return BOOL
    if low == "void":
        return VOID
    m = re.fullmatch(r"(?:array|list)\[(.+)\]", t, re.IGNORECASE)
    if m:
        return ("list", parse_type(m.group(1), classes) or INT)
    if t in classes:
        return ("obj", t)
    return None


def _wider_list(a: Type, b: Type) -> bool:
    """True when list type `a` is a widening of list type `b`."""
    if not (isinstance(a, tuple) and isinstance(b, tuple) and a[0] == b[0] == "list"):
        return False
    if a[1] == b[1]:
        return False
    if a[1] in (FLOAT, NUMBER) and b[1] in (INT, FLOAT):
        return True
    return _wider_list(a[1], b[1])


def merge(old: Type, new: Type) -> Type:
    if old is None:
        return new
    if new is None or old == new:
        return old
    if {old, new} == {INT, FLOAT}:
        return FLOAT
    if NUMBER in (old, new) and {old, new} <= {INT, FLOAT, NUMBER}:
        return NUMBER
    if isinstance(old, tuple) and isinstance(new, tuple) and old[0] == new[0] == "list":
        # Inside a list, whole and decimal elements keep their identity:
        # [1, 2.0] is array[number], not array[float] with 1 promoted.
        if {old[1], new[1]} == {INT, FLOAT}:
            return ("list", NUMBER)
        elem = merge(old[1], new[1])
        return ("list", elem)
    return old


def finalize(t: Type) -> Type:
    """Replace unknowns with defaults."""
    if t is None:
        return INT
    if isinstance(t, tuple) and t[0] == "list":
        return ("list", finalize(t[1]))
    return t


BUILTIN_FUNCS = {"MEM_NEW", "MEM_GET", "MEM_SET", "MEM_LEN", "len", "abs", "min", "max", "sum"}


class Typer:
    def __init__(self, program: Any):
        self.program = program
        self.classes: dict[str, ClassInfo] = {}
        self.funcs: dict[str, FuncInfo] = {}
        self.main = FuncInfo("main", [], VOID, True, is_main=True)
        self.changed = False
        self._collect()
        for _ in range(8):
            self.changed = False
            self._pass()
            if not self.changed:
                break
        self._finish()

    # -- collection -------------------------------------------------------
    def _collect(self) -> None:
        class_names = {s.name for s in self.program.body if type(s).__name__ == "ClassDef"}
        for stmt in self.program.body:
            kind = type(stmt).__name__
            if kind == "ClassDef":
                info = ClassInfo(stmt.name, node=stmt)
                for m in stmt.methods:
                    params = [[n, parse_type(t, class_names)] for n, t in m.params if n != "self"]
                    fi = FuncInfo(m.name, params, parse_type(m.return_type, class_names), bool(m.return_type), node=m, cls=stmt.name)
                    fi.vars["self"] = ("obj", stmt.name)
                    fi.pinned.add("self")
                    for n, t in params:
                        if t is not None:
                            fi.vars[n] = t
                            fi.pinned.add(n)
                            fi.declared_params.add(n)
                    if m.name.lower() in ("init", "constructor"):
                        info.init = fi
                        fi.ret = VOID
                        fi.ret_declared = True
                    else:
                        info.methods[m.name] = fi
                self.classes[stmt.name] = info
            elif kind == "FunctionDef":
                params = [[n, parse_type(t, class_names)] for n, t in stmt.params]
                fi = FuncInfo(stmt.name, params, parse_type(stmt.return_type, class_names), bool(stmt.return_type), node=stmt)
                for n, t in params:
                    if t is not None:
                        fi.vars[n] = t
                        fi.pinned.add(n)
                        fi.declared_params.add(n)
                self.funcs[stmt.name] = fi
        self.class_names = class_names

    def _all_funcs(self):
        for f in self.funcs.values():
            yield f
        for c in self.classes.values():
            if c.init:
                yield c.init
            yield from c.methods.values()

    def _pass(self) -> None:
        main_body = [s for s in self.program.body if type(s).__name__ not in ("FunctionDef", "ClassDef")]
        self._block(main_body, self.main)
        for f in self._all_funcs():
            self._block(f.node.body, f)

    # -- scopes -----------------------------------------------------------
    def _set_var(self, scope: FuncInfo, name: str, t: Type, loop: bool = False) -> None:
        if not loop:
            scope.plain.add(name)
        if t is None:
            return
        if name in scope.pinned:
            return
        old = scope.vars.get(name)
        new = merge(old, t)
        if new != old:
            scope.vars[name] = new
            self.changed = True
            if name in scope.params_names():
                for p in scope.params:
                    if p[0] == name:
                        p[1] = new

    def lookup(self, scope: FuncInfo, name: str) -> Type:
        if name in ("this", "self") and scope.cls:
            return ("obj", scope.cls)
        if name in scope.vars:
            return scope.vars[name]
        if name in self.main.vars and not scope.is_main:
            scope.reads.add(name)
            return self.main.vars[name]
        return None

    # -- statements -------------------------------------------------------

    def _declared_source(self, node: tuple, scope: FuncInfo) -> bool:
        """True when `node` may evaluate to a list carrying a written
        element contract (declared variable, parameter, return or field)."""
        if node[0] == "name":
            name = node[1]
            if name in scope.pinned or name in scope.declared_alias:
                return True
            # a global declared in main, read from a function
            return not scope.is_main and name in self.main.pinned
        if node[0] == "attr":
            base = self.type_of(node[1], scope)
            if isinstance(base, tuple) and base[0] == "obj":
                return node[2] in self.classes[base[1]].declared_fields
            return False
        if node[0] == "call":
            fn = node[1]
            if fn[0] == "name" and fn[1] in self.funcs:
                return self.funcs[fn[1]].ret_declared or self.funcs[fn[1]].ret_alias
            if fn[0] == "attr":
                base = self.type_of(fn[1], scope)
                if isinstance(base, tuple) and base[0] == "obj":
                    m = self.classes[base[1]].methods.get(fn[2])
                    return bool(m and (m.ret_declared or m.ret_alias))
            return False
        if node[0] == "index":
            return self._declared_source(node[1], scope)
        return False

    def _block(self, body: list[Any], scope: FuncInfo) -> None:
        for stmt in body:
            kind = type(stmt).__name__
            if kind == "AssignStmt":
                t = self.type_of(tree(stmt.expr), scope)
                if stmt.var_type:
                    declared = parse_type(stmt.var_type, self.class_names)
                    if declared is not None:
                        if stmt.name not in scope.pinned:
                            scope.pinned.add(stmt.name)
                            scope.vars[stmt.name] = declared
                            self.changed = True
                        continue
                self._set_var(scope, stmt.name, t)
                if isinstance(t, tuple) and t[0] == "list" and self._declared_source(tree(stmt.expr), scope):
                    if stmt.name not in scope.declared_alias:
                        scope.declared_alias.add(stmt.name)
                        # Undo any widening an earlier append inferred: the
                        # object carries the declared element contract.
                        if scope.vars.get(stmt.name) != t:
                            scope.vars[stmt.name] = t
                        self.changed = True
            elif kind == "SetAttrStmt":
                m = re.fullmatch(r"(?:self|this)\.([A-Za-z_]\w*)", stmt.target)
                t = self.type_of(tree(stmt.expr), scope)
                if m and scope.cls:
                    cls = self.classes[scope.cls]
                    if isinstance(t, tuple) and t[0] == "list" and self._declared_source(tree(stmt.expr), scope):
                        if m.group(1) not in cls.declared_fields:
                            cls.declared_fields.add(m.group(1))
                            cls.fields[m.group(1)] = t
                            self.changed = True
                    elif m.group(1) in cls.declared_fields:
                        pass  # contract belongs to the object; never widen
                    else:
                        new = merge(cls.fields.get(m.group(1)), t)
                        if new != cls.fields.get(m.group(1)) and new is not None:
                            cls.fields[m.group(1)] = new
                            self.changed = True
            elif kind == "SetIndexStmt":
                self.type_of(tree(stmt.name), scope)
                self.type_of(tree(stmt.index), scope)
                self.type_of(tree(stmt.expr), scope)
            elif kind == "AddStmt":
                t = self.type_of(tree(stmt.expr), scope)
                self._set_var(scope, stmt.name, t if t in (INT, FLOAT, NUMBER) else None)
            elif kind == "AppendStmt":
                t = self.type_of(tree(stmt.expr), scope)
                target = tree(stmt.name)
                if target[0] == "attr":
                    base = self.type_of(target[1], scope)
                    if isinstance(base, tuple) and base[0] == "obj":
                        cls = self.classes[base[1]]
                        if target[2] not in cls.declared_fields:
                            cur = cls.fields.get(target[2])
                            new = merge(cur, ("list", t))
                            if new != cur:
                                cls.fields[target[2]] = new
                                self.changed = True
                    continue
                if stmt.name in scope.declared_alias or stmt.name in scope.pinned:
                    continue  # element contract belongs to the object
                cur = self.lookup(scope, stmt.name)
                if cur is None or (isinstance(cur, tuple) and cur[0] == "list"):
                    self._set_var(scope, stmt.name, ("list", t))
            elif kind in ("PrintStmt",):
                self.type_of(tree(stmt.expr), scope)
            elif kind == "ReturnStmt":
                t = self.type_of(tree(stmt.expr), scope) if stmt.expr else VOID
                if stmt.expr and isinstance(t, tuple) and t[0] == "list" \
                        and self._declared_source(tree(stmt.expr), scope) and not scope.ret_alias:
                    scope.ret_alias = True
                    self.changed = True
                if not scope.ret_declared and not scope.is_main:
                    new = merge(scope.ret, t)
                    if new != scope.ret:
                        scope.ret = new
                        self.changed = True
            elif kind == "CallStmt":
                self._call_stmt(stmt, scope)
            elif kind == "IfStmt":
                for br in stmt.branches:
                    if br.condition:
                        self.type_of(tree(br.condition), scope)
                    self._block(br.body, scope)
            elif kind == "WhileStmt":
                self.type_of(tree(stmt.condition), scope)
                self._block(stmt.body, scope)
            elif kind == "ForStmt":
                it = self.type_of(tree(stmt.iterable), scope)
                if isinstance(it, tuple) and it[0] == "list":
                    elem = it[1]
                else:
                    elem = INT
                scope.loop_vars.add(stmt.var)
                if isinstance(elem, tuple) and elem[0] == "list" \
                        and self._declared_source(tree(stmt.iterable), scope):
                    # The loop variable aliases an element carrying a
                    # written contract (array[array[int]] rows): appending
                    # a wider element must error, not widen the variable
                    # into a detached copy (Round 4 finding R4-02).
                    previous = scope.declared_loop_types.get(stmt.var)
                    if previous is not None and previous != elem:
                        # One variable has one type on compiled targets:
                        # reusing a loop variable for rows of a different
                        # declared type would widen it into a detached
                        # copy and silently lose mutations. Fail loudly
                        # and let the program use a second name.
                        raise TypeProblem(
                            f"loop variable `{stmt.var}` is used for both "
                            f"{previous} and {elem} rows; use a different "
                            "loop variable name for each declared row type")
                    scope.declared_loop_types[stmt.var] = elem
                    if stmt.var not in scope.declared_alias:
                        scope.declared_alias.add(stmt.var)
                        if scope.vars.get(stmt.var) != elem:
                            scope.vars[stmt.var] = elem
                        self.changed = True
                self._set_var(scope, stmt.var, elem, loop=True)
                self._block(stmt.body, scope)
            elif kind in ("SetDerefStmt", "ImportStmt"):
                raise TypeProblem("pointers and IMPORT only work when running or compiling to Python")

    def _call_stmt(self, stmt: Any, scope: FuncInfo) -> None:
        args = [tree(a) for a in stmt.args]
        if "." in stmt.name:
            target: tuple = ("name", stmt.name.split(".")[0])
            for part in stmt.name.split(".")[1:]:
                target = ("attr", target, part)
        else:
            target = ("name", stmt.name)
        self.type_of(("call", target, args), scope)

    # -- expressions ------------------------------------------------------
    def type_of(self, node: tuple, scope: FuncInfo) -> Type:
        kind = node[0]
        if kind == "num":
            return FLOAT if isinstance(node[1], float) else INT
        if kind == "str":
            return STRING
        if kind == "bool":
            return BOOL
        if kind == "name":
            return self.lookup(scope, node[1])
        if kind == "bin":
            op = node[1]
            a, b = self.type_of(node[2], scope), self.type_of(node[3], scope)
            if op == "+" and (a == STRING or b == STRING):
                return STRING
            if op == "+" and isinstance(a, tuple) and isinstance(b, tuple) and a[0] == b[0] == "list":
                return ("list", merge(a[1], b[1]))
            if op == "/":
                return FLOAT
            if op == "**":
                # int ** int is exact whole-number arithmetic when the
                # exponent is non-negative (3 ** 34) and a decimal when it
                # turns negative (2 ** -1 is 0.5), so the result is always
                # a tagged "number": typed targets keep both cases exact
                # instead of lowering the power to a float approximation.
                if a == INT and b == INT:
                    return NUMBER
                if NUMBER in (a, b):
                    return NUMBER
                return FLOAT
            if NUMBER in (a, b) and op in ("+", "-", "*", "%"):
                return NUMBER
            if a is None or b is None:
                return a or b
            return FLOAT if FLOAT in (a, b) else INT
        if kind == "un":
            return self.type_of(node[2], scope)
        if kind in ("and", "or"):
            self.type_of(node[1], scope)
            self.type_of(node[2], scope)
            return BOOL
        if kind == "not":
            self.type_of(node[1], scope)
            return BOOL
        if kind == "cmp":
            self.type_of(node[1], scope)
            for _, e in node[2]:
                self.type_of(e, scope)
            return BOOL
        if kind == "list":
            elem = None
            for e in node[1]:
                et = self.type_of(e, scope)
                # [1, 2.0] keeps each element's identity: array[number],
                # not array[float] with the whole element promoted.
                if {elem, et} == {INT, FLOAT}:
                    elem = NUMBER
                else:
                    elem = merge(elem, et)
            return ("list", elem)
        if kind == "len":
            self.type_of(node[1], scope)
            return INT
        if kind == "range":
            for part in node[1:]:
                if part is not None:
                    self.type_of(part, scope)
            return ("list", INT)
        if kind == "index":
            base = self.type_of(node[1], scope)
            self.type_of(node[2], scope)
            if isinstance(base, tuple) and base[0] == "list":
                return base[1]
            return STRING if base == STRING else None
        if kind == "new":
            cls = self.classes.get(node[1])
            if cls is None:
                raise TypeProblem(f"unknown class `{node[1]}`")
            arg_types = [self.type_of(a, scope) for a in node[2]]
            scope.new_classes.add(node[1])
            if cls.init:
                self._bind_args(cls.init, arg_types, node[2], scope)
            return ("obj", node[1])
        if kind == "attr":
            base = self.type_of(node[1], scope)
            if isinstance(base, tuple) and base[0] == "obj":
                return self.classes[base[1]].fields.get(node[2])
            return None
        if kind == "call":
            return self._call_type(node, scope)
        raise TypeProblem(f"`{kind}` expressions are not supported on this target")

    def _bind_args(self, fi: FuncInfo, arg_types: list[Type],
                   arg_nodes: Optional[list] = None, scope: Optional[FuncInfo] = None) -> None:
        for i, t in enumerate(arg_types):
            if i < len(fi.params) and t is not None:
                name = fi.params[i][0]
                if name in fi.pinned:
                    continue
                if arg_nodes is not None and scope is not None \
                        and isinstance(t, tuple) and t[0] == "list" \
                        and self._declared_source(arg_nodes[i], scope):
                    # The argument object carries a written element
                    # contract. Binding it to a wider inferred parameter
                    # type would widening-copy and silently detach the
                    # alias; instead the parameter takes the contract
                    # type (narrowest wins) and mutation is enforced.
                    if name not in fi.declared_alias:
                        fi.declared_alias.add(name)
                        self.changed = True
                    cur = fi.params[i][1]
                    if cur != t and (cur is None or _wider_list(cur, t)
                                     or not (isinstance(cur, tuple) and cur[0] == "list")):
                        if fi.params[i][1] != t:
                            fi.params[i][1] = t
                            fi.vars[name] = t
                            self.changed = True
                    continue
                new = merge(fi.params[i][1], t)
                if new != fi.params[i][1]:
                    fi.params[i][1] = new
                    fi.vars[name] = new
                    self.changed = True

    def _call_type(self, node: tuple, scope: FuncInfo) -> Type:
        fn, args = node[1], node[2]
        arg_types = [self.type_of(a, scope) for a in args]
        if fn[0] == "name":
            name = fn[1]
            if name in self.funcs:
                fi = self.funcs[name]
                scope.calls.add(name)
                self._bind_args(fi, arg_types, args, scope)
                return fi.ret
            if name in self.classes:
                cls = self.classes[name]
                scope.new_classes.add(name)
                if cls.init:
                    self._bind_args(cls.init, arg_types, args, scope)
                return ("obj", name)
            if name in ("MEM_NEW",):
                return ("list", INT)
            if name in ("MEM_GET", "MEM_LEN", "len"):
                return INT
            if name == "MEM_SET":
                return INT
            if name in ("abs", "min", "max"):
                if name == "abs" and (len(arg_types) != 1 or arg_types[0] not in (INT, FLOAT, NUMBER, None)):
                    raise TypeProblem("abs() takes one number, e.g. abs(0 - 5)")
                if name in ("min", "max") and len(arg_types) == 1 \
                        and isinstance(arg_types[0], tuple) and arg_types[0][0] == "list":
                    elem = arg_types[0][1]
                    if elem not in (INT, FLOAT, NUMBER, None):
                        raise TypeProblem(f"{name}() takes numbers, e.g. {name}([1, 2, 3]) or {name}(1, 2)")
                    return elem or INT
                if name in ("min", "max") and any(t not in (INT, FLOAT, NUMBER, None) for t in arg_types):
                    raise TypeProblem(f"{name}() takes numbers, e.g. {name}([1, 2, 3]) or {name}(1, 2)")
                out = None
                for t in arg_types:
                    out = merge(out, t)
                return out
            if name == "sum":
                if len(arg_types) != 1 or not (isinstance(arg_types[0], tuple) and arg_types[0][0] == "list"):
                    raise TypeProblem("sum() takes one list of numbers, e.g. sum([1, 2, 3])")
                elem = arg_types[0][1]
                if elem not in (INT, FLOAT, NUMBER, None):
                    raise TypeProblem("sum() takes one list of numbers, e.g. sum([1, 2, 3])")
                return elem or INT
            if name in ("sorted", "str", "int", "float", "bool"):
                raise TypeProblem(
                    f"`{name}()` only works when running or compiling to Python; "
                    "it has no portable meaning on this target")
            raise TypeProblem(f"function `{name}` is not defined (only Python can call outside libraries)")
        if fn[0] == "attr":
            base = self.type_of(fn[1], scope)
            if isinstance(base, tuple) and base[0] == "obj":
                cls = self.classes[base[1]]
                method = cls.methods.get(fn[2])
                if method is None:
                    raise TypeProblem(f"`{base[1]}` has no method `{fn[2]}`")
                scope.method_calls.add((base[1], fn[2]))
                self._bind_args(method, arg_types, args, scope)
                return method.ret
            raise TypeProblem("only methods of your own classes can be called on this target")
        raise TypeProblem("this call cannot be compiled")

    # -- wrap up ------------------------------------------------------------
    def _validate_list_adds(self) -> None:
        """`list + list` concatenates; `list + anything else` must fail loudly
        at compile time instead of generating code that prints nonsense."""
        def check_expr(node: tuple, scope: FuncInfo) -> None:
            if node[0] == "bin" and node[1] == "+":
                a, b = self.type_of(node[2], scope), self.type_of(node[3], scope)
                a_list = isinstance(a, tuple) and a[0] == "list"
                b_list = isinstance(b, tuple) and b[0] == "list"
                if (a_list or b_list) and not (a_list and b_list) and STRING not in (a, b):
                    raise TypeProblem(
                        "a list can only be added to another list (or joined to text); "
                        "give both sides a list type so the target can tell"
                    )
            for child in node[1:]:
                if isinstance(child, tuple) and child and isinstance(child[0], str):
                    check_expr(child, scope)
                elif isinstance(child, list):
                    for item in child:
                        if isinstance(item, tuple):
                            check_expr(item, scope)

        def check_block(body: list[Any], scope: FuncInfo) -> None:
            for stmt in body:
                for attr in ("expr", "condition", "iterable", "index"):
                    text = getattr(stmt, attr, None)
                    if isinstance(text, str) and text:
                        check_expr(tree(text), scope)
                for arg in getattr(stmt, "args", None) or []:
                    check_expr(tree(arg), scope)
                for branch in getattr(stmt, "branches", None) or []:
                    if branch.condition:
                        check_expr(tree(branch.condition), scope)
                    check_block(branch.body, scope)
                if isinstance(getattr(stmt, "body", None), list):
                    check_block(stmt.body, scope)

        main_body = [s for s in self.program.body if type(s).__name__ not in ("FunctionDef", "ClassDef")]
        check_block(main_body, self.main)
        for f in self._all_funcs():
            check_block(f.node.body, f)

    def _finish(self) -> None:
        self._validate_list_adds()
        for f in list(self._all_funcs()) + [self.main]:
            for p in f.params:
                if p[1] is not None:
                    f.vars.setdefault(p[0], p[1])
            for k, v in list(f.vars.items()):
                f.vars[k] = finalize(v)
            for p in f.params:
                p[1] = finalize(p[1])
            if f.ret is None:
                f.ret = VOID
            f.ret = finalize(f.ret) if f.ret != VOID else VOID
        for c in self.classes.values():
            for k, v in list(c.fields.items()):
                c.fields[k] = finalize(v)
        # transitive global reads: through functions, methods and constructors
        def callees(f: FuncInfo):
            for name in f.calls:
                yield self.funcs[name]
            for cls, m in f.method_calls:
                yield self.classes[cls].methods[m]
            for cls in f.new_classes:
                if self.classes[cls].init:
                    yield self.classes[cls].init

        changed = True
        while changed:
            changed = False
            for f in self._all_funcs():
                for callee in callees(f):
                    extra = callee.reads - f.reads - set(f.vars) - {p[0] for p in f.params}
                    if extra:
                        f.reads |= extra
                        changed = True
        for f in self._all_funcs():
            f.reads = {r for r in f.reads if r not in f.vars}


def _params_names(self: FuncInfo) -> set[str]:
    return {p[0] for p in self.params}


FuncInfo.params_names = _params_names  # type: ignore[attr-defined]


def analyze(program: Any) -> Typer:
    return Typer(program)
