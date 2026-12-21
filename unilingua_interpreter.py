from __future__ import annotations

from unilingua_toolchain import activate as _activate_toolchain, ensure_rust
_activate_toolchain()

import ast
from dataclasses import dataclass, field
from enum import Enum
import importlib
import os
from pathlib import Path
import re
import shutil
import subprocess  # nosec B404 - required for controlled cross-language compilation/execution
import sys
import tempfile
import time
import types
from typing import Any, Optional

from unilingua_expr import (
    UnilinguaList,
    Context as ExprContext,
    ExprError,
    ExprNameError,
    check_number,
    checked_abs,
    checked_max,
    checked_min,
    checked_sum,
    evaluate as evaluate_expression,
    parse_expression,
    show as show_value,
)
from unilingua_version import __version__  # noqa: F401  (re-exported)
from lang_rules.rules_factory import RulesFactory, TargetLang


# ============================================================================
# UNILINGUA TYPE SYSTEM
# ============================================================================

class UnilinguaType:
    """Base class for Unilingua types that map to all target languages"""
    
    def __init__(self, name: str):
        self.name = name
    
    def to_python(self) -> str:
        """Convert to Python type annotation"""
        raise NotImplementedError
    
    def to_javascript(self) -> str:
        """Convert to JavaScript type (JSDoc or TypeScript)"""
        raise NotImplementedError
    
    def to_typescript(self) -> str:
        """Convert to TypeScript type"""
        raise NotImplementedError
    
    def to_java(self) -> str:
        """Convert to Java type"""
        raise NotImplementedError
    
    def to_rust(self) -> str:
        """Convert to Rust type"""
        raise NotImplementedError
    
    def to_c(self) -> str:
        """Convert to C type"""
        raise NotImplementedError
    
    def to_cpp(self) -> str:
        """Convert to C++ type"""
        raise NotImplementedError
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.name})"


class IntType(UnilinguaType):
    def __init__(self):
        super().__init__("int")
    
    def to_python(self) -> str: return "int"
    def to_javascript(self) -> str: return "number"
    def to_typescript(self) -> str: return "number"
    def to_java(self) -> str: return "int"
    def to_rust(self) -> str: return "i32"
    def to_c(self) -> str: return "int"
    def to_cpp(self) -> str: return "int"


class StringType(UnilinguaType):
    def __init__(self):
        super().__init__("string")
    
    def to_python(self) -> str: return "str"
    def to_javascript(self) -> str: return "string"
    def to_typescript(self) -> str: return "string"
    def to_java(self) -> str: return "String"
    def to_rust(self) -> str: return "String"
    def to_c(self) -> str: return "char*"
    def to_cpp(self) -> str: return "std::string"


class BoolType(UnilinguaType):
    def __init__(self):
        super().__init__("bool")
    
    def to_python(self) -> str: return "bool"
    def to_javascript(self) -> str: return "boolean"
    def to_typescript(self) -> str: return "boolean"
    def to_java(self) -> str: return "boolean"
    def to_rust(self) -> str: return "bool"
    def to_c(self) -> str: return "bool"
    def to_cpp(self) -> str: return "bool"


class FloatType(UnilinguaType):
    def __init__(self):
        super().__init__("float")
    
    def to_python(self) -> str: return "float"
    def to_javascript(self) -> str: return "number"
    def to_typescript(self) -> str: return "number"
    def to_java(self) -> str: return "double"
    def to_rust(self) -> str: return "f64"
    def to_c(self) -> str: return "double"
    def to_cpp(self) -> str: return "double"


class ArrayType(UnilinguaType):
    def __init__(self, element_type: UnilinguaType):
        self.element_type = element_type
        super().__init__(f"array[{element_type.name}]")
    
    def to_python(self) -> str: return f"list[{self.element_type.to_python()}]"
    def to_javascript(self) -> str: return f"{self.element_type.to_javascript()}[]"
    def to_typescript(self) -> str: return f"{self.element_type.to_typescript()}[]"
    def to_java(self) -> str: return f"{self.element_type.to_java()}[]"
    def to_rust(self) -> str: return f"Vec<{self.element_type.to_rust()}>"
    def to_c(self) -> str: return f"IntList"  # Use struct for arrays
    def to_cpp(self) -> str: return f"std::vector<{self.element_type.to_cpp()}>"


class VoidType(UnilinguaType):
    def __init__(self):
        super().__init__("void")
    
    def to_python(self) -> str: return "None"
    def to_javascript(self) -> str: return "void"
    def to_typescript(self) -> str: return "void"
    def to_java(self) -> str: return "void"
    def to_rust(self) -> str: return "()"
    def to_c(self) -> str: return "void"
    def to_cpp(self) -> str: return "void"


class TypeSystem:
    """Manages Unilingua types and conversions"""
    
    BASE_TYPES = {
        "int": IntType(),
        "string": StringType(),
        "bool": BoolType(),
        "float": FloatType(),
        "void": VoidType(),
    }
    
    @staticmethod
    def parse_type_string(type_str: Optional[str]) -> UnilinguaType:
        """Parse a type string into a UnilinguaType object"""
        if not type_str:
            return IntType()  # Default to int
        
        type_str = type_str.strip()
        
        if type_str in TypeSystem.BASE_TYPES:
            return TypeSystem.BASE_TYPES[type_str]
        
        # Handle array types: "array[int]" or "int[]"
        if type_str.startswith("array[") and type_str.endswith("]"):
            elem_type_str = type_str[6:-1]
            elem_type = TypeSystem.parse_type_string(elem_type_str)
            return ArrayType(elem_type)
        
        if type_str.endswith("[]"):
            elem_type_str = type_str[:-2]
            elem_type = TypeSystem.parse_type_string(elem_type_str)
            return ArrayType(elem_type)
        
        # Default to int if type not recognized
        return IntType()
    
    @staticmethod
    def infer_type(expr: str, context: Optional[TypeContext] = None) -> UnilinguaType:
        """Infer the type of an expression."""
        expr = expr.strip()
        
        # Variable reference
        if context and re.match(r'^[A-Za-z_]\w*$', expr):
            var_type = context.get_variable(expr)
            if var_type:
                return var_type

        # Function CALL type from context
        if context:
            call_match = re.match(r'CALL\s+([A-Za-z_]\w*)(?:\s+WITH\s+(.+))?$', expr, re.IGNORECASE)
            if call_match:
                fn_type = context.get_function(call_match.group(1))
                if fn_type:
                    return fn_type[1]

        # String literal
        if expr.startswith('"') and expr.endswith('"'):
            return StringType()
        if expr.startswith("'") and expr.endswith("'"):
            return StringType()

        # Boolean literal
        if expr.lower() in ("true", "false"):
            return BoolType()

        # Array literal
        list_items = parse_list_literal(expr)
        if list_items is not None:
            item_types = [TypeSystem.infer_type(item, context) for item in list_items]
            if any(isinstance(t, StringType) for t in item_types):
                return ArrayType(StringType())
            if any(isinstance(t, FloatType) for t in item_types):
                return ArrayType(FloatType())
            return ArrayType(IntType())

        # Range expressions are integer arrays
        if parse_range_expr(expr):
            return ArrayType(IntType())

        # Compound expression with + operator
        parts = split_top_level(expr, "+")
        if len(parts) > 1:
            part_types = [TypeSystem.infer_type(part, context) for part in parts]
            if any(isinstance(t, StringType) for t in part_types):
                return StringType()
            if any(isinstance(t, FloatType) for t in part_types):
                return FloatType()
            if all(isinstance(t, (IntType, FloatType)) for t in part_types):
                return FloatType() if any(isinstance(t, FloatType) for t in part_types) else IntType()

        # Division is always true (decimal) division in Unilingua
        if "/" in rewrite_outside_strings(expr, lambda chunk: chunk) and len(split_top_level(expr, "/")) > 1:
            return FloatType()

        # Numeric literal
        if re.match(r'^-?\d+(\.\d+)?$', expr):
            if "." in expr:
                return FloatType()
            return IntType()

        # Default to int for unknown identifiers
        return IntType()


class TypeContext:
    """Tracks variable and function types during compilation"""
    
    def __init__(self):
        self.variables: dict[str, UnilinguaType] = {}
        self.functions: dict[str, tuple[list[UnilinguaType], UnilinguaType]] = {}
    
    def set_variable(self, name: str, var_type: UnilinguaType) -> None:
        """Record a variable's type"""
        self.variables[name] = var_type
    
    def get_variable(self, name: str) -> Optional[UnilinguaType]:
        """Get a variable's type"""
        return self.variables.get(name)
    
    def set_function(self, name: str, param_types: list[UnilinguaType], return_type: UnilinguaType) -> None:
        """Record a function's type signature"""
        self.functions[name] = (param_types, return_type)
    
    def get_function(self, name: str) -> Optional[tuple[list[UnilinguaType], UnilinguaType]]:
        """Get a function's type signature"""
        return self.functions.get(name)


# ============================================================================


class UnilinguaError(Exception):
    """Base error for Unilingua parsing, interpretation, and compilation."""


class UnilinguaSyntaxError(UnilinguaError):
    pass


class ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


# IMPORT normally loads any Python module: a Unilingua program is then as trusted
# as a Python program. When UNILINGUA_RESTRICT_IMPORTS=1 (the browser IDE sets it
# for every program it runs), IMPORT may only load this allowlist of
# standard-library modules, and IMPORT UNILINGUA file modules are refused. That
# keeps a program pasted into the IDE from reaching os/sys/subprocess.
#
# The allowlist is NOT a sandbox. It was audited for capabilities reachable
# through Unilingua syntax: `string` was removed because string.Formatter (like
# str.format, also blocked below in restricted mode) reaches attributes
# through format specs, bypassing the dunder block. The remaining modules
# expose computation only, but several can burn CPU (re backtracking,
# itertools.count, math.factorial, time.sleep); the IDE's run timeout is
# the bound there. Do not run untrusted programs outside the IDE's
# localhost-only, exact-same-origin server.
RESTRICTED_IMPORT_ALLOWLIST = frozenset({
    "collections", "datetime", "itertools", "json", "math", "random",
    "re", "statistics", "time",
})

# Attribute names refused in restricted mode: format specs can reach
# dunder attributes ("{0.__class__}".format(x)) that Unilingua syntax blocks.
RESTRICTED_ATTRS = frozenset({"format", "format_map", "Formatter"})


def imports_restricted() -> bool:
    # UNILINGUA_* is the current name; BABEL_* (pre-rename) is still honoured.
    value = os.environ.get("UNILINGUA_RESTRICT_IMPORTS") or os.environ.get("BABEL_RESTRICT_IMPORTS", "")
    return value.strip().lower() in {"1", "true", "yes", "on"}


def restricted_import_problem(stmt: "ImportStmt") -> Optional[str]:
    """Why this IMPORT is refused in restricted mode, or None if it is fine."""
    if not imports_restricted():
        return None
    if stmt.is_unilingua_module:
        return (
            f"Line {stmt.line}: IMPORT UNILINGUA is not available in the browser IDE; "
            "keep the program in one file, or run it from the command line."
        )
    if stmt.module.split(".")[0] not in RESTRICTED_IMPORT_ALLOWLIST:
        allowed = ", ".join(sorted(RESTRICTED_IMPORT_ALLOWLIST))
        return (
            f"Line {stmt.line}: IMPORT {stmt.module} is not available in the browser IDE. "
            f"Allowed modules: {allowed}. Run from the command line for anything else."
        )
    return None


def restricted_import_diagnostics(program: "Program") -> list[str]:
    """Every restricted-mode IMPORT/attribute refusal in the program, for `check`."""
    problems: list[str] = []
    if not imports_restricted():
        return problems

    def walk(body: list) -> None:
        for stmt in body:
            if isinstance(stmt, ImportStmt):
                problem = restricted_import_problem(stmt)
                if problem:
                    problems.append(problem)
            for attr in ("expr", "condition", "iterable", "index", "target"):
                text = getattr(stmt, attr, None)
                if isinstance(text, str):
                    for name in RESTRICTED_ATTRS:
                        if re.search(rf"\.{name}\b", text):
                            problems.append(
                                f"Line {stmt.line}: `.{name}` is not available in the browser IDE "
                                "(format specs can reach private attributes)."
                            )
            for arg in getattr(stmt, "args", None) or []:
                for name in RESTRICTED_ATTRS:
                    if re.search(rf"\.{name}\b", arg):
                        problems.append(
                            f"Line {stmt.line}: `.{name}` is not available in the browser IDE "
                            "(format specs can reach private attributes)."
                        )
            for attr in ("body", "methods"):
                nested = getattr(stmt, attr, None)
                if isinstance(nested, list):
                    walk(nested)
            for branch in getattr(stmt, "branches", []) or []:
                walk(branch.body)

    walk(program.body)
    return problems


@dataclass
class Statement:
    line: int


@dataclass
class Program:
    body: list[Statement] = field(default_factory=list)


@dataclass
class FunctionDef(Statement):
    name: str
    params: list[tuple[str, Optional[str]]]
    return_type: Optional[str]
    body: list[Statement]


@dataclass
class ClassDef(Statement):
    name: str
    methods: list[FunctionDef]


@dataclass
class IfBranch:
    condition: Optional[str]
    body: list[Statement]


@dataclass
class IfStmt(Statement):
    branches: list[IfBranch]


@dataclass
class WhileStmt(Statement):
    condition: str
    body: list[Statement]


@dataclass
class ForStmt(Statement):
    var: str
    iterable: str
    body: list[Statement]


@dataclass
class AssignStmt(Statement):
    name: str
    expr: str
    var_type: Optional[str] = None  # Optional type annotation: "int", "string", "array[int]", etc.


@dataclass
class SetIndexStmt(Statement):
    name: str
    index: str
    expr: str


@dataclass
class AddStmt(Statement):
    expr: str
    name: str


@dataclass
class AppendStmt(Statement):
    expr: str
    name: str


@dataclass
class PrintStmt(Statement):
    expr: str


@dataclass
class ReturnStmt(Statement):
    expr: str


@dataclass
class BreakStmt(Statement):
    pass


@dataclass
class ContinueStmt(Statement):
    pass


@dataclass
class CallStmt(Statement):
    name: str
    args: list[str]


@dataclass
class CommentStmt(Statement):
    text: str


@dataclass
class DocStmt(Statement):
    text: str


@dataclass
class ImportStmt(Statement):
    module: str
    alias: Optional[str]
    is_unilingua_module: bool = False


@dataclass
class SetDerefStmt(Statement):
    pointer_expr: str
    expr: str


@dataclass
class SetAttrStmt(Statement):
    target: str
    expr: str


def strip_inline_comment(line: str) -> str:
    in_string: Optional[str] = None
    escaped = False
    i = 0
    while i < len(line):
        ch = line[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if ch == "\\":
            escaped = True
            i += 1
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_string = ch
            i += 1
            continue
        # Check for // comment
        if i < len(line) - 1 and ch == "/" and line[i + 1] == "/":
            return line[:i].rstrip()
        # Check for COMMENT keyword (with whitespace before it AND non-whitespace before that)
        # This ensures we only strip INLINE comments, not standalone COMMENT statements
        if i > 0 and line[i:i + 8].upper() == "COMMENT " and line[i - 1].isspace():
            # Check if there's actual code before the COMMENT keyword.
            # If the line itself begins with COMMENT, ignore later COMMENT words inside the text.
            before_space = line[:i].rstrip()
            if before_space:
                if before_space.strip().upper().startswith("COMMENT"):
                    i += 1
                    continue
                return line[:i].rstrip()
        i += 1
    return line.rstrip()


def split_top_level(text: str, delimiter: str = "+") -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_string: Optional[str] = None
    escaped = False
    for i, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            continue
        if ch in ("'", '"'):
            in_string = ch
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == delimiter and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    parts.append(text[start:].strip())
    return [part for part in parts if part]


def split_call_args(text: str) -> list[str]:
    """Split function arguments on AND keyword, respecting nested CALL expressions"""
    args: list[str] = []
    start = 0
    depth = 0
    in_string: Optional[str] = None
    escaped = False
    i = 0
    
    while i < len(text):
        ch = text[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if ch == "\\":
            escaped = True
            i += 1
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_string = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif depth == 0 and text[i:i+5].upper() == " AND ":
            # Check if the next token after AND is CALL
            remainder = text[i+5:].lstrip()
            if not remainder.upper().startswith("CALL "):
                # Normal AND separator - split here
                args.append(text[start:i].strip())
                start = i + 5
                i += 4
            # If it starts with CALL, don't split - include it in current argument
        i += 1
    
    tail = text[start:].strip()
    if tail:
        args.append(tail)
    
    return args


def _find_call_arg_end(expr: str, start: int) -> int:
    depth = 0
    in_string: Optional[str] = None
    escaped = False
    paren_balance = 0
    i = start
    while i < len(expr):
        ch = expr[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if ch == "\\":
            escaped = True
            i += 1
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_string = ch
        elif ch in "([{":
            depth += 1
            if ch == "(":
                paren_balance += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
            if ch == ")":
                paren_balance -= 1
                if paren_balance < 0:
                    break
        elif depth == 0:
            # Check for operators that would end the arguments
            if ch == "+":
                remainder = expr[i + 1 :].lstrip()
                if remainder.upper().startswith("CALL "):
                    break
            # Also check for " AND CALL" pattern for nested calls
            elif ch == "A" and expr[i:i+5].upper() == " AND " and depth == 0:
                remainder = expr[i + 5 :].lstrip()
                if remainder.upper().startswith("CALL "):
                    # Only break if this AND is at the top level (not part of a different AND)
                    # Actually, we need to include AND in the arguments since it's part of the call syntax
                    # Don't break here - continue including the AND
                    pass
        i += 1
    return i


def replace_call_syntax(expr: str, convert_arg) -> str:
    # Match both "CALL func WITH args" and "CALL func" (no arguments)
    # First try WITH pattern, then fall back to no-WITH pattern
    while True:
        # Try to match "CALL func WITH args"
        with_pattern = re.compile(r"\bCALL\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s+WITH\s*", re.IGNORECASE)
        match = with_pattern.search(expr)
        
        if match:
            # Found CALL with WITH
            func_name = match.group(1)
            start = match.end()
            end = _find_call_arg_end(expr, start)
            args_text = expr[start:end].strip()
            
            # Recursively replace any nested CALL expressions in the arguments
            args_text = replace_call_syntax(args_text, convert_arg)
            
            # Split and convert arguments
            args = ", ".join(convert_arg(arg) for arg in split_call_args(args_text) if arg.strip())
            replacement = f"{func_name}({args})"
            expr = expr[: match.start()] + replacement + expr[end:]
        else:
            # No WITH pattern found, try CALL without WITH
            no_with_pattern = re.compile(r"\bCALL\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?=\s|$|\)|AND|THEN|ELSE|END)", re.IGNORECASE)
            match = no_with_pattern.search(expr)
            
            if match:
                # Found CALL without WITH - this is a no-argument function call
                func_name = match.group(1)
                replacement = f"{func_name}()"
                expr = expr[: match.start()] + replacement + expr[match.end():]
            else:
                # No more CALL patterns found
                return expr


def replace_new_syntax(expr: str, convert_arg) -> str:
    while True:
        with_pattern = re.compile(r"\bNEW\s+([A-Za-z_]\w*)\s+WITH\s*", re.IGNORECASE)
        match = with_pattern.search(expr)
        if match:
            class_name = match.group(1)
            start = match.end()
            end = _find_call_arg_end(expr, start)
            args_text = expr[start:end].strip()
            args_text = replace_new_syntax(args_text, convert_arg)
            args_text = replace_call_syntax(args_text, convert_arg)
            args = ", ".join(convert_arg(arg) for arg in split_call_args(args_text) if arg.strip())
            replacement = f"{class_name}({args})"
            expr = expr[: match.start()] + replacement + expr[end:]
            continue

        no_with_pattern = re.compile(r"\bNEW\s+([A-Za-z_]\w*)(?=\s|$|\)|AND|THEN|ELSE|END)", re.IGNORECASE)
        match = no_with_pattern.search(expr)
        if match:
            class_name = match.group(1)
            replacement = f"{class_name}()"
            expr = expr[: match.start()] + replacement + expr[match.end():]
            continue
        return expr


def rewrite_outside_strings(expr: str, rewrite) -> str:
    result: list[str] = []
    chunk: list[str] = []
    in_string: Optional[str] = None
    escaped = False
    for ch in expr:
        if escaped:
            if in_string:
                result.append(ch)
            else:
                chunk.append(ch)
            escaped = False
            continue
        if ch == "\\":
            if in_string:
                result.append(ch)
            else:
                chunk.append(ch)
            escaped = True
            continue
        if in_string:
            result.append(ch)
            if ch == in_string:
                in_string = None
            continue
        if ch in ("'", '"'):
            if chunk:
                result.append(rewrite("".join(chunk)))
                chunk = []
            result.append(ch)
            in_string = ch
        else:
            chunk.append(ch)
    if chunk:
        result.append(rewrite("".join(chunk)))
    return "".join(result)


def normalize_condition(expr: str, target: str) -> str:
    expr = expr.strip()

    def rewrite_ops(chunk: str) -> str:
        chunk = re.sub(r"(?<![<>=!])=(?!=)", "==", chunk)
        if target == "python":
            chunk = re.sub(r"\bAND\b", "and", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bOR\b", "or", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bNOT\b", "not", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bIN\b", "in", chunk)
        else:
            chunk = re.sub(r"\bAND\b", "&&", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bOR\b", "||", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bNOT\b", "!", chunk, flags=re.IGNORECASE)
        if target == "python":
            chunk = re.sub(r"\bTRUE\b", "True", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bFALSE\b", "False", chunk, flags=re.IGNORECASE)
        else:
            chunk = re.sub(r"\bTRUE\b", "true", chunk, flags=re.IGNORECASE)
            chunk = re.sub(r"\bFALSE\b", "false", chunk, flags=re.IGNORECASE)
        return chunk

    return rewrite_outside_strings(expr, rewrite_ops)


def parse_range_expr(expr: str) -> tuple[str, str, str] | None:
    match = re.match(r"RANGE\s+(.+?)\s+TO\s+(.+?)(?:\s+STEP\s+(.+))?$", expr.strip(), re.IGNORECASE)
    if not match:
        return None
    start, end, step = match.groups()
    return start.strip(), end.strip(), (step or "1").strip()


def parse_length_expr(expr: str) -> str | None:
    parts = parse_length_expr_with_rest(expr)
    if not parts:
        return None
    operand, _ = parts
    return operand


def parse_length_expr_with_rest(expr: str) -> tuple[str, str] | None:
    match = re.match(r"LENGTH\s+OF\s+(.+)$", expr.strip(), re.IGNORECASE)
    if not match:
        return None
    tail = match.group(1).strip()
    if not tail:
        return None

    depth = 0
    in_string: Optional[str] = None
    escaped = False
    for idx, ch in enumerate(tail):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            continue
        if ch in ("'", '"'):
            in_string = ch
            continue
        if ch in "([{" :
            depth += 1
            continue
        if ch in ")]}":
            depth = max(0, depth - 1)
            continue
        if depth == 0 and ch in "+-*/%<>=!":
            candidate = tail[:idx].strip()
            rest = tail[idx:].strip()
            return (candidate, rest) if candidate else None

    return tail, ""


def parse_address_of_expr(expr: str) -> str | None:
    match = re.match(r"ADDRESS\s+OF\s+([A-Za-z_]\w*)$", expr.strip(), re.IGNORECASE)
    if not match:
        return None
    return match.group(1)


def parse_deref_expr(expr: str) -> str | None:
    match = re.match(r"DEREF\s+(.+)$", expr.strip(), re.IGNORECASE)
    if not match:
        return None
    return match.group(1).strip()


def parse_new_expr(expr: str) -> tuple[str, list[str]] | None:
    match = re.match(r"NEW\s+([A-Za-z_]\w*)(?:\s+WITH\s+(.+))?$", expr.strip(), re.IGNORECASE)
    if not match:
        return None
    class_name = match.group(1)
    args = split_call_args(match.group(2) or "")
    return class_name, args


def split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_string: Optional[str] = None
    escaped = False
    for i, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            continue
        if ch in ("'", '"'):
            in_string = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def parse_list_literal(expr: str) -> list[str] | None:
    stripped = expr.strip()
    if not (stripped.startswith("[") and stripped.endswith("]")):
        return None
    return split_top_level_commas(stripped[1:-1])


def extension_for(target_lang: TargetLang) -> str:
    return {
        TargetLang.PYTHON: "py",
        TargetLang.JAVASCRIPT: "js",
        TargetLang.TYPESCRIPT: "ts",
        TargetLang.JAVA: "java",
        TargetLang.RUST: "rs",
        TargetLang.C: "c",
        TargetLang.CPP: "cpp",
    }[target_lang]



# ============================================================================
# FRIENDLY SYNTAX LAYER
# ----------------------------------------------------------------------------
# Rewrites the easy, English-like forms into Unilingua's core statements, so the
# interpreter and every compile target only ever see one canonical syntax.
#
#   - Indentation closes blocks:  END IF / END FOR / END FUNCTION are optional
#     (a bare END also works). Old code with explicit END lines is unchanged.
#   - x = 5, x += 1, x: int = 5          ->  SET / ADD
#   - greet("Ada")                         ->  CALL greet WITH "Ada"
#   - FOR EACH item IN list                ->  FOR item IN list
#   - FOR i IN 1 TO 5                      ->  FOR i IN RANGE 1 TO 5
#   - REPEAT 3 TIMES                       ->  FOR _repeatN IN RANGE 1 TO 3
#   - FUNCTION name(...)                   ->  DEFINE name(...)
# ============================================================================

_STATEMENT_KEYWORDS = {
    "SET", "IF", "ELSE", "ELIF", "END", "WHILE", "FOR", "BREAK", "CONTINUE",
    "APPEND", "ADD", "PRINT", "RETURN", "CALL", "IMPORT", "COMMENT", "DOC",
    "DEFINE", "FUNCTION", "CLASS", "REPEAT",
}
_BLOCK_END_TOKEN = {
    "DEFINE": "END FUNCTION", "IF": "END IF", "WHILE": "END WHILE",
    "FOR": "END FOR", "CLASS": "END CLASS",
}
_ASSIGN_RE = re.compile(
    r"^([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*(?:\[[^\]]*\])?)\s*(?::\s*([A-Za-z_][\w\[\]]*))?\s*(\+=|-=|\*=|/=|=)(?!=)\s*(.+)$"
)

def _split_index_target(text: str):
    """`grid[1][0] TO 9` -> ("grid[1]", "0", "9"); None if the target is not an indexed place."""
    m = re.match(r"\s*([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)", text)
    if not m:
        return None
    i = m.end()
    last = None
    while True:
        j = i
        while j < len(text) and text[j] == " ":
            j += 1
        if j >= len(text) or text[j] != "[":
            break
        depth, k = 0, j
        while k < len(text):
            depth += (text[k] == "[") - (text[k] == "]")
            if depth == 0:
                break
            k += 1
        if depth != 0:
            return None
        last = (j, k)
        i = k + 1
    if last is None:
        return None
    rest = re.match(r"\s+TO\s+(.+)$", text[i:], re.IGNORECASE)
    if not rest:
        return None
    return text[:last[0]].strip(), text[last[0] + 1:last[1]].strip(), rest.group(1).strip()


def _split_assignment(text: str):
    """`a[i[j]] += 2` -> ("a[i[j]]", None, "+=", "2"); None if it is not an assignment."""
    m = re.match(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)", text)
    if not m:
        return None
    i = m.end()
    while i < len(text) and text[i] == "[":
        depth, k = 0, i
        while k < len(text):
            depth += (text[k] == "[") - (text[k] == "]")
            if depth == 0:
                break
            k += 1
        if depth != 0:
            return None
        i = k + 1
    target = text[:i]
    rest = text[i:]
    typ = None
    tm = re.match(r"\s*:\s*([A-Za-z_][\w\[\]]*)", rest)
    if tm:
        typ, rest = tm.group(1), rest[tm.end():]
    om = re.match(r"\s*(\+=|-=|\*=|/=|=)(?!=)\s*(.+)$", rest)
    if not om:
        return None
    return target, typ, om.group(1), om.group(2)

_BARE_CALL_RE = re.compile(r"^([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*\((.*)\)$")


def _desugar_line(text: str, counter: list[int]) -> str:
    """Rewrite one friendly-syntax statement into core syntax."""
    first = text.split(None, 1)[0].upper() if text.split() else ""
    first = re.split(r"[\s(]", first, maxsplit=1)[0]
    if first == "FUNCTION":
        return "DEFINE " + text.split(None, 1)[1] if len(text.split(None, 1)) > 1 else text
    if first == "FOR":
        m = re.match(r"FOR\s+EACH\s+(.+)$", text, re.IGNORECASE)
        if m:
            text = "FOR " + m.group(1)
        m = re.match(r"FOR\s+([A-Za-z_]\w*)\s+IN\s+(?!RANGE\b)(.+?)\s+TO\s+(.+)$", text, re.IGNORECASE)
        if m:
            return f"FOR {m.group(1)} IN RANGE {m.group(2)} TO {m.group(3)}"
        return text
    if first == "REPEAT":
        m = re.match(r"REPEAT\s+(.+?)(?:\s+TIMES)?$", text, re.IGNORECASE)
        if m:
            counter[0] += 1
            return f"FOR _repeat{counter[0]} IN RANGE 1 TO {m.group(1)}"
        return text
    if first in ("PRINT", "RETURN") and text[len(first):len(first) + 1] == "(":
        return text[:len(first)] + " " + text[len(first):]
    if first in ("ADD", "APPEND") and _BARE_CALL_RE.match(text):
        first = ""  # `add(4)` is a call to your own function named add
    parts = _split_assignment(text)
    if first in _STATEMENT_KEYWORDS and not (parts and parts[0].upper() == first and first in ("END", "DOC", "REPEAT", "ADD", "APPEND", "CLASS")):
        return text
    if parts:
        target, typ, op, expr = parts
        if op == "=":
            return f"SET {target}{': ' + typ if typ else ''} TO {expr}"
        if op == "+=" and re.fullmatch(r"[A-Za-z_]\w*", target):
            return f"ADD {expr} TO {target}"
        return f"SET {target} TO {target} {op[0]} ({expr})"
    m = _BARE_CALL_RE.match(text)
    if m:
        name, raw_args = m.groups()
        args = split_top_level_commas(raw_args)
        args = [f"({a})" if re.search(r"\bAND\b", a, re.IGNORECASE) else a for a in args]
        return f"CALL {name}" + (" WITH " + " AND ".join(args) if args else "")
    return text


def desugar_source(code: str) -> list[tuple[int, str]]:
    """Turn source text into (line_number, core_statement) pairs."""
    out: list[tuple[int, str]] = []
    # stack entries: [indent, opener_keyword, style]  style: None | "indent" | "explicit"
    stack: list[list[Any]] = []
    counter = [0]

    def close_top(line_no: int) -> None:
        entry = stack.pop()
        out.append((line_no, _BLOCK_END_TOKEN[entry[1]]))

    for number, raw in enumerate(code.splitlines(), start=1):
        stripped = strip_inline_comment(raw).strip()
        if not stripped:
            continue
        indent = len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip())
        upper = stripped.upper()
        word = re.split(r"[\s(]", upper, maxsplit=1)[0]
        is_else = upper == "ELSE" or upper.startswith(("ELSE IF ", "ELIF "))
        is_end = word == "END" and not _split_assignment(stripped)

        if is_end:
            while stack and stack[-1][2] == "indent" and stack[-1][0] > indent:
                close_top(number)
            if stack:
                entry = stack.pop()
                out.append((number, _BLOCK_END_TOKEN[entry[1]]))
            else:
                out.append((number, stripped))
            continue

        if stack and stack[-1][2] is None and not is_else:
            stack[-1][2] = "indent" if indent > stack[-1][0] else "explicit"

        if is_else:
            while stack and stack[-1][2] == "indent" and stack[-1][0] > indent:
                close_top(number)
            out.append((number, stripped))
            continue

        while stack and stack[-1][2] == "indent" and indent <= stack[-1][0]:
            close_top(number)

        line = _desugar_line(stripped, counter)
        out.append((number, line))
        opener = re.split(r"[\s(]", line.upper(), maxsplit=1)[0]
        if opener in _BLOCK_END_TOKEN:
            stack.append([indent, opener, None])

    last = out[-1][0] if out else 0
    while stack and stack[-1][2] != "explicit":
        close_top(last)
    return out


def _returns_a_value(body: list[Statement]) -> bool:
    for stmt in body:
        if isinstance(stmt, ReturnStmt) and stmt.expr:
            return True
        if isinstance(stmt, IfStmt):
            if any(_returns_a_value(branch.body) for branch in stmt.branches):
                return True
        elif isinstance(stmt, (WhileStmt, ForStmt)):
            if _returns_a_value(stmt.body):
                return True
    return False


class UnilinguaParser:
    def __init__(self, code: str):
        self.lines = desugar_source(code)
        self.index = 0

    def parse(self) -> Program:
        body = self._parse_statements(stop_tokens=set())
        return Program(body)

    def _peek(self) -> tuple[int, str] | None:
        while self.index < len(self.lines) and not self.lines[self.index][1]:
            self.index += 1
        if self.index >= len(self.lines):
            return None
        return self.lines[self.index]

    def _take(self) -> tuple[int, str]:
        current = self._peek()
        if current is None:
            raise UnilinguaSyntaxError("Unexpected end of file")
        self.index += 1
        return current

    def _parse_statements(self, stop_tokens: set[str]) -> list[Statement]:
        body: list[Statement] = []
        while True:
            current = self._peek()
            if current is None:
                return body
            _, line = current
            upper = line.upper()
            if any(upper.startswith(token) for token in stop_tokens):
                return body
            body.append(self._parse_statement())

    def _parse_statement(self) -> Statement:
        line_no, line = self._take()
        upper = line.upper()

        if upper.startswith("CLASS "):
            match = re.match(r"CLASS\s+([A-Za-z_]\w*)$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid class definition")
            class_name = match.group(1)
            methods: list[FunctionDef] = []
            while True:
                current = self._peek()
                if current is None:
                    raise UnilinguaSyntaxError(f"Line {line_no}: CLASS missing END CLASS")
                _, class_line = current
                class_upper = class_line.upper()
                if class_upper.startswith("END CLASS"):
                    self._take()
                    return ClassDef(line_no, class_name, methods)
                if not class_upper.startswith("DEFINE "):
                    raise UnilinguaSyntaxError(f"Line {line_no}: CLASS body only supports DEFINE methods")
                method_stmt = self._parse_statement()
                if not isinstance(method_stmt, FunctionDef):
                    raise UnilinguaSyntaxError(f"Line {line_no}: invalid CLASS method")
                methods.append(method_stmt)

        if upper.startswith("DEFINE "):
            match = re.match(
                r"DEFINE\s+([A-Za-z_]\w*)\s*\((.*?)\)\s*(?:->\s*([A-Za-z_][\w\[\]]*))?$",
                line,
                re.IGNORECASE,
            )
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid function definition")
            name, params_text, return_type = match.groups()
            params: list[tuple[str, Optional[str]]] = []
            if params_text.strip():
                for raw_param in params_text.split(","):
                    param = raw_param.strip()
                    if ":" in param:
                        param_name, param_type = [part.strip() for part in param.split(":", 1)]
                    else:
                        param_name, param_type = param, None
                    params.append((param_name, param_type))
            body = self._parse_statements({"END FUNCTION"})
            self._expect("END FUNCTION")
            if return_type is None and not _returns_a_value(body):
                return_type = "void"
            return FunctionDef(line_no, name, params, return_type, body)

        if upper.startswith("IF "):
            condition = line[3:].strip()
            branches = [IfBranch(condition, self._parse_statements({"ELSE IF", "ELIF", "ELSE", "END IF"}))]
            while True:
                current = self._peek()
                if current is None:
                    raise UnilinguaSyntaxError(f"Line {line_no}: IF missing END IF")
                branch_line_no, branch_line = current
                branch_upper = branch_line.upper()
                if branch_upper.startswith("ELSE IF "):
                    self._take()
                    condition = branch_line[8:].strip()
                    branches.append(IfBranch(condition, self._parse_statements({"ELSE IF", "ELIF", "ELSE", "END IF"})))
                elif branch_upper.startswith("ELIF "):
                    self._take()
                    condition = branch_line[5:].strip()
                    branches.append(IfBranch(condition, self._parse_statements({"ELSE IF", "ELIF", "ELSE", "END IF"})))
                elif branch_upper == "ELSE":
                    self._take()
                    branches.append(IfBranch(None, self._parse_statements({"END IF"})))
                elif branch_upper.startswith("END IF"):
                    self._take()
                    return IfStmt(line_no, branches)
                else:
                    raise UnilinguaSyntaxError(f"Line {branch_line_no}: invalid IF branch")

        if upper.startswith("WHILE "):
            body = self._parse_statements({"END WHILE"})
            self._expect("END WHILE")
            return WhileStmt(line_no, line[6:].strip(), body)

        if upper.startswith("FOR "):
            match = re.match(r"FOR\s+([A-Za-z_]\w*)\s+IN\s+(.+)$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid FOR statement")
            body = self._parse_statements({"END FOR"})
            self._expect("END FOR")
            return ForStmt(line_no, match.group(1), match.group(2).strip(), body)

        if upper == "BREAK":
            return BreakStmt(line_no)

        if upper == "CONTINUE":
            return ContinueStmt(line_no)

        if upper.startswith("SET "):
            deref_match = re.match(r"SET\s+DEREF\s+(.+)\s+TO\s+(.+)$", line, re.IGNORECASE)
            if deref_match:
                return SetDerefStmt(
                    line_no,
                    deref_match.group(1).strip(),
                    deref_match.group(2).strip(),
                )
            split = _split_index_target(line[4:])
            if split:
                base, index, rest = split
                return SetIndexStmt(line_no, base, index, rest)
            # Match: SET x TO expr or SET x: type TO expr or SET obj.field TO expr
            match = re.match(r"SET\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:\s*:\s*([A-Za-z_\[\]]+))?\s+TO\s+(.+)$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid SET statement")
            var_name = match.group(1)
            var_type = match.group(2).strip() if match.group(2) else None
            var_expr = match.group(3).strip()
            if "." in var_name:
                if var_type:
                    raise UnilinguaSyntaxError(f"Line {line_no}: typed SET is not supported for attribute targets")
                return SetAttrStmt(line_no, var_name, var_expr)
            return AssignStmt(line_no, var_name, var_expr, var_type)

        if upper.startswith("APPEND "):
            match = re.match(r"APPEND\s+(.+)\s+TO\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid APPEND statement")
            return AppendStmt(line_no, match.group(1).strip(), match.group(2))

        if upper.startswith("ADD "):
            match = re.match(r"ADD\s+(.+)\s+TO\s+([A-Za-z_]\w*)$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid ADD statement")
            return AddStmt(line_no, match.group(1).strip(), match.group(2))

        if upper.startswith("PRINT "):
            return PrintStmt(line_no, line[6:].strip())

        if upper == "RETURN":
            return ReturnStmt(line_no, "")

        if upper.startswith("RETURN "):
            return ReturnStmt(line_no, line[7:].strip())

        if upper.startswith("CALL "):
            match = re.match(r"CALL\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:\s+WITH\s+(.+))?$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid CALL statement")
            args = split_call_args(match.group(2) or "")
            return CallStmt(line_no, match.group(1), args)

        if upper.startswith("IMPORT "):
            unilingua_match = re.match(
                # BABEL is the pre-rename spelling, still accepted.
                r"IMPORT\s+(?:UNILINGUA|BABEL)\s+(.+?)(?:\s+AS\s+([A-Za-z_]\w*))?$",
                line,
                re.IGNORECASE,
            )
            if unilingua_match:
                raw_spec = unilingua_match.group(1).strip()
                return ImportStmt(line_no, raw_spec, unilingua_match.group(2), True)
            match = re.match(r"IMPORT\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:\s+AS\s+([A-Za-z_]\w*))?$", line, re.IGNORECASE)
            if not match:
                raise UnilinguaSyntaxError(f"Line {line_no}: invalid IMPORT statement")
            return ImportStmt(line_no, match.group(1), match.group(2), False)

        if upper.startswith("COMMENT "):
            return CommentStmt(line_no, line[8:].strip())

        if upper.startswith("DOC "):
            return DocStmt(line_no, line[4:].strip())

        raise UnilinguaSyntaxError(f"Line {line_no}: unknown statement: {line}")

    def _expect(self, token: str) -> None:
        line_no, line = self._take()
        if not line.upper().startswith(token):
            raise UnilinguaSyntaxError(f"Line {line_no}: expected {token}, got {line}")


class UnilinguaRuntimeInterpreter:
    def __init__(self, program: Program, module_cache: Optional[dict[str, Any]] = None, import_stack: Optional[list[str]] = None):
        self.program = program
        self.functions = {
            stmt.name: stmt for stmt in program.body if isinstance(stmt, FunctionDef)
        }
        self.classes = {
            stmt.name: stmt for stmt in program.body if isinstance(stmt, ClassDef)
        }
        self.output: list[str] = []
        self.module_cache = module_cache if module_cache is not None else {}
        self.import_stack = import_stack if import_stack is not None else []
        self._ast_cache: dict[str, Any] = {}
        self._globals: dict[str, Any] = {}
        self._current_line = 0
        self._instance_classes: dict[int, tuple[Any, str]] = {}

    def run(self) -> list[str]:
        env: dict[str, Any] = {}
        self._globals = env
        self._run_block(
            [stmt for stmt in self.program.body if not isinstance(stmt, (FunctionDef, ClassDef))],
            env,
        )
        return self.output

    @staticmethod
    def _mem_int(value: Any, what: str) -> int:
        # MEM positions, sizes and values are whole numbers. A decimal is
        # an error everywhere, never a truncation (see docs/BLUE_PAPER.md).
        if type(value) is not int:
            raise UnilinguaError(f"{what} must be a whole number")
        return value

    def _mem_new(self, size: Any) -> list[int]:
        count = self._mem_int(size, "MEM_NEW size")
        if count < 0:
            raise UnilinguaError("MEM_NEW size cannot be negative")
        return UnilinguaList([0] * count, elem="int")

    def _mem_get(self, buf: Any, idx: Any) -> Any:
        pos = self._mem_int(idx, "MEM_GET position")
        if not 0 <= pos < len(buf):
            raise UnilinguaError(f"MEM_GET position {idx} is out of range")
        return buf[pos]

    def _mem_set(self, buf: Any, idx: Any, value: Any) -> Any:
        pos = self._mem_int(idx, "MEM_SET position")
        stored = self._mem_int(value, "MEM_SET value")
        check_number(stored)
        if not 0 <= pos < len(buf):
            raise UnilinguaError(f"MEM_SET position {idx} is out of range")
        buf[pos] = stored
        return stored

    def _mem_len(self, buf: Any) -> int:
        return len(buf)

    def _runtime_builtins(self) -> dict[str, Any]:
        return {
            "MEM_NEW": self._mem_new,
            "MEM_GET": self._mem_get,
            "MEM_SET": self._mem_set,
            "MEM_LEN": self._mem_len,
        }

    def _set_attr_target(self, target: str, value: Any, env: dict[str, Any]) -> None:
        parts = target.split(".")
        if len(parts) < 2:
            env[target] = value
            return
        base = self._eval(parts[0], env)
        for part in parts[1:-1]:
            base = getattr(base, part)
        setattr(base, parts[-1], value)

    # -- annotation contract -------------------------------------------------
    # A written annotation is enforced, not advisory and not coercive:
    # `x: int` rejects 1.5 and 1.0 alike, on the interpreter and every
    # target. The one widening is int where float is declared.
    def _declared_type(self, text: Optional[str]) -> Any:
        if not text:
            return None
        from unilingua_typer import parse_type
        return parse_type(text, set(self.classes))

    @staticmethod
    def _type_name(t: Any) -> str:
        if isinstance(t, tuple):
            if t[0] == "list":
                return f"array[{UnilinguaRuntimeInterpreter._type_name(t[1])}]"
            return t[1]
        return str(t)

    @staticmethod
    def _kind_name(value: Any) -> str:
        if isinstance(value, bool):
            return "a true/false"
        if type(value) is int:
            return "a whole number"
        if type(value) is float:
            return "a decimal"
        if isinstance(value, str):
            return "text"
        if isinstance(value, list):
            return "a list"
        if value is None:
            return "nothing"
        return "an object"

    def _check_typed(self, value: Any, t: Any, what: str, line: int) -> Any:
        """Return value (widened int->float where declared) or raise."""
        if t is None:
            return value
        def bad() -> UnilinguaError:
            return UnilinguaError(
                f"Line {line}: {what} is declared {self._type_name(t)} "
                f"but got {self._kind_name(value)} ({show_value(value)})"
            )
        if t == "int":
            if type(value) is not int:
                raise bad()
            return check_number(value)
        if t == "float":
            if type(value) is int:
                return float(value)
            if type(value) is float:
                return check_number(value)
            raise bad()
        if t == "number":
            if type(value) in (int, float):
                return check_number(value)
            raise bad()
        if t == "string":
            if not isinstance(value, str):
                raise bad()
            return value
        if t == "bool":
            if not isinstance(value, bool):
                raise bad()
            return value
        if t == "void":
            if value is not None:
                raise bad()
            return value
        if isinstance(t, tuple) and t[0] == "list":
            if isinstance(value, range):
                value = UnilinguaList(value)
            if not isinstance(value, list):
                raise bad()
            existing = getattr(value, "_unilingua_elem", None)
            if existing is not None and ("list", existing) == t:
                return value  # already validated under this contract: O(1)
            checked = [self._check_typed(v, t[1], what + " element", line) for v in value]
            if existing is not None or any(c is not v for c, v in zip(checked, value)) \
                    or not isinstance(value, UnilinguaList):
                # Widening (or any element-type change) converts: the
                # converted list is a new object carrying the new contract,
                # as on the typed targets; the original is untouched.
                return UnilinguaList(checked, elem=t[1])
            value._unilingua_elem = t[1]
            return value
        if isinstance(t, tuple) and t[0] == "obj":
            entry = self._instance_classes.get(id(value))
            if entry is None or entry[1] != t[1]:
                raise bad()
            return value
        return value

    def _check_mutation(self, container: Any, value: Any, line: int) -> Any:
        """Enforce the element contract a list object carries, through any alias."""
        elem = getattr(container, "_unilingua_elem", None)
        if elem is not None:
            return self._check_typed(value, elem, "list element", line)
        return value

    def _annotation_of(self, env: dict[str, Any], name: str) -> Any:
        key = "\0unilingua-type:" + name
        if key in env:
            return env[key]
        return self._globals.get(key)

    def _invoke_function(self, fn: FunctionDef, args: tuple[Any, ...], bound_self: Optional[Any] = None) -> Any:
        local_env: dict[str, Any] = {}
        params = list(fn.params)
        arg_values = list(args)
        if bound_self is not None:
            local_env["this"] = bound_self
        if params and params[0][0] == "self":
            if bound_self is None:
                raise UnilinguaError(f"Method `{fn.name}` requires bound self")
            local_env["self"] = bound_self
            params = params[1:]
        if len(arg_values) != len(params):
            raise UnilinguaError(
                f"Function `{fn.name}` expects {len(params)} argument(s), got {len(arg_values)}"
            )
        for (param_name, param_type), value in zip(params, arg_values):
            declared = self._declared_type(param_type)
            if declared is not None:
                value = self._check_typed(
                    value, declared, f"parameter `{param_name}` of `{fn.name}`", fn.line)
                local_env["\0unilingua-type:" + param_name] = declared
            local_env[param_name] = value
        is_ctor = fn.name.lower() in ("init", "constructor")
        ret_declared = None if is_ctor else self._declared_type(fn.return_type)
        try:
            self._run_block(fn.body, local_env)
        except ReturnSignal as signal:
            if ret_declared is not None:
                return self._check_typed(
                    signal.value, ret_declared, f"return value of `{fn.name}`", fn.line)
            return signal.value
        if ret_declared is not None and ret_declared != "void":
            raise UnilinguaError(
                f"Line {fn.line}: `{fn.name}` is declared to return "
                f"{self._type_name(ret_declared)} but ended without RETURN"
            )
        return None

    def _instantiate_class(self, class_name: str, *args: Any) -> Any:
        cls = self.classes.get(class_name)
        if cls is None:
            raise UnilinguaError(f"Unknown class: {class_name}")
        instance = types.SimpleNamespace()
        self._instance_classes[id(instance)] = (instance, class_name)

        def make_method(method_def: FunctionDef):
            return lambda *margs, _method=method_def, _instance=instance: self._invoke_function(_method, margs, _instance)

        for method in cls.methods:
            setattr(instance, method.name, make_method(method))

        init_method = next((m for m in cls.methods if m.name.lower() in {"init", "constructor"}), None)
        if init_method is not None:
            self._invoke_function(init_method, args, instance)
        elif args:
            raise UnilinguaError(f"Class `{class_name}` constructor does not accept arguments")
        return instance

    def _run_block(self, body: list[Statement], env: dict[str, Any]) -> None:
        for stmt in body:
            self._current_line = stmt.line
            try:
                self._run_stmt(stmt, env)
            except (ReturnSignal, BreakSignal, ContinueSignal, UnilinguaError):
                raise
            except Exception as exc:
                raise UnilinguaError(f"Line {stmt.line}: {exc}") from exc

    def _run_stmt(self, stmt: Statement, env: dict[str, Any]) -> None:
        if True:
            if isinstance(stmt, AssignStmt):
                value = self._eval(stmt.expr, env)
                declared = self._declared_type(stmt.var_type) if stmt.var_type else self._annotation_of(env, stmt.name)
                if declared is not None:
                    value = self._check_typed(value, declared, f"`{stmt.name}`", stmt.line)
                    env["\0unilingua-type:" + stmt.name] = declared
                env[stmt.name] = value
            elif isinstance(stmt, SetAttrStmt):
                self._set_attr_target(stmt.target, self._eval(stmt.expr, env), env)
            elif isinstance(stmt, SetDerefStmt):
                pointer = self._eval(stmt.pointer_expr, env)
                if not isinstance(pointer, UnilinguaPointer):
                    raise UnilinguaError(f"Line {stmt.line}: DEREF target is not a pointer")
                pointer.set(self._eval(stmt.expr, env))
            elif isinstance(stmt, SetIndexStmt):
                container = self._lookup(stmt.name, env) if re.fullmatch(r"[A-Za-z_]\w*", stmt.name) else self._eval(stmt.name, env)
                index = self._eval(stmt.index, env)
                value = self._eval(stmt.expr, env)
                if isinstance(container, list) and type(index) is not int:
                    raise UnilinguaError(f"Line {stmt.line}: a list position must be a whole number")
                if re.fullmatch(r"[A-Za-z_]\w*", stmt.name):
                    declared = self._annotation_of(env, stmt.name)
                    if isinstance(declared, tuple) and declared[0] == "list":
                        value = self._check_typed(value, declared[1], f"`{stmt.name}` element", stmt.line)
                if isinstance(container, list):
                    value = self._check_mutation(container, value, stmt.line)
                try:
                    container[index] = value
                except IndexError:
                    raise UnilinguaError(f"Line {stmt.line}: position {index} is out of range") from None
            elif isinstance(stmt, AddStmt):
                from unilingua_expr import _add as _unilingua_add_values
                try:
                    value = _unilingua_add_values(env.get(stmt.name, 0), self._eval(stmt.expr, env))
                except ExprError as exc:
                    raise UnilinguaError(f"Line {stmt.line}: {exc}") from exc
                declared = self._annotation_of(env, stmt.name)
                if declared is not None:
                    value = self._check_typed(value, declared, f"`{stmt.name}`", stmt.line)
                env[stmt.name] = value
            elif isinstance(stmt, AppendStmt):
                value = self._eval(stmt.expr, env)
                if "." in stmt.name:
                    container = self._eval(stmt.name, env)
                else:
                    declared = self._annotation_of(env, stmt.name)
                    if isinstance(declared, tuple) and declared[0] == "list":
                        value = self._check_typed(value, declared[1], f"`{stmt.name}` element", stmt.line)
                    if stmt.name not in env and stmt.name not in self._globals:
                        env[stmt.name] = UnilinguaList()
                    container = self._lookup(stmt.name, env)
                value = self._check_mutation(container, value, stmt.line)
                container.append(value)
            elif isinstance(stmt, PrintStmt):
                self.output.append(self._eval_print(stmt.expr, env))
            elif isinstance(stmt, ReturnStmt):
                raise ReturnSignal(self._eval(stmt.expr, env) if stmt.expr else None)
            elif isinstance(stmt, BreakStmt):
                raise BreakSignal()
            elif isinstance(stmt, ContinueStmt):
                raise ContinueSignal()
            elif isinstance(stmt, CallStmt):
                if stmt.name in self._runtime_builtins():
                    self._runtime_builtins()[stmt.name](*(self._eval(arg, env) for arg in stmt.args))
                else:
                    self._call(stmt.name, *(self._eval(arg, env) for arg in stmt.args), env=env)
            elif isinstance(stmt, ImportStmt):
                problem = restricted_import_problem(stmt)
                if problem:
                    raise UnilinguaError(problem)
                if stmt.is_unilingua_module:
                    module_obj = self._import_unilingua_module(stmt)
                else:
                    try:
                        module_obj = importlib.import_module(stmt.module)
                    except Exception as exc:
                        raise UnilinguaError(f"Line {stmt.line}: import failed for `{stmt.module}`: {exc}") from exc
                binding = stmt.alias or stmt.module.split(".")[-1]
                env[binding] = module_obj
            elif isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    if branch.condition is None or self._eval_condition(branch.condition, env):
                        self._run_block(branch.body, env)
                        break
            elif isinstance(stmt, WhileStmt):
                guard = 0
                while (self._eval_condition(stmt.condition, env) if self._set_line(stmt.line) else False):
                    try:
                        self._run_block(stmt.body, env)
                    except ContinueSignal:
                        pass
                    except BreakSignal:
                        break
                    guard += 1
                    if guard > 1_000_000:
                        raise UnilinguaError(f"Line {stmt.line}: loop exceeded safety limit")
            elif isinstance(stmt, ForStmt):
                # A counted loop over RANGE stays lazy: RANGE as a value
                # materializes a list, but `for i in RANGE 1 TO 3000000`
                # must not build one (conformance case 57).
                try:
                    iterable_node = parse_expression(stmt.iterable)
                except ExprError:
                    iterable_node = None
                if iterable_node is not None and iterable_node[0] == "range":
                    from unilingua_expr import range_values
                    try:
                        iterable = range_values(iterable_node, _RuntimeContext(self, env))
                    except ExprError as exc:
                        raise UnilinguaError(f"Line {stmt.line}: {exc}") from exc
                else:
                    iterable = self._eval(stmt.iterable, env)
                    if isinstance(iterable, list):
                        iterable = list(iterable)  # a snapshot: appending in the body does not extend the loop
                for value in iterable:
                    declared = self._annotation_of(env, stmt.var)
                    if declared is not None:
                        value = self._check_typed(value, declared, f"`{stmt.var}`", stmt.line)
                    env[stmt.var] = value
                    try:
                        self._run_block(stmt.body, env)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break

    def _import_unilingua_module(self, stmt: ImportStmt) -> Any:
        module_path = _resolve_unilingua_module_path(stmt.module)
        cache_key = str(module_path)
        if cache_key in self.module_cache:
            return self.module_cache[cache_key]
        if cache_key in self.import_stack:
            cycle = " -> ".join(self.import_stack + [cache_key])
            raise UnilinguaError(f"Line {stmt.line}: cyclic Unilingua import detected: {cycle}")
        if not module_path.exists():
            raise UnilinguaError(f"Line {stmt.line}: Unilingua module not found: {module_path}")

        module_code = module_path.read_text(encoding="utf-8")
        module_program = UnilinguaParser(module_code).parse()
        _raise_if_semantic_errors(module_program)

        module_runtime = UnilinguaRuntimeInterpreter(
            module_program,
            module_cache=self.module_cache,
            import_stack=self.import_stack + [cache_key],
        )
        module_env: dict[str, Any] = {}
        module_runtime._globals = module_env
        module_runtime._run_block(
            [s for s in module_program.body if not isinstance(s, FunctionDef)],
            module_env,
        )

        module_obj = types.SimpleNamespace()
        for name, value in module_env.items():
            if not name.startswith("_"):
                setattr(module_obj, name, value)
        for name in module_runtime.functions:
            setattr(
                module_obj,
                name,
                (lambda *args, _name=name, _runtime=module_runtime: _runtime._call(_name, *args)),
            )
        self.module_cache[cache_key] = module_obj
        return module_obj

    def _call(self, name: str, *args: Any, env: Optional[dict[str, Any]] = None) -> Any:
        if "." in name:
            if env is None:
                raise UnilinguaError(f"Cannot resolve method call `{name}` without scope")
            method_fn = self._eval(name, env)
            if not callable(method_fn):
                raise UnilinguaError(f"Expression `{name}` is not callable")
            return method_fn(*args)
        if name in self._runtime_builtins():
            return self._runtime_builtins()[name](*args)
        if name not in self.functions:
            raise UnilinguaError(f"Unknown function: {name}")
        fn = self.functions[name]
        return self._invoke_function(fn, args)

    def _lookup(self, name: str, env: dict[str, Any]) -> Any:
        if name in env:
            return env[name]
        if name in self._globals:
            return self._globals[name]
        raise UnilinguaError(f"Line {self._current_line}: `{name}` has no value yet. Give it one first, e.g. {name} = []")

    def _set_line(self, line: int) -> bool:
        self._current_line = line
        return True

    def _eval_print(self, expr: str, env: dict[str, Any]) -> str:
        return show_value(self._eval(expr, env))

    def _eval_condition(self, expr: str, env: dict[str, Any]) -> bool:
        value = self._eval(expr, env)
        if not isinstance(value, bool):
            raise UnilinguaError(f"Line {self._current_line}: a condition must be true/false")
        return value

    def _eval(self, expr: str, env: dict[str, Any]) -> Any:
        tree = self._ast_cache.get(expr)
        if tree is None:
            try:
                tree = parse_expression(expr)
            except ExprError as exc:
                raise UnilinguaError(f"Line {self._current_line}: `{expr}` is not valid: {exc}") from exc
            self._ast_cache[expr] = tree
        try:
            return evaluate_expression(tree, _RuntimeContext(self, env))
        except UnilinguaError:
            raise
        except ExprNameError as exc:
            raise UnilinguaError(
                f"Line {self._current_line}: `{exc.name}` has no value yet. Give it one first, e.g. {exc.name} = 0"
            ) from exc
        except ExprError as exc:
            raise UnilinguaError(f"Line {self._current_line}: {exc}") from exc
        except ZeroDivisionError as exc:
            raise UnilinguaError(f"Line {self._current_line}: cannot divide by zero in `{expr}`") from exc
        except (ReturnSignal, BreakSignal, ContinueSignal):
            raise
        except Exception as exc:
            raise UnilinguaError(f"Line {self._current_line}: could not work out `{expr}`: {exc}") from exc


_SAFE_BUILTINS: dict[str, Any] = {
    "range": range, "len": len, "abs": checked_abs, "min": checked_min, "max": checked_max, "sum": checked_sum,
    "sorted": sorted, "str": str, "int": int, "float": float, "bool": bool,
}


class _RuntimeContext(ExprContext):
    """Connects the expression evaluator to a running Unilingua program."""

    def __init__(self, runtime: "UnilinguaRuntimeInterpreter", env: dict[str, Any]):
        self.runtime = runtime
        self.env = env

    def resolve(self, name: str) -> Any:
        if name in self.env:
            return self.env[name]
        runtime = self.runtime
        if name in runtime._globals:
            return runtime._globals[name]
        if name in runtime.functions:
            return lambda *args, _name=name: runtime._call(_name, *args)
        if name in runtime.classes:
            return lambda *args, _name=name: runtime._instantiate_class(_name, *args)
        builtins = runtime._runtime_builtins()
        if name in builtins:
            return builtins[name]
        if name in _SAFE_BUILTINS:
            return _SAFE_BUILTINS[name]
        raise ExprNameError(name)

    def new(self, class_name: str, args: list[Any]) -> Any:
        return self.runtime._instantiate_class(class_name, *args)

    def pointer(self, name: str) -> Any:
        if name in self.env:
            return UnilinguaPointer(self.env, name)
        if name in self.runtime._globals:
            return UnilinguaPointer(self.runtime._globals, name)
        raise UnilinguaError(f"Could not create pointer to unknown variable `{name}`")

    def is_pointer(self, value: Any) -> bool:
        return isinstance(value, UnilinguaPointer)

    def check_attr(self, name: str) -> None:
        if imports_restricted() and name in RESTRICTED_ATTRS:
            raise ExprError(
                f"`.{name}` is not available in the browser IDE "
                "(format specs can reach private attributes)"
            )


class UnilinguaPointer:
    def __init__(self, env: dict[str, Any], name: str):
        self._env = env
        self._name = name

    def get(self) -> Any:
        return self._env[self._name]

    def set(self, value: Any) -> None:
        self._env[self._name] = value

    def __repr__(self) -> str:
        return f"<pointer to {self._name}>"


class CodeGenerator:
    def __init__(self, type_context: Optional[TypeContext] = None, emit_all_helpers: bool = False):
        self.type_context = type_context or TypeContext()
        self.emit_all_helpers = emit_all_helpers
    
    def generate(self, program: Program) -> str:
        raise NotImplementedError

    def expr(self, expr: str) -> str:
        raise NotImplementedError

    def condition(self, expr: str) -> str:
        raise NotImplementedError


class PythonGenerator(CodeGenerator):
    def __init__(self, type_context: Optional[TypeContext] = None, emit_all_helpers: bool = False):
        super().__init__(type_context, emit_all_helpers)
        self._annotated: list[dict[str, str]] = [{}]   # scope stack: name -> declared type
        self._return_types: list[Optional[str]] = []

    def _typed(self, code: str, spec: Optional[str], what: str) -> str:
        if not spec:
            return code
        return f"_unilingua_typed({code}, {spec!r}, {what!r})"

    def generate(self, program: Program) -> str:
        features = _analyze_program_features(program)
        lines: list[str] = []

        need_any = self.emit_all_helpers or any(
            [
                features["needs_join"],
                features["needs_concat"],
                features["needs_len"],
                features["needs_pointer"],
                features["needs_mem"],
            ]
        )
        if need_any:
            lines.extend(["from typing import Any", ""])

        if self.emit_all_helpers or features["needs_join"]:
            lines.extend(
                [
                    "def _unilingua_text(value, _isa=isinstance, _bool=bool, _float=float, _int=int, _str=str, _seq=(list, tuple)):",
                    "    if _isa(value, _bool):",
                    "        return 'true' if value else 'false'",
                    "    if _isa(value, _float) and value.is_integer() and abs(value) < 1e15:",
                    "        return _str(_int(value))",
                    "    if _isa(value, _seq):",
                    "        return '[' + ', '.join(_unilingua_text(v) for v in value) + ']'",
                    "    return _str(value)",
                    "",
                    "def _unilingua_join(*parts, _isa=isinstance, _num=(int, float), _bool=bool):",
                    "    if len(parts) > 1 and all(_isa(p, _num) and not _isa(p, _bool) for p in parts):",
                    "        return _unilingua_text(_unilingua_check(sum(parts)))",
                    "    return ''.join(_unilingua_text(part) for part in parts)",
                    "",
                ]
            )

        if self.emit_all_helpers or features["needs_concat"]:
            lines.extend(
                [
                    "def _unilingua_concat(*parts):",
                    "    '''Unilingua concatenation with automatic type conversion'''",
                    "    result = ''",
                    "    for part in parts:",
                    "        result += str(part)",
                    "    return result",
                    "",
                ]
            )

        if self.emit_all_helpers or features["needs_len"]:
            lines.extend(
                [
                    "def _unilingua_len(obj):",
                    "    '''Safe length function that always uses built-in len'''",
                    "    return __builtins__['len'](obj) if isinstance(__builtins__, dict) else __builtins__.len(obj)",
                    "",
                ]
            )

        if self.emit_all_helpers or features["needs_pointer"]:
            lines.extend(
                [
                    "class _UnilinguaPointer:",
                    "    def __init__(self, env, name):",
                    "        self._env = env",
                    "        self._name = name",
                    "",
                    "    def get(self):",
                    "        return self._env[self._name]",
                    "",
                    "    def set(self, value):",
                    "        self._env[self._name] = value",
                    "",
                    "",
                    "def _unilingua_set_deref(pointer, value):",
                    "    pointer.set(value)",
                    "",
                ]
            )

        if self.emit_all_helpers or features["needs_mem"]:
            lines.extend(
                [
                    "def _unilingua_mem_int(value, what):",
                    "    if type(value) is not int:",
                    "        raise TypeError(what + ' must be a whole number')",
                    "    return value",
                    "",
                    "def MEM_NEW(size):",
                    "    count = _unilingua_mem_int(size, 'MEM_NEW size')",
                    "    if count < 0:",
                    "        raise ValueError('MEM_NEW size cannot be negative')",
                    "    return _UnilinguaList([0] * count, 'array[int]')",
                    "",
                    "def MEM_GET(buf, idx):",
                    "    pos = _unilingua_mem_int(idx, 'MEM_GET position')",
                    "    if not 0 <= pos < len(buf):",
                    "        raise IndexError(f'MEM_GET position {idx} is out of range')",
                    "    return buf[pos]",
                    "",
                    "def MEM_SET(buf, idx, value):",
                    "    pos = _unilingua_mem_int(idx, 'MEM_SET position')",
                    "    stored = _unilingua_mem_int(value, 'MEM_SET value')",
                    "    if not -9223372036854775808 <= stored <= 9223372036854775807:",
                    "        raise OverflowError('whole number overflow: whole numbers must fit in signed 64 bits')",
                    "    if not 0 <= pos < len(buf):",
                    "        raise IndexError(f'MEM_SET position {idx} is out of range')",
                    "    buf[pos] = stored",
                    "    return stored",
                    "",
                    "def MEM_LEN(buf):",
                    "    return len(buf)",
                    "",
                ]
            )

        functions = [stmt for stmt in program.body if isinstance(stmt, FunctionDef)]
        classes = [stmt for stmt in program.body if isinstance(stmt, ClassDef)]
        main = [stmt for stmt in program.body if not isinstance(stmt, (FunctionDef, ClassDef))]
        for cls in classes:
            lines.extend(self._class_def(cls))
            lines.append("")
        for fn in functions:
            lines.extend(self._function(fn))
            lines.append("")
        lines.extend(self._block(main, 0))
        body = "\n".join(lines)
        extra: list[str] = []
        # Checked arithmetic and friends, emitted only when used. These carry
        # the same error contract as the interpreter: signed 64-bit whole
        # numbers, division by zero is an error, decimals stay finite.
        if re.search(r"(_unilingua_(add|sub|mul|div|mod|pow|neg|pos|abs|range|range_iter|snapshot|set_index|set_attr|typed|append|sum|min|max|eq|ne|contains|order|bool)\(|_UnilinguaList\(|MEM_NEW\()", body):
            if "def _unilingua_text" not in body:
                extra += [
                    "def _unilingua_text(value, _isa=isinstance, _bool=bool, _float=float, _int=int, _str=str, _seq=(list, tuple)):",
                    "    if _isa(value, _bool):",
                    "        return 'true' if value else 'false'",
                    "    if _isa(value, _float) and value.is_integer() and abs(value) < 1e15:",
                    "        return _str(_int(value))",
                    "    if _isa(value, _seq):",
                    "        return '[' + ', '.join(_unilingua_text(v) for v in value) + ']'",
                    "    return _str(value)",
                    "",
                ]
            extra += [
                "class _UnilinguaList(list):",
                "    # A list carrying a written element contract ('array[int]')",
                "    # in _unilingua_elem: mutation through any alias is checked, and",
                "    # re-validating the same contract is O(1) (Rounds 3 R3-04/R3-07).",
                "    __slots__ = ('_unilingua_elem',)",
                "    def __init__(self, values=(), elem=None):",
                "        super().__init__(values)",
                "        self._unilingua_elem = elem",
                "    def __add__(self, other):",
                "        if isinstance(other, list):",
                "            return _UnilinguaList(list(self) + list(other))",
                "        return NotImplemented",
                "    def __getitem__(self, index):",
                "        result = super().__getitem__(index)",
                "        return _UnilinguaList(result) if isinstance(index, slice) else result",
                "",
                "def _unilingua_check(value, _type=type, _int=int, _float=float, _isa=isinstance, _complex=complex):",
                "    if _type(value) is _int and not -9223372036854775808 <= value <= 9223372036854775807:",
                "        raise OverflowError('whole number overflow: whole numbers must fit in signed 64 bits')",
                "    if _type(value) is _float and (value != value or value in (_float('inf'), _float('-inf'))):",
                "        raise OverflowError('number too large: decimal result is not finite')",
                "    if _isa(value, _complex):",
                "        raise ValueError('that power has no real-number answer')",
                "    return value",
                "",
                "def _unilingua_add(a, b, _type=type, _int=int, _float=float, _isa=isinstance, _str=str, _list=list):",
                "    if _type(a) is _int and _type(b) is _int:",
                "        r = a + b",
                "        if r > 9223372036854775807 or r < -9223372036854775808:",
                "            raise OverflowError('whole number overflow: whole numbers must fit in signed 64 bits')",
                "        return r",
                "    if _isa(a, _str) or _isa(b, _str):",
                "        return _unilingua_text(a) + _unilingua_text(b)",
                "    if _isa(a, _list) and _isa(b, _list):",
                "        return _UnilinguaList(list(a) + list(b))",
                "    if _isa(a, _list) or _isa(b, _list):",
                "        raise TypeError('a list can only be added to another list (or joined to text)')",
                "    if _type(a) not in (_int, float) or _type(b) not in (_int, float):",
                "        raise TypeError('true/false is not a number: + needs numbers')",
                "    return _unilingua_check(a + b)",
                "",
                "def _unilingua_sub(a, b, _type=type, _int=int):",
                "    if _type(a) not in (_int, float) or _type(b) not in (_int, float):",
                "        raise TypeError('true/false is not a number: - needs numbers')",
                "    if _type(a) is _int and _type(b) is _int:",
                "        r = a - b",
                "        if r > 9223372036854775807 or r < -9223372036854775808:",
                "            raise OverflowError('whole number overflow: whole numbers must fit in signed 64 bits')",
                "        return r",
                "    return _unilingua_check(a - b)",
                "",
                "def _unilingua_mul(a, b, _type=type, _int=int):",
                "    if _type(a) not in (_int, float) or _type(b) not in (_int, float):",
                "        raise TypeError('true/false is not a number: * needs numbers')",
                "    if _type(a) is _int and _type(b) is _int:",
                "        r = a * b",
                "        if r > 9223372036854775807 or r < -9223372036854775808:",
                "            raise OverflowError('whole number overflow: whole numbers must fit in signed 64 bits')",
                "        return r",
                "    return _unilingua_check(a * b)",
                "",
                "def _unilingua_div(a, b):",
                "    if type(a) not in (int, float) or type(b) not in (int, float):",
                "        raise TypeError('true/false is not a number: / needs numbers')",
                "    if b == 0:",
                "        raise ZeroDivisionError('cannot divide by zero')",
                "    return _unilingua_check(a / b)",
                "",
                "def _unilingua_mod(a, b):",
                "    if type(a) not in (int, float) or type(b) not in (int, float):",
                "        raise TypeError('true/false is not a number: % needs numbers')",
                "    if b == 0:",
                "        raise ZeroDivisionError('cannot divide by zero (remainder by zero)')",
                "    return _unilingua_check(a % b)",
                "",
                "def _unilingua_pow(a, b, _type=type, _int=int):",
                "    if _type(a) not in (_int, float) or _type(b) not in (_int, float):",
                "        raise TypeError('true/false is not a number: ** needs numbers')",
                "    if _type(a) is _int and _type(b) is _int:",
                "        if b < 0:",
                "            if a == 0:",
                "                raise ZeroDivisionError('cannot divide by zero (zero to a negative power)')",
                "            return _unilingua_check(float(a) ** b)",
                "        if a == 0:",
                "            return 1 if b == 0 else 0",
                "        if a == 1:",
                "            return 1",
                "        if a == -1:",
                "            return 1 if b % 2 == 0 else -1",
                "        r, base, exp = 1, a, b",
                "        while exp:",
                "            if exp & 1:",
                "                r = _unilingua_check(r * base)",
                "            exp >>= 1",
                "            if exp:",
                "                base = _unilingua_check(base * base)",
                "        return r",
                "    if a == 0 and b < 0:",
                "        raise ZeroDivisionError('cannot divide by zero (zero to a negative power)')",
                "    try:",
                "        return _unilingua_check(a ** b)",
                "    except OverflowError:",
                "        raise OverflowError('number too large: power result is not finite') from None",
                "",
                "def _unilingua_neg(a, _type=type, _int=int):",
                "    if _type(a) not in (_int, float):",
                "        raise TypeError('true/false is not a number: a sign needs a number')",
                "    if _type(a) is _int:",
                "        if a == -9223372036854775808:",
                "            raise OverflowError('whole number overflow: whole numbers must fit in signed 64 bits')",
                "        return -a",
                "    return _unilingua_check(-a)",
                "",
                "def _unilingua_pos(a):",
                "    if type(a) not in (int, float):",
                "        raise TypeError('true/false is not a number: a sign needs a number')",
                "    return _unilingua_check(+a)",
                "",
                "def _unilingua_abs(a, _abs=abs):",
                "    if type(a) not in (int, float):",
                "        raise TypeError('abs() takes one number, e.g. abs(0 - 5)')",
                "    return _unilingua_check(_abs(a))",
                "",
                "def _unilingua_bool(value):",
                "    if not isinstance(value, bool):",
                "        raise TypeError('a true/false value is needed here')",
                "    return value",
                "",
                "def _unilingua_eq(a, b):",
                "    # Booleans are a distinct type from numbers: true == 1 is",
                "    # false. Lists compare element by element; instances by identity.",
                "    if isinstance(a, bool) or isinstance(b, bool):",
                "        return isinstance(a, bool) and isinstance(b, bool) and a == b",
                "    if type(a) in (int, float) and type(b) in (int, float):",
                "        return a == b",
                "    if isinstance(a, str) or isinstance(b, str):",
                "        return isinstance(a, str) and isinstance(b, str) and a == b",
                "    if isinstance(a, list) and isinstance(b, list):",
                "        return len(a) == len(b) and all(_unilingua_eq(x, y) for x, y in zip(a, b))",
                "    if isinstance(a, dict) and isinstance(b, dict):",
                "        return len(a) == len(b) and all(any(_unilingua_eq(k, k2) and _unilingua_eq(v, v2) for k2, v2 in b.items()) for k, v in a.items())",
                "    return a is b",
                "",
                "def _unilingua_ne(a, b):",
                "    return not _unilingua_eq(a, b)",
                "",
                "def _unilingua_contains(item, seq):",
                "    if isinstance(seq, str):",
                "        return isinstance(item, str) and item in seq",
                "    if isinstance(seq, list):",
                "        return any(_unilingua_eq(item, element) for element in seq)",
                "    if isinstance(seq, dict):",
                "        return any(_unilingua_eq(item, key) for key in seq)",
                "    raise TypeError('IN needs a list or text on its right side')",
                "",
                "def _unilingua_order(op, a, b):",
                "    numeric = type(a) in (int, float) and type(b) in (int, float)",
                "    textual = isinstance(a, str) and isinstance(b, str)",
                "    if not (numeric or textual):",
                "        raise TypeError(op + ' compares two numbers or two texts; true/false has no ordering')",
                "    if op == '<':",
                "        return a < b",
                "    if op == '<=':",
                "        return a <= b",
                "    if op == '>':",
                "        return a > b",
                "    return a >= b",
                "",
                "def _unilingua_minmax(name, args):",
                "    values = list(args[0]) if len(args) == 1 and isinstance(args[0], list) else list(args)",
                "    if not values:",
                "        raise TypeError(name + '() of an empty list')",
                "    for value in values:",
                "        if type(value) not in (int, float):",
                "            raise TypeError(name + '() takes numbers')",
                "    return min(values) if name == 'min' else max(values)",
                "",
                "def _unilingua_min(*args):",
                "    return _unilingua_minmax('min', args)",
                "",
                "def _unilingua_max(*args):",
                "    return _unilingua_minmax('max', args)",
                "",
                "def _unilingua_range_iter(start, end, step, _range=range, _type=type, _int=int):",
                "    if _type(start) is not _int or _type(end) is not _int or _type(step) is not _int:",
                "        raise TypeError('RANGE bounds must be whole numbers')",
                "    if step == 0:",
                "        raise ValueError('RANGE step cannot be 0')",
                "    return _range(start, end + (1 if step > 0 else -1), step)",
                "",
                "def _unilingua_range(start, end, step):",
                "    # RANGE as a value is an ordinary list: RANGE 1 TO 3 == [1, 2, 3].",
                "    return _UnilinguaList(_unilingua_range_iter(start, end, step))",
                "",
                "def _unilingua_snapshot(values, _isa=isinstance, _list=list):",
                "    return _UnilinguaList(values) if _isa(values, _list) else values",
                "",
                "def _unilingua_set_index(container, index, value, _type=type, _int=int, _isa=isinstance, _list=list):",
                "    if _isa(container, _list) and _type(index) is not _int:",
                "        raise TypeError('a list position must be a whole number')",
                "    tag = getattr(container, '_unilingua_elem', None)",
                "    if tag is not None:",
                "        value = _unilingua_typed(value, tag[6:-1], 'list element')",
                "    container[index] = value",
                "    return value",
                "",
                "def _unilingua_append(container, value):",
                "    tag = getattr(container, '_unilingua_elem', None)",
                "    if tag is not None:",
                "        value = _unilingua_typed(value, tag[6:-1], 'list element')",
                "    container.append(value)",
                "    return container",
                "",
                "def _unilingua_sum(values):",
                "    total = 0",
                "    for value in values:",
                "        if type(value) not in (int, float):",
                "            raise TypeError('sum() needs a list of numbers')",
                "        total = _unilingua_check(total + value)",
                "    return total",
                "",
                "def _unilingua_set_attr(obj, name, value, _setattr=setattr):",
                "    _setattr(obj, name, value)",
                "    return value",
                "",
                "def _unilingua_typed(value, spec, what):",
                "    # A written annotation is enforced, not advisory: int rejects",
                "    # 1.5 and 1.0 alike; int widens to float, nothing else coerces.",
                "    spec = spec.strip()",
                "    low = spec.lower()",
                "    def bad():",
                "        return TypeError(what + ' is declared ' + spec + ' but got ' + type(value).__name__ + ' value ' + _unilingua_text(value))",
                "    if low in ('int', 'integer'):",
                "        if type(value) is not int:",
                "            raise bad()",
                "        return _unilingua_check(value)",
                "    if low in ('float', 'double'):",
                "        if type(value) is int:",
                "            return float(value)",
                "        if type(value) is float:",
                "            return _unilingua_check(value)",
                "        raise bad()",
                "    if low == 'number':",
                "        if type(value) in (int, float):",
                "            return _unilingua_check(value)",
                "        raise bad()",
                "    if low in ('string', 'str', 'text'):",
                "        if not isinstance(value, str):",
                "            raise bad()",
                "        return value",
                "    if low in ('bool', 'boolean'):",
                "        if not isinstance(value, bool):",
                "            raise bad()",
                "        return value",
                "    if low == 'void':",
                "        if value is not None:",
                "            raise bad()",
                "        return value",
                "    if low.startswith('array[') and spec.endswith(']'):",
                "        if isinstance(value, range):",
                "            value = _UnilinguaList(value)",
                "        if not isinstance(value, list):",
                "            raise bad()",
                "        tag = getattr(value, '_unilingua_elem', None)",
                "        if tag is not None and tag == low.replace(' ', ''):",
                "            return value  # already validated under this contract: O(1)",
                "        elem = spec[6:-1]",
                "        checked = [_unilingua_typed(v, elem, what + ' element') for v in value]",
                "        if tag is not None or any(c is not v for c, v in zip(checked, value)) or type(value) is not _UnilinguaList:",
                "            # Widening converts to a new list with the new contract;",
                "            # the original list and its contract are untouched.",
                "            return _UnilinguaList(checked, low.replace(' ', ''))",
                "        value._unilingua_elem = low.replace(' ', '')",
                "        return value",
                "    cls = globals().get(spec)",
                "    if isinstance(cls, type):",
                "        if not isinstance(value, cls):",
                "            raise bad()",
                "        return value",
                "    return value",
                "",
            ]
        if "_unilingua_len(" in body and "def _unilingua_len" not in body:
            extra += ["def _unilingua_len(obj, _len=len):", "    return _len(obj)", ""]
        if extra:
            head = []
            if "from typing import Any" in lines[:2]:
                head = lines[:2]
                lines = lines[2:]
            lines = head + extra + lines
        return "\n".join(lines).rstrip() + "\n"

    def _class_def(self, stmt: ClassDef) -> list[str]:
        lines = [f"class {stmt.name}:"]
        if not stmt.methods:
            return lines + ["    pass"]
        for method in stmt.methods:
            params = [name for name, _ in method.params]
            if not params or params[0] != "self":
                params = ["self"] + params
            is_ctor = method.name.lower() in {"init", "constructor"}
            py_method_name = "__init__" if is_ctor else method.name
            ret = "" if is_ctor or not method.return_type or method.return_type == "void" else f" -> {self._type(method.return_type)}"
            lines.append(f"    def {py_method_name}({', '.join(params)}){ret}:")
            self._annotated.append({n: t for n, t in method.params if t})
            self._return_types.append(None if is_ctor else method.return_type)
            checks = [f"        {n} = {self._typed(n, t, 'parameter `' + n + '` of `' + method.name + '`')}"
                      for n, t in method.params if t and n != "self"]
            body = self._block(method.body, 2)
            self._annotated.pop()
            self._return_types.pop()
            if not is_ctor and method.return_type and method.return_type != "void":
                body = body + [f"        raise TypeError('`{method.name}` is declared to return {method.return_type} but ended without RETURN')"]
            lines.extend(checks + body or ["        pass"])
            lines.append("")
        if lines and not lines[-1].strip():
            lines.pop()
        return lines

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = []
        for name, param_type in stmt.params:
            params.append(f"{name}: {self._type(param_type)}" if param_type else name)
        ret = "" if not stmt.return_type or stmt.return_type == "void" else f" -> {self._type(stmt.return_type)}"
        lines = [f"def {stmt.name}({', '.join(params)}){ret}:"]
        self._annotated.append({n: t for n, t in stmt.params if t})
        self._return_types.append(stmt.return_type)
        checks = [f"    {n} = {self._typed(n, t, 'parameter `' + n + '` of `' + stmt.name + '`')}"
                  for n, t in stmt.params if t]
        body = self._block(stmt.body, 1)
        self._annotated.pop()
        self._return_types.pop()
        if stmt.return_type and stmt.return_type != "void":
            body = body + [f"    raise TypeError('`{stmt.name}` is declared to return {stmt.return_type} but ended without RETURN')"]
        return lines + (checks + body or ["    pass"])

    def _block(self, body: list[Statement], indent: int) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                if stmt.var_type:
                    self._annotated[-1][stmt.name] = stmt.var_type
                spec = self._annotated[-1].get(stmt.name)
                code = self._typed(self.expr(stmt.expr), spec, f"`{stmt.name}`")
                lines.append(f"{ind}{stmt.name} = {code}")
            elif isinstance(stmt, SetAttrStmt):
                target = parse_expression(stmt.target)
                if target[0] == "attr":
                    base = self._py(target[1])
                    lines.append(f"{ind}_unilingua_set_attr({base}, {target[2]!r}, {self.expr(stmt.expr)})")
                else:
                    plain_target = re.sub(r"\bthis\.", "self.", stmt.target)
                    lines.append(f"{ind}{plain_target} = {self.expr(stmt.expr)}")
            elif isinstance(stmt, SetDerefStmt):
                lines.append(f"{ind}_unilingua_set_deref({self.expr(stmt.pointer_expr)}, {self.expr(stmt.expr)})")
            elif isinstance(stmt, SetIndexStmt):
                value_code = self.expr(stmt.expr)
                spec = self._annotated[-1].get(stmt.name, "")
                if spec.lower().startswith("array[") and spec.endswith("]"):
                    value_code = self._typed(value_code, spec[6:-1], f"`{stmt.name}` element")
                lines.append(f"{ind}_unilingua_set_index({self.expr(stmt.name)}, {self.expr(stmt.index)}, {value_code})")
            elif isinstance(stmt, AddStmt):
                code = f"_unilingua_add({stmt.name}, {self.expr(stmt.expr)})"
                code = self._typed(code, self._annotated[-1].get(stmt.name), f"`{stmt.name}`")
                lines.append(f"{ind}{stmt.name} = {code}")
            elif isinstance(stmt, AppendStmt):
                value_code = self.expr(stmt.expr)
                spec = self._annotated[-1].get(stmt.name, "")
                if spec.lower().startswith("array[") and spec.endswith("]"):
                    value_code = self._typed(value_code, spec[6:-1], f"`{stmt.name}` element")
                lines.append(f"{ind}_unilingua_append({self.expr(stmt.name)}, {value_code})")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}print({self.print_expr(stmt.expr)})")
            elif isinstance(stmt, ReturnStmt):
                ret_spec = self._return_types[-1] if self._return_types else None
                code = self._typed(self.expr(stmt.expr), ret_spec, "return value") if stmt.expr else ""
                lines.append(f"{ind}return {code}")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)})")
            elif isinstance(stmt, FunctionDef):
                lines.extend(f"{ind}{line}" for line in self._function(stmt))
            elif isinstance(stmt, ImportStmt):
                problem = restricted_import_problem(stmt)
                if problem:
                    raise UnilinguaError(problem)
                if stmt.is_unilingua_module:
                    raise UnilinguaError("IMPORT UNILINGUA is runtime-only right now; use `run` mode for Unilingua modules")
                alias = f" as {stmt.alias}" if stmt.alias else ""
                lines.append(f"{ind}import {stmt.module}{alias}")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}# {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f'{ind}"""{stmt.text}"""')
            elif isinstance(stmt, IfStmt):
                for idx, branch in enumerate(stmt.branches):
                    keyword = "if" if idx == 0 else "elif"
                    if branch.condition is None:
                        lines.append(f"{ind}else:")
                    else:
                        lines.append(f"{ind}{keyword} {self.condition(branch.condition)}:")
                    lines.extend(self._block(branch.body, indent + 1) or [f"{ind}    pass"])
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while {self.condition(stmt.condition)}:")
                lines.extend(self._block(stmt.body, indent + 1) or [f"{ind}    pass"])
            elif isinstance(stmt, ForStmt):
                iterable = self.expr(stmt.iterable)
                try:
                    is_range = parse_expression(stmt.iterable)[0] == "range"
                except ExprError:
                    is_range = False
                if is_range:
                    iterable = iterable.replace("_unilingua_range(", "_unilingua_range_iter(", 1)
                else:
                    iterable = f"_unilingua_snapshot({iterable})"
                lines.append(f"{ind}for {stmt.var} in {iterable}:")
                loop_body = self._block(stmt.body, indent + 1)
                spec = self._annotated[-1].get(stmt.var)
                if spec:
                    loop_body = [f"{ind}    {stmt.var} = {self._typed(stmt.var, spec, '`' + stmt.var + '`')}"] + loop_body
                lines.extend(loop_body or [f"{ind}    pass"])
        return lines

    # -- expressions are emitted from the same tree the interpreter evaluates ------------
    def _numeric(self, node: tuple) -> bool:
        kind = node[0]
        if kind in ("num", "len"):
            return True
        if kind == "un":
            return self._numeric(node[2])
        if kind == "bin":
            return node[1] != "+" or (self._numeric(node[2]) and self._numeric(node[3]))
        return False

    def _py(self, node: tuple) -> str:
        kind = node[0]
        if kind == "num":
            if isinstance(node[1], int) and abs(node[1]) > 2 ** 63 - 1:
                raise UnilinguaError(f"whole number {node[1]} does not fit in signed 64 bits")
            if isinstance(node[1], float) and node[1] in (float("inf"), float("-inf")):
                raise UnilinguaError("number too large: decimal literal is not finite")
            return repr(node[1])
        if kind == "str":
            return repr(node[1])
        if kind == "bool":
            return "True" if node[1] else "False"
        if kind == "name":
            return "self" if node[1] == "this" else node[1]
        if kind == "list":
            return "_UnilinguaList([" + ", ".join(self._py(e) for e in node[1]) + "])"
        if kind == "dict":
            return "{" + ", ".join(f"{self._py(k)}: {self._py(v)}" for k, v in node[1]) + "}"
        if kind == "un":
            if node[1] == "-" and node[2][0] == "num" and node[2][1] == 2 ** 63:
                return "(-9223372036854775807 - 1)"
            if node[1] == "-":
                return f"_unilingua_neg({self._py(node[2])})"
            return f"_unilingua_pos({self._py(node[2])})"
        if kind == "bin":
            a, b = self._py(node[2]), self._py(node[3])
            helper = {"+" : "_unilingua_add", "-": "_unilingua_sub", "*": "_unilingua_mul",
                      "/": "_unilingua_div", "%": "_unilingua_mod", "**": "_unilingua_pow"}[node[1]]
            return f"{helper}({a}, {b})"
        if kind == "and":
            return f"(_unilingua_bool({self._py(node[1])}) and _unilingua_bool({self._py(node[2])}))"
        if kind == "or":
            return f"(_unilingua_bool({self._py(node[1])}) or _unilingua_bool({self._py(node[2])}))"
        if kind == "not":
            return f"(not _unilingua_bool({self._py(node[1])}))"
        if kind == "cmp":
            return self._py_cmp(node[1], node[2])
        if kind == "call":
            if node[1][0] == "name" and node[1][1] == "abs" and len(node[2]) == 1:
                return f"_unilingua_abs({self._py(node[2][0])})"
            if node[1][0] == "name" and node[1][1] == "sum" and len(node[2]) == 1:
                return f"_unilingua_sum({self._py(node[2][0])})"
            if node[1][0] == "name" and node[1][1] in ("min", "max"):
                return f"_unilingua_{node[1][1]}({', '.join(self._py(a) for a in node[2])})"
            return f"{self._py(node[1])}({', '.join(self._py(a) for a in node[2])})"
        if kind == "attr":
            if imports_restricted() and node[2] in RESTRICTED_ATTRS:
                raise UnilinguaError(
                    f"`.{node[2]}` is not available in the browser IDE "
                    "(format specs can reach private attributes)"
                )
            return f"{self._py(node[1])}.{node[2]}"
        if kind == "index":
            return f"{self._py(node[1])}[{self._py(node[2])}]"
        if kind == "slice":
            lo = self._py(node[2]) if node[2] is not None else ""
            hi = self._py(node[3]) if node[3] is not None else ""
            return f"{self._py(node[1])}[{lo}:{hi}]"
        if kind == "new":
            return f"{node[1]}({', '.join(self._py(a) for a in node[2])})"
        if kind == "len":
            return f"_unilingua_len({self._py(node[1])})"
        if kind == "range":
            start, end = self._py(node[1]), self._py(node[2])
            step = self._py(node[3]) if node[3] is not None else "1"
            return f"_unilingua_range({start}, {end}, {step})"
        if kind == "addr":
            return f"_UnilinguaPointer(locals(), '{node[1]}')"
        if kind == "deref":
            return f"({self._py(node[1])}).get()"
        raise ExprError(f"cannot emit {kind}")

    def _py_cmp(self, left: tuple, rest: list, left_code: str | None = None) -> str:
        """Comparison chains through the Unilingua equality/ordering helpers,
        each middle value worked out once, short-circuiting like the
        interpreter (booleans are not numbers: true == 1 is false)."""
        op, right = rest[0]
        a = left_code if left_code is not None else self._py(left)
        b = self._py(right)
        tmp = None
        if len(rest) > 1:
            self._cmp_tmp = getattr(self, "_cmp_tmp", 0) + 1
            tmp = f"_unilingua_m{self._cmp_tmp}"
            b, b_code = tmp, b
        else:
            b_code = b
        if op == "==":
            code = f"_unilingua_eq({a}, {b})"
        elif op == "!=":
            code = f"_unilingua_ne({a}, {b})"
        elif op == "in":
            code = f"_unilingua_contains({a}, {b})"
        elif op == "not in":
            code = f"(not _unilingua_contains({a}, {b}))"
        else:
            code = f"_unilingua_order({op!r}, {a}, {b})"
        if len(rest) == 1:
            return code
        inner = self._py_cmp(right, rest[1:], left_code=tmp)
        return f"(lambda {tmp}: {code} and {inner})({b_code})"

    def expr(self, expr: str) -> str:
        try:
            return self._py(parse_expression(expr))
        except ExprError:
            pass
        return self._legacy_expr(expr)

    def _legacy_expr(self, expr: str) -> str:
        expr = re.sub(r"\bthis\.", "self.", expr)
        new_expr = parse_new_expr(expr)
        if new_expr:
            class_name, args = new_expr
            return f"{class_name}({', '.join(self.expr(arg) for arg in args)})"
        address_name = parse_address_of_expr(expr)
        if address_name:
            return f"_UnilinguaPointer(locals(), '{address_name}')"
        deref_expr = parse_deref_expr(expr)
        if deref_expr:
            return f"({self.expr(deref_expr)}).get()"
        length_parts = parse_length_expr_with_rest(expr)
        if length_parts:
            length_expr, rest = length_parts
            len_rendered = f"_unilingua_len({self.expr(length_expr)})"
            if not rest:
                return len_rendered
            expr = f"{len_rendered} {rest}"
        range_parts = parse_range_expr(expr)
        if range_parts:
            start, end, step = [self.expr(part) for part in range_parts]
            return f"_unilingua_range({start}, {end}, {step})"
        
        # Normalize and apply call syntax conversion first
        expr = normalize_condition(replace_call_syntax(replace_new_syntax(expr, self.expr), self.expr), "python")
        
        # Use _unilingua_concat ONLY when we detect string literals
        # This is conservative: we only concatenate when we're sure a string is involved
        parts = split_top_level(expr, "+")
        if len(parts) > 1:
            # Check if any part is a string literal
            has_string_literal = any(part.strip().startswith(('"', "'")) for part in parts)
            
            if has_string_literal:
                # If there's a string literal, use concat for safe type coercion
                return "_unilingua_concat(" + ", ".join(parts) + ")"
        
        return expr

    def condition(self, expr: str) -> str:
        return f"_unilingua_bool({normalize_condition(self.expr(expr), 'python')})"

    def print_expr(self, expr: str) -> str:
        # One expression, worked out once: print [1, 2] + [3] is a list
        # concatenation, not two things joined as text.
        return f"_unilingua_join({self.expr(expr)})"

    def _type(self, unilingua_type: Optional[str]) -> str:
        return {"int": "int", "string": "str", "bool": "bool"}.get(unilingua_type or "", "Any")


def _typed_backend(module: str, func: str, **kwargs: Any):
    def run(program: Program) -> str:
        return getattr(importlib.import_module(module), func)(program, **kwargs)
    return run


_TYPED_BACKENDS: dict[TargetLang, Any] = {
    TargetLang.JAVASCRIPT: _typed_backend("unilingua_codegen", "generate_js"),
    TargetLang.TYPESCRIPT: _typed_backend("unilingua_codegen", "generate_js", typescript=True),
    TargetLang.JAVA: _typed_backend("unilingua_codegen_c", "generate_java"),
    TargetLang.CPP: _typed_backend("unilingua_codegen_c", "generate_cpp"),
    TargetLang.RUST: _typed_backend("unilingua_codegen_rust", "generate_rust"),
    TargetLang.C: _typed_backend("unilingua_codegen_c", "generate_c"),
}


class UnilinguaInterpreter:
    def __init__(self, target_lang: TargetLang = TargetLang.PYTHON, emit_all_helpers: bool = False):
        self.target_lang = target_lang
        self.errors: list[str] = []
        self.emit_all_helpers = emit_all_helpers

    def parse(self, code: str) -> Program:
        return UnilinguaParser(code).parse()

    def run(self, code: str) -> list[str]:
        program = self.parse(code)
        _raise_if_semantic_errors(program)
        return UnilinguaRuntimeInterpreter(program).run()

    def check(self, code: str, strict: bool = False) -> list[str]:
        try:
            program = self.parse(code)
        except UnilinguaError as exc:
            return [str(exc)]
        diagnostics = _check_expression_syntax(program)
        diagnostics.extend(restricted_import_diagnostics(program))
        diagnostics.extend(UnilinguaSemanticValidator(program).validate())
        if strict:
            diagnostics.extend(UnilinguaStrictAnalyzer(program).validate())
        return diagnostics

    def compile(self, code: str, output_file: Optional[str] = None) -> str:
        program = self.parse(code)
        validator = UnilinguaSemanticValidator(program)
        _raise_if_semantic_errors(program, validator)
        if self.target_lang != TargetLang.PYTHON and _contains_python_runtime_only_features(program):
            raise UnilinguaError(
                "This program uses Python-runtime-only features (IMPORT, ADDRESS OF, DEREF). "
                "Compile with target `python` or remove those features for cross-compilation."
            )
        if self.target_lang in _TYPED_BACKENDS:
            from unilingua_codegen import CodegenError
            try:
                compiled = _TYPED_BACKENDS[self.target_lang](program)
            except CodegenError as exc:
                raise UnilinguaError(str(exc)) from exc
            if output_file:
                Path(output_file).write_text(compiled, encoding="utf-8")
            return compiled
        generators: dict[TargetLang, CodeGenerator] = {
            TargetLang.PYTHON: PythonGenerator(validator.type_context, emit_all_helpers=self.emit_all_helpers),
        }
        if self.target_lang not in generators:
            raise UnilinguaError(f"No compiler implemented for language: {self.target_lang.value}")
        compiled = generators[self.target_lang].generate(program)
        if output_file:
            Path(output_file).write_text(compiled, encoding="utf-8")
        return compiled


def _contains_python_runtime_only_features(program: Program) -> bool:
    def expr_has_pointer_feature(expr: str) -> bool:
        return parse_address_of_expr(expr) is not None or parse_deref_expr(expr) is not None

    def walk(body: list[Statement]) -> bool:
        for stmt in body:
            if isinstance(stmt, ImportStmt):
                return True
            if isinstance(stmt, SetDerefStmt):
                return True
            if isinstance(stmt, AssignStmt) and expr_has_pointer_feature(stmt.expr):
                return True
            if isinstance(stmt, SetIndexStmt) and (expr_has_pointer_feature(stmt.index) or expr_has_pointer_feature(stmt.expr)):
                return True
            if isinstance(stmt, AddStmt) and expr_has_pointer_feature(stmt.expr):
                return True
            if isinstance(stmt, AppendStmt) and expr_has_pointer_feature(stmt.expr):
                return True
            if isinstance(stmt, PrintStmt) and expr_has_pointer_feature(stmt.expr):
                return True
            if isinstance(stmt, ReturnStmt) and expr_has_pointer_feature(stmt.expr):
                return True
            if isinstance(stmt, CallStmt) and any(expr_has_pointer_feature(arg) for arg in stmt.args):
                return True
            if isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    if expr_has_pointer_feature(branch.condition or "") or walk(branch.body):
                        return True
            if isinstance(stmt, WhileStmt) and (expr_has_pointer_feature(stmt.condition) or walk(stmt.body)):
                return True
            if isinstance(stmt, ForStmt) and (expr_has_pointer_feature(stmt.iterable) or walk(stmt.body)):
                return True
            if isinstance(stmt, ClassDef):
                for method in stmt.methods:
                    if walk(method.body):
                        return True
        return False

    return walk(program.body)


def _contains_class_features(program: Program) -> bool:
    def expr_has_new(expr: str) -> bool:
        return parse_new_expr(expr) is not None

    def walk(body: list[Statement]) -> bool:
        for stmt in body:
            if isinstance(stmt, ClassDef):
                return True
            if isinstance(stmt, SetAttrStmt):
                return True
            if isinstance(stmt, AssignStmt) and expr_has_new(stmt.expr):
                return True
            if isinstance(stmt, SetIndexStmt) and expr_has_new(stmt.expr):
                return True
            if isinstance(stmt, AddStmt) and expr_has_new(stmt.expr):
                return True
            if isinstance(stmt, AppendStmt) and expr_has_new(stmt.expr):
                return True
            if isinstance(stmt, PrintStmt) and expr_has_new(stmt.expr):
                return True
            if isinstance(stmt, ReturnStmt) and expr_has_new(stmt.expr):
                return True
            if isinstance(stmt, CallStmt):
                if "." in stmt.name:
                    return True
                if any(expr_has_new(arg) for arg in stmt.args):
                    return True
            if isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    if expr_has_new(branch.condition or "") or walk(branch.body):
                        return True
            if isinstance(stmt, WhileStmt) and (expr_has_new(stmt.condition) or walk(stmt.body)):
                return True
            if isinstance(stmt, ForStmt) and (expr_has_new(stmt.iterable) or walk(stmt.body)):
                return True
        return False

    return walk(program.body)


def _analyze_program_features(program: Program) -> dict[str, bool]:
    features = {
        "needs_join": False,
        "needs_concat": False,
        "needs_len": False,
        "needs_pointer": False,
        "needs_mem": False,
        "needs_range": False,
    }

    def check_expr(expr: str, *, detect_concat: bool = True) -> None:
        expr_upper = expr.upper()
        if "LENGTH OF" in expr_upper:
            features["needs_len"] = True
        if "RANGE" in expr_upper:
            features["needs_range"] = True
        if "ADDRESS OF" in expr_upper or "DEREF" in expr_upper:
            features["needs_pointer"] = True

        if parse_length_expr(expr) is not None:
            features["needs_len"] = True
        if parse_range_expr(expr) is not None:
            features["needs_range"] = True
        if parse_address_of_expr(expr) is not None or parse_deref_expr(expr) is not None:
            features["needs_pointer"] = True
        if re.search(r"\bMEM_(?:NEW|GET|SET|LEN)\b", expr, flags=re.IGNORECASE):
            features["needs_mem"] = True

        if detect_concat:
            expr_norm = normalize_condition(replace_call_syntax(replace_new_syntax(expr, lambda e: e), lambda e: e), "python")
            parts = split_top_level(expr_norm, "+")
            if len(parts) > 1 and any(part.strip().startswith(('"', "'")) for part in parts):
                features["needs_concat"] = True

    def walk(body: list[Statement]) -> None:
        for stmt in body:
            if isinstance(stmt, FunctionDef):
                walk(stmt.body)
            if isinstance(stmt, AssignStmt):
                check_expr(stmt.expr)
            elif isinstance(stmt, SetDerefStmt):
                features["needs_pointer"] = True
                check_expr(stmt.pointer_expr)
                check_expr(stmt.expr)
            elif isinstance(stmt, SetAttrStmt):
                check_expr(stmt.expr)
            elif isinstance(stmt, SetIndexStmt):
                check_expr(stmt.index)
                check_expr(stmt.expr)
            elif isinstance(stmt, AddStmt):
                check_expr(stmt.expr)
            elif isinstance(stmt, AppendStmt):
                check_expr(stmt.expr)
            elif isinstance(stmt, PrintStmt):
                features["needs_join"] = True
                check_expr(stmt.expr, detect_concat=False)
            elif isinstance(stmt, ReturnStmt):
                check_expr(stmt.expr)
            elif isinstance(stmt, CallStmt):
                if stmt.name in {"MEM_NEW", "MEM_GET", "MEM_SET", "MEM_LEN"}:
                    features["needs_mem"] = True
                for arg in stmt.args:
                    check_expr(arg)
            elif isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    if branch.condition:
                        check_expr(branch.condition)
                    walk(branch.body)
            elif isinstance(stmt, WhileStmt):
                check_expr(stmt.condition)
                walk(stmt.body)
            elif isinstance(stmt, ForStmt):
                check_expr(stmt.iterable)
                walk(stmt.body)
            elif isinstance(stmt, ClassDef):
                for method in stmt.methods:
                    walk(method.body)

    walk(program.body)
    return features


def _build_reserved_identifier_map(program: Program, reserved_keywords: set[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    taken: set[str] = set()

    def reserve(name: str) -> None:
        taken.add(name)
        taken.add(name.lower())

    for stmt in program.body:
        if isinstance(stmt, FunctionDef):
            reserve(stmt.name)
        elif isinstance(stmt, ClassDef):
            reserve(stmt.name)

    for stmt in program.body:
        if isinstance(stmt, FunctionDef):
            original = stmt.name
            if original.lower() in reserved_keywords:
                candidate = f"_unilingua_{original}"
                suffix = 1
                while candidate in taken or candidate.lower() in reserved_keywords:
                    candidate = f"_unilingua_{original}_{suffix}"
                    suffix += 1
                mapping[original] = candidate
                reserve(candidate)
        elif isinstance(stmt, ClassDef):
            original = stmt.name
            if original.lower() in reserved_keywords:
                candidate = f"Unilingua{original}"
                suffix = 1
                while candidate in taken or candidate.lower() in reserved_keywords:
                    candidate = f"Unilingua{original}{suffix}"
                    suffix += 1
                mapping[original] = candidate
                reserve(candidate)

    return mapping


def _apply_identifier_map_to_calls(expr: str, name_map: dict[str, str]) -> str:
    if not name_map:
        return expr
    for original, mapped in name_map.items():
        expr = re.sub(rf"\b{re.escape(original)}\s*\(", f"{mapped}(", expr)
    return expr


def _resolve_unilingua_module_path(spec: str) -> Path:
    cleaned = spec.strip()
    if (cleaned.startswith('"') and cleaned.endswith('"')) or (cleaned.startswith("'") and cleaned.endswith("'")):
        cleaned = cleaned[1:-1]
    else:
        cleaned = cleaned.replace(".", os.sep)
    candidate = Path(cleaned)
    if candidate.suffix.lower() not in (".uni", ".bbl"):
        # .uni is the current extension; a legacy .bbl module still resolves.
        uni = candidate.with_suffix(".uni")
        base = uni if uni.is_absolute() else (Path.cwd() / uni)
        if base.exists():
            return base
        candidate = candidate.with_suffix(".bbl")
    return candidate if candidate.is_absolute() else (Path.cwd() / candidate)


def _check_expression_syntax(program: Program) -> list[str]:
    """Report malformed expressions (with line numbers) before anything runs."""
    problems: list[str] = []

    def check(line: int, text: Any) -> None:
        if isinstance(text, str) and text.strip():
            try:
                parse_expression(text)
            except ExprError as exc:
                problems.append(f"Line {line}: `{text}` is not valid: {exc}")

    def walk_body(body: list[Statement]) -> None:
        for stmt in body:
            for name in ("expr", "condition", "iterable", "index", "pointer_expr"):
                check(stmt.line, getattr(stmt, name, None))
            for arg in getattr(stmt, "args", None) or []:
                check(stmt.line, arg)
            for branch in getattr(stmt, "branches", None) or []:
                check(stmt.line, branch.condition)
                walk_body(branch.body)
            for name in ("body", "methods"):
                inner = getattr(stmt, name, None)
                if isinstance(inner, list):
                    walk_body(inner)

    walk_body(program.body)
    return problems


class UnilinguaSemanticValidator:
    def __init__(self, program: Program):
        self.program = program
        self._functions: dict[str, FunctionDef] = {
            stmt.name: stmt for stmt in program.body if isinstance(stmt, FunctionDef)
        }
        self._classes: dict[str, ClassDef] = {
            stmt.name: stmt for stmt in program.body if isinstance(stmt, ClassDef)
        }
        self.type_context = TypeContext()
        self._build_type_context()

    def _build_type_context(self) -> None:
        """Build type context from function definitions"""
        for func in self.program.body:
            if isinstance(func, FunctionDef):
                param_types = [TypeSystem.parse_type_string(ptype) for _, ptype in func.params]
                return_type = TypeSystem.parse_type_string(func.return_type)
                self.type_context.set_function(func.name, param_types, return_type)
            elif isinstance(func, ClassDef):
                for method in func.methods:
                    method_name = f"{func.name}.{method.name}"
                    param_types = [TypeSystem.parse_type_string(ptype) for _, ptype in method.params]
                    return_type = TypeSystem.parse_type_string(method.return_type)
                    self.type_context.set_function(method_name, param_types, return_type)

    def validate(self) -> list[str]:
        errors: list[str] = []

        def check_call(line: int, name: str, arg_count: int) -> None:
            if name in {"MEM_NEW", "MEM_GET", "MEM_SET", "MEM_LEN"}:
                expected = {"MEM_NEW": 1, "MEM_GET": 2, "MEM_SET": 3, "MEM_LEN": 1}[name]
                if arg_count != expected:
                    errors.append(
                        f"Line {line}: function `{name}` expects {expected} argument(s), got {arg_count}"
                    )
                return
            if "." in name:
                # Instance/class method dispatch is resolved at runtime/generation.
                return
            fn = self._functions.get(name)
            if fn is None:
                errors.append(f"Line {line}: unknown function `{name}`")
                return
            expected = len(fn.params)
            if arg_count != expected:
                errors.append(
                    f"Line {line}: function `{name}` expects {expected} argument(s), got {arg_count}"
                )

        def check_expr(line: int, expr: str) -> None:
            new_construct = parse_new_expr(expr)
            if new_construct is not None:
                class_name, args = new_construct
                if class_name not in self._classes:
                    errors.append(f"Line {line}: unknown class `{class_name}`")
                for arg in args:
                    check_expr(line, arg)
            for call_name, arg_count in _find_call_invocations(expr):
                check_call(line, call_name, arg_count)

        def walk(body: list[Statement], local_context: Optional[TypeContext] = None) -> None:
            ctx = local_context or self.type_context
            for stmt in body:
                if isinstance(stmt, AssignStmt):
                    # Track variable type
                    if stmt.var_type:
                        var_type = TypeSystem.parse_type_string(stmt.var_type)
                    else:
                        var_type = TypeSystem.infer_type(stmt.expr)
                    ctx.set_variable(stmt.name, var_type)
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, SetDerefStmt):
                    check_expr(stmt.line, stmt.pointer_expr)
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, SetAttrStmt):
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, SetIndexStmt):
                    check_expr(stmt.line, stmt.index)
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, AddStmt):
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, AppendStmt):
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, PrintStmt):
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, ReturnStmt):
                    check_expr(stmt.line, stmt.expr)
                elif isinstance(stmt, CallStmt):
                    check_call(stmt.line, stmt.name, len(stmt.args))
                    for arg in stmt.args:
                        check_expr(stmt.line, arg)
                elif isinstance(stmt, IfStmt):
                    for branch in stmt.branches:
                        if branch.condition:
                            check_expr(stmt.line, branch.condition)
                        walk(branch.body, ctx)
                elif isinstance(stmt, WhileStmt):
                    check_expr(stmt.line, stmt.condition)
                    walk(stmt.body, ctx)
                elif isinstance(stmt, ForStmt):
                    check_expr(stmt.line, stmt.iterable)
                    walk(stmt.body, ctx)
                elif isinstance(stmt, ClassDef):
                    for method in stmt.methods:
                        method_ctx = TypeContext()
                        method_ctx.functions = dict(ctx.functions)
                        method_ctx.variables = dict(ctx.variables)
                        for pname, ptype in method.params:
                            method_ctx.set_variable(pname, TypeSystem.parse_type_string(ptype))
                        walk(method.body, method_ctx)

        walk(self.program.body)
        return errors


def _find_call_invocations(expr: str) -> list[tuple[str, int]]:
    pattern = re.compile(r"\bCALL\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s+WITH\s+", re.IGNORECASE)
    calls: list[tuple[str, int]] = []
    start_search = 0
    while True:
        match = pattern.search(expr, start_search)
        if not match:
            return calls
        args_start = match.end()
        args_end = _find_call_arg_end(expr, args_start)
        args_text = expr[args_start:args_end].strip()
        args = split_call_args(args_text) if args_text else []
        calls.append((match.group(1), len(args)))
        start_search = args_end


def _raise_if_semantic_errors(program: Program, validator: Optional[UnilinguaSemanticValidator] = None) -> None:
    if validator is None:
        validator = UnilinguaSemanticValidator(program)
    errors = validator.validate()
    if errors:
        raise UnilinguaError(errors[0])


class UnilinguaStrictAnalyzer:
    _EXPR_KEYWORDS = {
        "TRUE",
        "FALSE",
        "AND",
        "OR",
        "NOT",
        "CALL",
        "WITH",
        "RANGE",
        "TO",
        "STEP",
        "LENGTH",
        "OF",
        "ADDRESS",
        "DEREF",
        "NEW",
        "IN",
    }

    _BUILTINS = {
        "len", "range", "abs", "min", "max", "sum", "sorted", "str", "int", "float", "bool",
        "MEM_NEW", "MEM_GET", "MEM_SET", "MEM_LEN"
    }

    def __init__(self, program: Program):
        self.program = program
        self.functions: dict[str, FunctionDef] = {
            stmt.name: stmt for stmt in program.body if isinstance(stmt, FunctionDef)
        }
        self.classes: set[str] = {
            stmt.name for stmt in program.body if isinstance(stmt, ClassDef)
        }
        self.diagnostics: list[str] = []

    def validate(self) -> list[str]:
        self._check_annotations()
        top_level = [stmt for stmt in self.program.body if not isinstance(stmt, FunctionDef)]
        self._walk_block(top_level, declared=set())
        global_names = self._assigned_names(top_level)
        for fn in self.functions.values():
            params = {name for name, _ in fn.params}
            self._warn_global_writes(fn.body, global_names, set(params))
            self._walk_block(fn.body, declared=params | global_names)
        return self.diagnostics

    # -- annotation contract, statically provable cases ---------------------
    @staticmethod
    def _provably_bad(actual: Any, declared: Any) -> bool:
        """True when `actual` can never satisfy the declared annotation.
        Unknowns and `number` (whole-or-decimal at runtime) are not provable."""
        if actual is None or declared is None or actual == declared:
            return False
        if declared in ("float", "number") and actual == "int":
            return False
        if declared == "number" and actual == "float":
            return False
        if actual == "number" and declared in ("int", "float"):
            return False
        if isinstance(actual, tuple) and isinstance(declared, tuple) \
                and actual[0] == declared[0] == "list":
            if actual[1] is None:
                return False
            return UnilinguaStrictAnalyzer._provably_bad(actual[1], declared[1])
        return True

    def _check_annotations(self) -> None:
        try:
            from unilingua_typer import TypeProblem, analyze, parse_type, tree
            ty = analyze(self.program)
        except Exception:
            return  # Python-only features: runtime guards still enforce
        class_names = set(ty.classes)

        def label(t: Any) -> str:
            if isinstance(t, tuple):
                return f"array[{label(t[1])}]" if t[0] == "list" else t[1]
            return str(t)

        def check_value(line: int, what: str, expr_text: str, declared: Any, scope: Any) -> None:
            if declared is None or not expr_text:
                return
            try:
                actual = ty.type_of(tree(expr_text), scope)
            except Exception:
                return
            if self._provably_bad(actual, declared):
                self.diagnostics.append(
                    f"Line {line}: {what} is declared {label(declared)} "
                    f"but this value is {label(actual)} "
                    f"(annotations are enforced, not converted)"
                )

        def check_tree(line: int, node: Any, scope: Any) -> None:
            if not isinstance(node, tuple) or not node:
                return
            kind = node[0]
            try:
                if kind == "index" and ty.type_of(node[2], scope) == "float":
                    self.diagnostics.append(
                        f"Line {line}: a list position must be a whole number, not a decimal")
                if kind == "range":
                    for part in node[1:]:
                        if part is not None and ty.type_of(part, scope) == "float":
                            self.diagnostics.append(
                                f"Line {line}: RANGE bounds must be whole numbers, not decimals")
                if kind == "call" and node[1][0] == "name":
                    fname, args = node[1][1], node[2]
                    if fname in ("MEM_NEW", "MEM_GET", "MEM_SET"):
                        positions = [0] if fname == "MEM_NEW" else [1, 2][:len(args) - 1]
                        for i in positions:
                            if i < len(args) and ty.type_of(args[i], scope) == "float":
                                self.diagnostics.append(
                                    f"Line {line}: {fname} positions, sizes and values "
                                    f"must be whole numbers, not decimals")
                    info = ty.funcs.get(fname)
                    if info is None and fname in ty.classes and ty.classes[fname].init:
                        info = ty.classes[fname].init
                    if info is not None:
                        for arg, (pname, ptype) in zip(args, info.params):
                            if pname in info.declared_params:
                                actual = ty.type_of(arg, scope)
                                if self._provably_bad(actual, ptype):
                                    self.diagnostics.append(
                                        f"Line {line}: parameter `{pname}` of `{fname}` is "
                                        f"declared {label(ptype)} but this value is {label(actual)} "
                                        f"(annotations are enforced, not converted)")
            except Exception:
                pass
            for child in node[1:]:
                if isinstance(child, tuple):
                    check_tree(line, child, scope)
                elif isinstance(child, list):
                    for item in child:
                        if isinstance(item, tuple):
                            check_tree(line, item, scope)
                            for sub in item:
                                if isinstance(sub, tuple):
                                    check_tree(line, sub, scope)

        def walk(body: list[Statement], scope: Any, fn: Optional[FunctionDef] = None) -> None:
            for stmt in body:
                exprs: list[str] = []
                if isinstance(stmt, AssignStmt):
                    exprs = [stmt.expr]
                    if stmt.var_type:
                        check_value(stmt.line, f"`{stmt.name}`", stmt.expr,
                                    parse_type(stmt.var_type, class_names), scope)
                elif isinstance(stmt, (PrintStmt, AddStmt, AppendStmt)):
                    exprs = [stmt.expr]
                elif isinstance(stmt, SetIndexStmt):
                    exprs = [stmt.index, stmt.expr]
                elif isinstance(stmt, SetAttrStmt):
                    exprs = [stmt.expr]
                elif isinstance(stmt, ReturnStmt):
                    exprs = [stmt.expr]
                    if fn is not None and fn.return_type:
                        check_value(stmt.line, f"return value of `{fn.name}`", stmt.expr,
                                    parse_type(fn.return_type, class_names), scope)
                elif isinstance(stmt, CallStmt):
                    exprs = list(stmt.args)
                    if stmt.name in ty.funcs:
                        info = ty.funcs[stmt.name]
                        for arg, (pname, ptype) in zip(stmt.args, info.params):
                            if pname in info.declared_params:
                                try:
                                    actual = ty.type_of(tree(arg), scope)
                                except Exception:
                                    continue
                                if self._provably_bad(actual, ptype):
                                    self.diagnostics.append(
                                        f"Line {stmt.line}: parameter `{pname}` of `{stmt.name}` is "
                                        f"declared {label(ptype)} but this value is {label(actual)} "
                                        f"(annotations are enforced, not converted)")
                elif isinstance(stmt, IfStmt):
                    for branch in stmt.branches:
                        if branch.condition:
                            try:
                                check_tree(stmt.line, tree(branch.condition), scope)
                            except Exception:
                                pass
                        walk(branch.body, scope, fn)
                    continue
                elif isinstance(stmt, WhileStmt):
                    exprs = [stmt.condition]
                    walk(stmt.body, scope, fn)
                elif isinstance(stmt, ForStmt):
                    exprs = [stmt.iterable]
                    walk(stmt.body, scope, fn)
                elif isinstance(stmt, ClassDef):
                    cls = ty.classes.get(stmt.name)
                    for method in stmt.methods:
                        mscope = scope
                        if cls is not None:
                            mscope = cls.init if method.name.lower() in ("init", "constructor") \
                                else cls.methods.get(method.name, scope)
                        walk(method.body, mscope, method)
                    continue
                elif isinstance(stmt, FunctionDef):
                    walk(stmt.body, ty.funcs.get(stmt.name, scope), stmt)
                    continue
                for text in exprs:
                    if text:
                        try:
                            check_tree(stmt.line, tree(text), scope)
                        except Exception:
                            pass

        walk(self.program.body, ty.main)

    def _assigned_names(self, body: list[Statement]) -> set[str]:
        names: set[str] = set()
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                names.add(stmt.name)
            elif isinstance(stmt, ImportStmt):
                names.add(stmt.alias or stmt.module.split(".")[-1])
            elif isinstance(stmt, ForStmt):
                names.add(stmt.var)
                names |= self._assigned_names(stmt.body)
            elif isinstance(stmt, WhileStmt):
                names |= self._assigned_names(stmt.body)
            elif isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    names |= self._assigned_names(branch.body)
        return names

    def _warn_global_writes(self, body: list[Statement], global_names: set[str], local: set[str]) -> None:
        for stmt in body:
            if isinstance(stmt, (AssignStmt, AddStmt)):
                if stmt.name in global_names and stmt.name not in local:
                    self.diagnostics.append(
                        f"Line {stmt.line}: `{stmt.name}` is a global; changing it inside a function only changes "
                        f"a separate copy. RETURN the new value and set it outside instead"
                    )
                local.add(stmt.name)
            elif isinstance(stmt, ForStmt):
                local.add(stmt.var)
                self._warn_global_writes(stmt.body, global_names, local)
            elif isinstance(stmt, WhileStmt):
                self._warn_global_writes(stmt.body, global_names, local)
            elif isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    self._warn_global_writes(branch.body, global_names, local)

    def _walk_block(self, body: list[Statement], declared: set[str]) -> set[str]:
        current = set(declared)
        terminated = False
        for stmt in body:
            if terminated:
                self.diagnostics.append(f"Line {stmt.line}: unreachable statement")
                continue

            if isinstance(stmt, AssignStmt):
                self._check_expr(stmt.line, stmt.expr, current)
                current.add(stmt.name)
            elif isinstance(stmt, SetDerefStmt):
                self._check_expr(stmt.line, stmt.pointer_expr, current)
                self._check_expr(stmt.line, stmt.expr, current)
            elif isinstance(stmt, SetAttrStmt):
                self._check_expr(stmt.line, stmt.expr, current)
            elif isinstance(stmt, SetIndexStmt):
                base_name = stmt.name.split(".", 1)[0]
                if base_name not in current:
                    self.diagnostics.append(f"Line {stmt.line}: undefined variable `{stmt.name}`")
                self._check_expr(stmt.line, stmt.index, current)
                self._check_expr(stmt.line, stmt.expr, current)
            elif isinstance(stmt, AddStmt):
                if stmt.name not in current:
                    self.diagnostics.append(f"Line {stmt.line}: undefined variable `{stmt.name}`")
                self._check_expr(stmt.line, stmt.expr, current)
            elif isinstance(stmt, AppendStmt):
                if stmt.name not in current:
                    self.diagnostics.append(f"Line {stmt.line}: undefined variable `{stmt.name}`")
                self._check_expr(stmt.line, stmt.expr, current)
            elif isinstance(stmt, PrintStmt):
                self._check_expr(stmt.line, stmt.expr, current)
            elif isinstance(stmt, ReturnStmt):
                self._check_expr(stmt.line, stmt.expr, current)
                terminated = True
            elif isinstance(stmt, BreakStmt):
                terminated = True
            elif isinstance(stmt, ContinueStmt):
                terminated = True
            elif isinstance(stmt, CallStmt):
                for arg in stmt.args:
                    self._check_expr(stmt.line, arg, current)
            elif isinstance(stmt, ImportStmt):
                binding = stmt.alias or stmt.module.split(".")[-1]
                current.add(binding)
            elif isinstance(stmt, IfStmt):
                branch_defined_sets: list[set[str]] = []
                for branch in stmt.branches:
                    if branch.condition:
                        self._check_expr(stmt.line, branch.condition, current)
                    branch_end = self._walk_block(branch.body, set(current))
                    branch_defined_sets.append(branch_end)
                if any(branch.condition is None for branch in stmt.branches):
                    if branch_defined_sets:
                        common = set.intersection(*branch_defined_sets)
                        current |= common
            elif isinstance(stmt, WhileStmt):
                self._check_expr(stmt.line, stmt.condition, current)
                self._walk_block(stmt.body, set(current))
            elif isinstance(stmt, ForStmt):
                self._check_expr(stmt.line, stmt.iterable, current)
                loop_declared = set(current)
                loop_declared.add(stmt.var)
                self._walk_block(stmt.body, loop_declared)
            elif isinstance(stmt, ClassDef):
                for method in stmt.methods:
                    method_declared = set(current)
                    method_declared.update(name for name, _ in method.params)
                    method_declared.add("this")
                    if any(name == "self" for name, _ in method.params):
                        method_declared.add("self")
                    self._walk_block(method.body, method_declared)
        return current

    def _check_expr(self, line: int, expr: str, declared: set[str]) -> None:
        for token in _extract_expr_identifiers(expr):
            if token.upper() in self._EXPR_KEYWORDS:
                continue
            if token in self._BUILTINS:
                continue
            if token in self.functions:
                continue
            if token in self.classes:
                continue
            if token not in declared:
                self.diagnostics.append(f"Line {line}: undefined variable `{token}`")


def _extract_expr_identifiers(expr: str) -> list[str]:
    masked: list[str] = []
    in_string: Optional[str] = None
    escaped = False
    for ch in expr:
        if escaped:
            escaped = False
            masked.append(" ")
            continue
        if ch == "\\":
            escaped = True
            masked.append(" ")
            continue
        if in_string:
            if ch == in_string:
                in_string = None
            masked.append(" ")
            continue
        if ch in ("'", '"'):
            in_string = ch
            masked.append(" ")
        else:
            masked.append(ch)
    text = "".join(masked)
    tokens: list[str] = []
    for match in re.finditer(r"\b[A-Za-z_]\w*\b", text):
        start = match.start()
        if start > 0 and text[start - 1] == ".":
            continue
        tokens.append(match.group(0))
    return tokens


_SAFE_EVAL_AST_NODES: tuple[type[ast.AST], ...] = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Subscript,
    ast.Slice,
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.Set,
    ast.IfExp,
    ast.Attribute,
    ast.And,
    ast.Or,
    ast.Not,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.In,
    ast.NotIn,
    ast.Is,
    ast.IsNot,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def _validate_safe_eval_expression(py_expr: str) -> None:
    try:
        parsed = ast.parse(py_expr, mode="eval")
    except SyntaxError as exc:
        raise UnilinguaError(f"Could not parse expression `{py_expr}`: {exc}") from exc

    for node in ast.walk(parsed):
        if not isinstance(node, _SAFE_EVAL_AST_NODES):
            raise UnilinguaError(
                f"Disallowed expression construct `{type(node).__name__}` in `{py_expr}`"
            )
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise UnilinguaError(f"Disallowed dunder attribute access in `{py_expr}`")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise UnilinguaError(f"Disallowed dunder name `{node.id}` in `{py_expr}`")


def _run_command(
    command: list[str],
    *,
    cwd: Optional[str] = None,
    timeout: Optional[int] = None,
) -> subprocess.CompletedProcess[str]:
    safe_command = [str(part) for part in command]
    limit = timeout if timeout is not None else _seconds("UNILINGUA_BUILD_TIMEOUT", 180)
    try:
        return subprocess.run(  # nosec B603 - command vectors are trusted and shell is never used
            safe_command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=limit,
            cwd=cwd,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(safe_command, 124, "", f"timed out after {limit} seconds")


def _seconds(name: str, default: int) -> int:
    value = os.environ.get(name, "")
    return int(value) if value.isdigit() and int(value) > 0 else default


def _sanitizer_flags() -> list[str]:
    """UNILINGUA_SANITIZE=1 builds C and C++ with runtime checks for undefined behaviour."""
    if not (os.environ.get("UNILINGUA_SANITIZE") or os.environ.get("BABEL_SANITIZE")):
        return []
    if os.name == "nt":  # mingw has no sanitizer runtime; trap on undefined behaviour instead
        return ["-fsanitize=undefined", "-fsanitize-undefined-trap-on-error"]
    return ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]


def _compile_native_source(commands: list[list[str]], exe: str, lang_name: str) -> bool:
    """Build with the first compiler that succeeds.

    A failed compile is a failure, full stop: an executable left over from an
    earlier program is never run in its place. Callers build in a fresh
    directory per invocation, and each attempt writes its own output file.
    """
    if (os.environ.get("UNILINGUA_SANITIZE") or os.environ.get("BABEL_SANITIZE")):
        # Generated C frees everything through its arena at exit, and C++
        # through RAII, so leak detection stays on.
        os.environ.setdefault("ASAN_OPTIONS", "detect_leaks=1")
    # Linux keeps the maths library separate, so C programs that use floor/pow need -lm.
    libs = [] if os.name == "nt" or lang_name != "C" else ["-lm"]
    diagnostics: list[str] = []
    for attempt, command in enumerate(commands):
        attempt_exe = f"{exe}.{attempt}"
        command = [attempt_exe if part == exe else part for part in command]
        command = command + _sanitizer_flags() + libs
        source_dir = str(Path(command[1]).resolve().parent) if len(command) > 1 else None
        compile_proc = _run_command(command, cwd=source_dir)
        if compile_proc.returncode == 0 and Path(attempt_exe).exists():
            shutil.move(attempt_exe, exe)
            return True
        output = compile_proc.stderr.strip() or compile_proc.stdout.strip()
        if output:
            diagnostics.append(f"{Path(command[0]).name} compilation failed:\n{output}")
        else:
            diagnostics.append(
                f"{Path(command[0]).name} failed without diagnostics (exit={compile_proc.returncode})."
            )
        Path(attempt_exe).unlink(missing_ok=True)
    for line in diagnostics:
        print(line)
    print(f"{lang_name} code was generated, but execution was skipped.")
    return False


def run_output_file_line_by_line(output_file: str, lang: str) -> int:
    """Build (in a fresh directory, so nothing stale can run) and execute.

    The build directory is removed afterwards; use -o to keep the generated
    program itself.
    """
    build_dir = Path(tempfile.mkdtemp(prefix="unilingua-build-"))
    try:
        return _run_output_file(output_file, lang, build_dir)
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)


def _run_output_file(output_file: str, lang: str, build_dir: Path) -> int:
    print(f"Running {output_file} for language: {lang}")
    source_path = Path(output_file).resolve()
    cwd = str(build_dir)
    if lang == "python" or output_file.endswith(".py"):
        cmd = [sys.executable, str(source_path)]
    elif lang == "js" or output_file.endswith(".js"):
        node = shutil.which("node")
        if not node:
            print("Node.js not found. JavaScript execution skipped.")
            return 2
        cmd = [node, str(source_path)]
    elif lang == "ts" or output_file.endswith(".ts"):
        node = shutil.which("node")
        tsc = shutil.which("tsc")
        if not node or not tsc:
            print("node/tsc not found. TypeScript execution skipped.")
            return 2
        compile_proc = _run_command(
            [tsc, str(source_path), "--strict", "--target", "ES2018", "--module", "commonjs",
             "--outDir", str(build_dir)],
            cwd=cwd,
        )
        built = build_dir / (source_path.stem + ".js")
        if compile_proc.returncode != 0 or not built.exists():
            print("TypeScript compilation failed:")
            print(compile_proc.stderr.strip() or compile_proc.stdout.strip())
            return compile_proc.returncode or 1
        cmd = [node, str(built)]
    elif lang == "java" or output_file.endswith(".java"):
        javac = shutil.which("javac")
        java = shutil.which("java")
        if not javac or not java:
            print("javac/java not found. Java execution skipped.")
            return 2
        compile_proc = _run_command(
            [javac, "-encoding", "utf-8", "-d", str(build_dir), str(source_path)], cwd=cwd
        )
        class_name = source_path.stem
        if compile_proc.returncode != 0 or not (build_dir / f"{class_name}.class").exists():
            print("Java compilation failed:")
            print(compile_proc.stderr.strip() or compile_proc.stdout.strip())
            return compile_proc.returncode or 1
        cmd = [java, "-XX:-UsePerfData", "-Dstdout.encoding=UTF-8", "-Dfile.encoding=UTF-8", "-cp", str(build_dir), class_name]
    elif lang == "rust" or output_file.endswith(".rs"):
        rustc = shutil.which("rustc") or ensure_rust()
        if not rustc:
            print("rustc not found. Rust execution skipped. Run: python tools/get_rust.py")
            return 2
        exe = str(build_dir / f"{source_path.stem}_rust.exe")
        compile_proc = _run_command([rustc, "-O", str(source_path), "-o", exe], cwd=cwd)
        if compile_proc.returncode != 0 or not Path(exe).exists():
            print("Rust compilation failed:")
            print(compile_proc.stderr.strip() or compile_proc.stdout.strip())
            return compile_proc.returncode or 1
        cmd = [exe]
    elif lang in ("c", "cpp") or output_file.endswith((".c", ".cpp")):
        is_c = lang == "c" or output_file.endswith(".c")
        exe = str(build_dir / f"{source_path.stem}_{'c' if is_c else 'cpp'}.exe")
        compile_commands = []
        # Optimized builds: generated code is checked arithmetic and helper
        # calls, which -O0 leaves un-inlined (measured ~10x slower on
        # numeric workloads). Sanitizer builds keep -O1 -g for diagnostics.
        opt = ["-O1", "-g"] if (os.environ.get("UNILINGUA_SANITIZE") or os.environ.get("BABEL_SANITIZE")) else ["-O2"]
        if is_c:
            for compiler, std in ((shutil.which("gcc"), "-std=c11"), (shutil.which("clang"), "-std=c11")):
                if compiler:
                    compile_commands.append([compiler, str(source_path), std, *opt, "-o", exe])
                    compile_commands.append([compiler, str(source_path), "-o", exe])
        else:
            for compiler in (shutil.which("g++"), shutil.which("clang++")):
                if compiler:
                    compile_commands.append([compiler, str(source_path), "-std=c++17", *opt, "-o", exe])
                    compile_commands.append([compiler, str(source_path), "-o", exe])
        if not compile_commands:
            print(f"{'gcc or clang' if is_c else 'g++ or clang++'} not found. "
                  f"{'C' if is_c else 'C++'} execution skipped.")
            return 2
        if not _compile_native_source(compile_commands, exe, "C" if is_c else "C++"):
            return 1
        cmd = [exe]
    else:
        print("Execution not implemented for this language.")
        return 2

    started = time.perf_counter()
    result = _run_command(cmd, timeout=_seconds("UNILINGUA_RUN_TIMEOUT", 60), cwd=cwd)
    elapsed = time.perf_counter() - started
    print("Output:")
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print("Error:")
        print(result.stderr.strip())
    print(f"Time: {elapsed:.4f}s\n")
    return result.returncode


def output_path_for(target_lang: TargetLang) -> str:
    if target_lang == TargetLang.PYTHON:
        return "output.py"
    if target_lang == TargetLang.JAVA:
        return "Output.java"
    return f"output.{extension_for(target_lang)}"


_USAGE = """Usage: unilingua <input.uni> <run|check|python|js|ts|java|rust|c|cpp> [flags]
       unilingua run <input.uni>
       unilingua check <input.uni> [--strict]
Flags:
  --strict               stricter diagnostics (check only)
  --full-runtime-helpers emit the full Python helper prelude (targets only)
  -o, --output PATH      write the generated program to PATH (targets only);
                         without it, generated code goes to a fresh temporary
                         build directory and nothing in your folder is touched"""


def main(argv: Optional[list[str]] = None) -> int:
    """`unilingua_interpreter.py <input.uni> <language|run|check> [flags]`.

    Returns the process exit code; the `unilingua` command (unilingua_cli.py) is the
    friendlier front door and delegates here. Argument parsing is strict:
    an unknown flag or extra argument is an error, never silently ignored.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a codepage without most of Unicode
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if len(args) < 2:
        print(_USAGE, file=sys.stderr)
        return 2

    input_file, mode = args[0], args[1].lower()
    if mode not in ("run", "check") and mode not in {t.value for t in TargetLang}:
        print(f"Error: unknown mode `{args[1]}`.\n{_USAGE}", file=sys.stderr)
        return 2

    strict = False
    full_runtime_helpers = False
    output: Optional[str] = None
    rest = args[2:]
    i = 0
    while i < len(rest):
        flag = rest[i]
        if flag == "--strict" and mode == "check" and not strict:
            strict = True
        elif flag == "--full-runtime-helpers" and mode not in ("run", "check") and not full_runtime_helpers:
            full_runtime_helpers = True
        elif flag in ("-o", "--output") and mode not in ("run", "check") and output is None:
            if i + 1 >= len(rest):
                print(f"Error: {flag} needs a path.\n{_USAGE}", file=sys.stderr)
                return 2
            output = rest[i + 1]
            i += 1
        elif flag.startswith("--output=") and mode not in ("run", "check") and output is None:
            output = flag.split("=", 1)[1]
            if not output:
                print(f"Error: --output needs a path.\n{_USAGE}", file=sys.stderr)
                return 2
        else:
            print(f"Error: unexpected argument `{flag}` for mode `{mode}`.\n{_USAGE}", file=sys.stderr)
            return 2
        i += 1

    try:
        code = Path(input_file).read_text(encoding="utf-8")

        if mode == "run":
            for line in UnilinguaInterpreter().run(code):
                print(line)
            return 0

        if mode == "check":
            diagnostics = UnilinguaInterpreter().check(code, strict=strict)
            if diagnostics:
                for diagnostic in diagnostics:
                    print(diagnostic, file=sys.stderr)
                return 1
            print("No syntax problems found.")
            return 0

        target_lang = TargetLang(mode)
        temp_dir: Optional[Path] = None
        if output is not None:
            output_file = output
        else:
            temp_dir = Path(tempfile.mkdtemp(prefix="unilingua-build-"))
            output_file = str(temp_dir / output_path_for(target_lang))
        try:
            interpreter = UnilinguaInterpreter(target_lang, emit_all_helpers=full_runtime_helpers)
            interpreter.compile(code, output_file)
            print(f"Compiled to {output_file}")
            return run_output_file_line_by_line(output_file, mode)
        finally:
            if temp_dir is not None:
                shutil.rmtree(temp_dir, ignore_errors=True)
    except (UnilinguaError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
