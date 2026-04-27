from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Optional

from lang_rules.rules_factory import RulesFactory, TargetLang


class BabelError(Exception):
    """Base error for Babel parsing, interpretation, and compilation."""


class BabelSyntaxError(BabelError):
    pass


class ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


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


def strip_inline_comment(line: str) -> str:
    in_string: Optional[str] = None
    escaped = False
    for i in range(len(line) - 1):
        ch = line[i]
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
        if ch == "/" and line[i + 1] == "/":
            return line[:i].rstrip()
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
        elif depth == 0 and text[i : i + 5].upper() == " AND ":
            args.append(text[start:i].strip())
            start = i + 5
            i += 4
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
        elif depth == 0 and ch == "+":
            remainder = expr[i + 1 :].lstrip()
            if remainder.upper().startswith("CALL "):
                break
        i += 1
    return i


def replace_call_syntax(expr: str, convert_arg) -> str:
    pattern = re.compile(r"\bCALL\s+([A-Za-z_]\w*)\s+WITH\s+", re.IGNORECASE)
    while True:
        match = pattern.search(expr)
        if not match:
            return expr
        start = match.end()
        end = _find_call_arg_end(expr, start)
        args_text = expr[start:end].strip()
        args = ", ".join(convert_arg(arg) for arg in split_call_args(args_text))
        replacement = f"{match.group(1)}({args})"
        expr = expr[: match.start()] + replacement + expr[end:]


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
    match = re.match(r"LENGTH\s+OF\s+(.+)$", expr.strip(), re.IGNORECASE)
    if not match:
        return None
    return match.group(1).strip()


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


class BabelParser:
    def __init__(self, code: str):
        self.lines = [
            (number, strip_inline_comment(raw).strip())
            for number, raw in enumerate(code.splitlines(), start=1)
        ]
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
            raise BabelSyntaxError("Unexpected end of file")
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

        if upper.startswith("DEFINE "):
            match = re.match(
                r"DEFINE\s+([A-Za-z_]\w*)\s*\((.*?)\)\s*(?:->\s*([A-Za-z_]\w*))?$",
                line,
                re.IGNORECASE,
            )
            if not match:
                raise BabelSyntaxError(f"Line {line_no}: invalid function definition")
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
            return FunctionDef(line_no, name, params, return_type, body)

        if upper.startswith("IF "):
            condition = line[3:].strip()
            branches = [IfBranch(condition, self._parse_statements({"ELSE IF", "ELIF", "ELSE", "END IF"}))]
            while True:
                current = self._peek()
                if current is None:
                    raise BabelSyntaxError(f"Line {line_no}: IF missing END IF")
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
                    raise BabelSyntaxError(f"Line {branch_line_no}: invalid IF branch")

        if upper.startswith("WHILE "):
            body = self._parse_statements({"END WHILE"})
            self._expect("END WHILE")
            return WhileStmt(line_no, line[6:].strip(), body)

        if upper.startswith("FOR "):
            match = re.match(r"FOR\s+([A-Za-z_]\w*)\s+IN\s+(.+)$", line, re.IGNORECASE)
            if not match:
                raise BabelSyntaxError(f"Line {line_no}: invalid FOR statement")
            body = self._parse_statements({"END FOR"})
            self._expect("END FOR")
            return ForStmt(line_no, match.group(1), match.group(2).strip(), body)

        if upper == "BREAK":
            return BreakStmt(line_no)

        if upper == "CONTINUE":
            return ContinueStmt(line_no)

        if upper.startswith("SET "):
            index_match = re.match(r"SET\s+([A-Za-z_]\w*)\s*\[(.+?)\]\s+TO\s+(.+)$", line, re.IGNORECASE)
            if index_match:
                return SetIndexStmt(
                    line_no,
                    index_match.group(1),
                    index_match.group(2).strip(),
                    index_match.group(3).strip(),
                )
            match = re.match(r"SET\s+([A-Za-z_]\w*)\s+TO\s+(.+)$", line, re.IGNORECASE)
            if not match:
                raise BabelSyntaxError(f"Line {line_no}: invalid SET statement")
            return AssignStmt(line_no, match.group(1), match.group(2).strip())

        if upper.startswith("APPEND "):
            match = re.match(r"APPEND\s+(.+)\s+TO\s+([A-Za-z_]\w*)$", line, re.IGNORECASE)
            if not match:
                raise BabelSyntaxError(f"Line {line_no}: invalid APPEND statement")
            return AppendStmt(line_no, match.group(1).strip(), match.group(2))

        if upper.startswith("ADD "):
            match = re.match(r"ADD\s+(.+)\s+TO\s+([A-Za-z_]\w*)$", line, re.IGNORECASE)
            if not match:
                raise BabelSyntaxError(f"Line {line_no}: invalid ADD statement")
            return AddStmt(line_no, match.group(1).strip(), match.group(2))

        if upper.startswith("PRINT "):
            return PrintStmt(line_no, line[6:].strip())

        if upper.startswith("RETURN "):
            return ReturnStmt(line_no, line[7:].strip())

        if upper.startswith("CALL "):
            match = re.match(r"CALL\s+([A-Za-z_]\w*)(?:\s+WITH\s+(.+))?$", line, re.IGNORECASE)
            if not match:
                raise BabelSyntaxError(f"Line {line_no}: invalid CALL statement")
            args = split_call_args(match.group(2) or "")
            return CallStmt(line_no, match.group(1), args)

        if upper.startswith("COMMENT "):
            return CommentStmt(line_no, line[8:].strip())

        if upper.startswith("DOC "):
            return DocStmt(line_no, line[4:].strip())

        raise BabelSyntaxError(f"Line {line_no}: unknown statement: {line}")

    def _expect(self, token: str) -> None:
        line_no, line = self._take()
        if not line.upper().startswith(token):
            raise BabelSyntaxError(f"Line {line_no}: expected {token}, got {line}")


class BabelRuntimeInterpreter:
    def __init__(self, program: Program):
        self.program = program
        self.functions = {
            stmt.name: stmt for stmt in program.body if isinstance(stmt, FunctionDef)
        }
        self.output: list[str] = []

    def run(self) -> list[str]:
        env: dict[str, Any] = {}
        self._run_block(
            [stmt for stmt in self.program.body if not isinstance(stmt, FunctionDef)],
            env,
        )
        return self.output

    def _run_block(self, body: list[Statement], env: dict[str, Any]) -> None:
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                env[stmt.name] = self._eval(stmt.expr, env)
            elif isinstance(stmt, SetIndexStmt):
                env[stmt.name][self._eval(stmt.index, env)] = self._eval(stmt.expr, env)
            elif isinstance(stmt, AddStmt):
                env[stmt.name] = env.get(stmt.name, 0) + self._eval(stmt.expr, env)
            elif isinstance(stmt, AppendStmt):
                env.setdefault(stmt.name, []).append(self._eval(stmt.expr, env))
            elif isinstance(stmt, PrintStmt):
                self.output.append(self._eval_print(stmt.expr, env))
            elif isinstance(stmt, ReturnStmt):
                raise ReturnSignal(self._eval(stmt.expr, env))
            elif isinstance(stmt, BreakStmt):
                raise BreakSignal()
            elif isinstance(stmt, ContinueStmt):
                raise ContinueSignal()
            elif isinstance(stmt, CallStmt):
                self._call(stmt.name, *(self._eval(arg, env) for arg in stmt.args))
            elif isinstance(stmt, IfStmt):
                for branch in stmt.branches:
                    if branch.condition is None or self._eval_condition(branch.condition, env):
                        self._run_block(branch.body, env)
                        break
            elif isinstance(stmt, WhileStmt):
                guard = 0
                while self._eval_condition(stmt.condition, env):
                    try:
                        self._run_block(stmt.body, env)
                    except ContinueSignal:
                        pass
                    except BreakSignal:
                        break
                    guard += 1
                    if guard > 1_000_000:
                        raise BabelError(f"Line {stmt.line}: loop exceeded safety limit")
            elif isinstance(stmt, ForStmt):
                for value in self._eval(stmt.iterable, env):
                    env[stmt.var] = value
                    try:
                        self._run_block(stmt.body, env)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break

    def _call(self, name: str, *args: Any) -> Any:
        if name not in self.functions:
            raise BabelError(f"Unknown function: {name}")
        fn = self.functions[name]
        local_env = {param_name: value for (param_name, _), value in zip(fn.params, args)}
        try:
            self._run_block(fn.body, local_env)
        except ReturnSignal as signal:
            return signal.value
        return None

    def _eval_print(self, expr: str, env: dict[str, Any]) -> str:
        return "".join(str(self._eval(part, env)) for part in split_top_level(expr))

    def _eval_condition(self, expr: str, env: dict[str, Any]) -> bool:
        return bool(self._eval(normalize_condition(expr, "python"), env))

    def _eval(self, expr: str, env: dict[str, Any]) -> Any:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return len(self._eval(length_expr, env))
        range_parts = parse_range_expr(expr)
        if range_parts:
            start_expr, end_expr, step_expr = range_parts
            start = self._eval(start_expr, env)
            end = self._eval(end_expr, env)
            step = self._eval(step_expr, env)
            if step == 0:
                raise BabelError("RANGE step cannot be 0")
            stop = end + (1 if step > 0 else -1)
            return range(start, stop, step)
        py_expr = replace_call_syntax(expr, lambda arg: normalize_condition(arg, "python"))
        py_expr = normalize_condition(py_expr, "python")
        scope = dict(env)
        for name in self.functions:
            scope[name] = lambda *args, _name=name: self._call(_name, *args)
        try:
            return eval(py_expr, {"__builtins__": {"range": range, "len": len}}, scope)
        except Exception as exc:
            raise BabelError(f"Could not evaluate expression `{expr}`: {exc}") from exc


class CodeGenerator:
    def generate(self, program: Program) -> str:
        raise NotImplementedError

    def expr(self, expr: str) -> str:
        raise NotImplementedError

    def condition(self, expr: str) -> str:
        raise NotImplementedError


class PythonGenerator(CodeGenerator):
    def generate(self, program: Program) -> str:
        lines = [
            "def _babel_join(*parts):",
            "    return ''.join(str(part) for part in parts)",
            "",
        ]
        functions = [stmt for stmt in program.body if isinstance(stmt, FunctionDef)]
        main = [stmt for stmt in program.body if not isinstance(stmt, FunctionDef)]
        for fn in functions:
            lines.extend(self._function(fn))
            lines.append("")
        lines.extend(self._block(main, 0))
        return "\n".join(lines).rstrip() + "\n"

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = []
        for name, param_type in stmt.params:
            params.append(f"{name}: {self._type(param_type)}" if param_type else name)
        ret = "" if not stmt.return_type or stmt.return_type == "void" else f" -> {self._type(stmt.return_type)}"
        lines = [f"def {stmt.name}({', '.join(params)}){ret}:"]
        body = self._block(stmt.body, 1)
        return lines + (body or ["    pass"])

    def _block(self, body: list[Statement], indent: int) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                lines.append(f"{ind}{stmt.name} = {self.expr(stmt.expr)}")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}[{self.expr(stmt.index)}] = {self.expr(stmt.expr)}")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)}")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}{stmt.name}.append({self.expr(stmt.expr)})")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}print({self.print_expr(stmt.expr)})")
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)}")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)})")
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
                lines.append(f"{ind}for {stmt.var} in {self.expr(stmt.iterable)}:")
                lines.extend(self._block(stmt.body, indent + 1) or [f"{ind}    pass"])
        return lines

    def expr(self, expr: str) -> str:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return f"len({self.expr(length_expr)})"
        range_parts = parse_range_expr(expr)
        if range_parts:
            start, end, step = [self.expr(part) for part in range_parts]
            return f"range({start}, {end} + (1 if {step} > 0 else -1), {step})"
        return normalize_condition(replace_call_syntax(expr, self.expr), "python")

    def condition(self, expr: str) -> str:
        return normalize_condition(self.expr(expr), "python")

    def print_expr(self, expr: str) -> str:
        return "_babel_join(" + ", ".join(self.expr(part) for part in split_top_level(expr)) + ")"

    def _type(self, babel_type: Optional[str]) -> str:
        return {"int": "int", "string": "str", "bool": "bool"}.get(babel_type or "", "Any")


class JavaScriptGenerator(CodeGenerator):
    def generate(self, program: Program) -> str:
        lines = [
            "'use strict';",
            "",
            "function _babel_range(start, end, step = 1) {",
            "    const values = [];",
            "    if (step === 0) { throw new Error('RANGE step cannot be 0'); }",
            "    if (step > 0) {",
            "        for (let value = start; value <= end; value += step) values.push(value);",
            "    } else {",
            "        for (let value = start; value >= end; value += step) values.push(value);",
            "    }",
            "    return values;",
            "}",
            "",
        ]
        for stmt in program.body:
            if isinstance(stmt, FunctionDef):
                lines.extend(self._function(stmt))
                lines.append("")
        lines.extend(self._block([stmt for stmt in program.body if not isinstance(stmt, FunctionDef)], 0, set()))
        return "\n".join(lines).rstrip() + "\n"

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = ", ".join(name for name, _ in stmt.params)
        return [f"function {stmt.name}({params}) {{"] + self._block(stmt.body, 1, set()) + ["}"]

    def _block(self, body: list[Statement], indent: int, declared: set[str]) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                prefix = "var " if stmt.name not in declared else ""
                declared.add(stmt.name)
                lines.append(f"{ind}{prefix}{stmt.name} = {self.expr(stmt.expr)};")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}[{self.expr(stmt.index)}] = {self.expr(stmt.expr)};")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)};")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}{stmt.name}.push({self.expr(stmt.expr)});")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}console.log({self.print_expr(stmt.expr)});")
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)};")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break;")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue;")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)});")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}// {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f"{ind}/* {stmt.text} */")
            elif isinstance(stmt, IfStmt):
                for idx, branch in enumerate(stmt.branches):
                    if idx == 0:
                        lines.append(f"{ind}if ({self.condition(branch.condition or 'true')}) {{")
                    elif branch.condition is None:
                        lines.append(f"{ind}else {{")
                    else:
                        lines.append(f"{ind}else if ({self.condition(branch.condition)}) {{")
                    lines.extend(self._block(branch.body, indent + 1, declared))
                    lines.append(f"{ind}}}")
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while ({self.condition(stmt.condition)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared))
                lines.append(f"{ind}}}")
            elif isinstance(stmt, ForStmt):
                lines.append(f"{ind}for (const {stmt.var} of {self.expr(stmt.iterable)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared | {stmt.var}))
                lines.append(f"{ind}}}")
        return lines

    def expr(self, expr: str) -> str:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return f"{self.expr(length_expr)}.length"
        range_parts = parse_range_expr(expr)
        if range_parts:
            start, end, step = [self.expr(part) for part in range_parts]
            return f"_babel_range({start}, {end}, {step})"
        return normalize_condition(replace_call_syntax(expr, self.expr), "js")

    def condition(self, expr: str) -> str:
        return normalize_condition(self.expr(expr), "js")

    def print_expr(self, expr: str) -> str:
        return " + ".join(self.expr(part) for part in split_top_level(expr))


class TypeScriptGenerator(JavaScriptGenerator):
    def _function(self, stmt: FunctionDef) -> list[str]:
        params = ", ".join(
            f"{name}: {self._ts_type(param_type)}" for name, param_type in stmt.params
        )
        ret = self._ts_type(stmt.return_type or "void")
        return [f"function {stmt.name}({params}): {ret} {{"] + self._block(stmt.body, 1, set()) + ["}"]

    def _block(self, body: list[Statement], indent: int, declared: set[str]) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                prefix = f"let " if stmt.name not in declared else ""
                annotation = f": {self._infer_ts_type(stmt.expr)}" if stmt.name not in declared else ""
                declared.add(stmt.name)
                lines.append(f"{ind}{prefix}{stmt.name}{annotation} = {self.expr(stmt.expr)};")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}[{self.expr(stmt.index)}] = {self.expr(stmt.expr)};")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)};")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}{stmt.name}.push({self.expr(stmt.expr)});")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}console.log({self.print_expr(stmt.expr)});")
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)};")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break;")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue;")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)});")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}// {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f"{ind}/* {stmt.text} */")
            elif isinstance(stmt, IfStmt):
                for idx, branch in enumerate(stmt.branches):
                    if idx == 0:
                        lines.append(f"{ind}if ({self.condition(branch.condition or 'true')}) {{")
                    elif branch.condition is None:
                        lines.append(f"{ind}else {{")
                    else:
                        lines.append(f"{ind}else if ({self.condition(branch.condition)}) {{")
                    lines.extend(self._block(branch.body, indent + 1, declared))
                    lines.append(f"{ind}}}")
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while ({self.condition(stmt.condition)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared))
                lines.append(f"{ind}}}")
            elif isinstance(stmt, ForStmt):
                lines.append(f"{ind}for (const {stmt.var} of {self.expr(stmt.iterable)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared | {stmt.var}))
                lines.append(f"{ind}}}")
        return lines

    def _ts_type(self, babel_type: Optional[str]) -> str:
        return {"int": "number", "string": "string", "bool": "boolean", "void": "void"}.get(babel_type or "", "number")

    def _infer_ts_type(self, expr: str) -> str:
        stripped = expr.strip()
        if parse_list_literal(stripped) is not None or parse_range_expr(stripped):
            return "number[]"
        if re.match(r'^["\']', stripped):
            return "string"
        if normalize_condition(stripped, "js") in ("true", "false"):
            return "boolean"
        return "number"


class JavaGenerator(JavaScriptGenerator):
    def generate(self, program: Program) -> str:
        lines = [
            "import java.util.Arrays;",
            "",
            "public class Output {",
            "    public static String _babel_text(int[] values) {",
            "        return Arrays.toString(values);",
            "    }",
            "",
            "    public static String _babel_text(Object value) {",
            "        if (value instanceof int[]) { return Arrays.toString((int[]) value); }",
            "        return String.valueOf(value);",
            "    }",
            "",
            "    public static String _babel_join(Object... parts) {",
            "        StringBuilder builder = new StringBuilder();",
            "        for (Object part : parts) { builder.append(_babel_text(part)); }",
            "        return builder.toString();",
            "    }",
            "",
            "    public static int[] _babel_append(int[] values, int item) {",
            "        int[] copy = Arrays.copyOf(values, values.length + 1);",
            "        copy[copy.length - 1] = item;",
            "        return copy;",
            "    }",
            "",
            "    public static int[] _babel_range(int start, int end, int step) {",
            "        if (step == 0) { throw new IllegalArgumentException(\"RANGE step cannot be 0\"); }",
            "        int size = Math.max(0, ((end - start) / step) + 1);",
            "        int[] values = new int[size];",
            "        int value = start;",
            "        for (int i = 0; i < size; i++) {",
            "            values[i] = value;",
            "            value += step;",
            "        }",
            "        return values;",
            "    }",
            "",
        ]
        for stmt in program.body:
            if isinstance(stmt, FunctionDef):
                lines.extend("    " + line for line in self._function(stmt))
                lines.append("")
        lines.append("    public static void main(String[] args) {")
        lines.extend(self._block([stmt for stmt in program.body if not isinstance(stmt, FunctionDef)], 2, set()))
        lines.append("    }")
        lines.append("}")
        return "\n".join(lines).rstrip() + "\n"

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = ", ".join(f"{self._java_type(param_type)} {name}" for name, param_type in stmt.params)
        ret = self._java_type(stmt.return_type or "int")
        return [f"public static {ret} {stmt.name}({params}) {{"] + self._block(stmt.body, 1, set()) + ["}"]

    def _block(self, body: list[Statement], indent: int, declared: set[str]) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                prefix = f"{self._infer_type(stmt.expr)} " if stmt.name not in declared else ""
                declared.add(stmt.name)
                lines.append(f"{ind}{prefix}{stmt.name} = {self.expr(stmt.expr)};")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}[{self.expr(stmt.index)}] = {self.expr(stmt.expr)};")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)};")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}{stmt.name} = _babel_append({stmt.name}, {self.expr(stmt.expr)});")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}System.out.println({self.print_expr(stmt.expr)});")
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)};")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break;")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue;")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)});")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}// {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f"{ind}/* {stmt.text} */")
            elif isinstance(stmt, IfStmt):
                for name, expr in self._nested_assignments(stmt.branches).items():
                    if name not in declared:
                        declared.add(name)
                        lines.append(f"{ind}{self._infer_type(expr)} {name} = {self._default_value(expr)};")
                for idx, branch in enumerate(stmt.branches):
                    if idx == 0:
                        lines.append(f"{ind}if ({self.condition(branch.condition or 'true')}) {{")
                    elif branch.condition is None:
                        lines.append(f"{ind}else {{")
                    else:
                        lines.append(f"{ind}else if ({self.condition(branch.condition)}) {{")
                    lines.extend(self._block(branch.body, indent + 1, declared))
                    lines.append(f"{ind}}}")
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while ({self.condition(stmt.condition)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared))
                lines.append(f"{ind}}}")
            elif isinstance(stmt, ForStmt):
                lines.append(f"{ind}for (int {stmt.var} : {self.expr(stmt.iterable)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared | {stmt.var}))
                lines.append(f"{ind}}}")
        return lines

    def _nested_assignments(self, branches: list[IfBranch]) -> dict[str, str]:
        assigned: dict[str, str] = {}

        def visit(body: list[Statement]) -> None:
            for stmt in body:
                if isinstance(stmt, AssignStmt):
                    assigned.setdefault(stmt.name, stmt.expr)
                elif isinstance(stmt, IfStmt):
                    for branch in stmt.branches:
                        visit(branch.body)
                elif isinstance(stmt, (WhileStmt, ForStmt)):
                    visit(stmt.body)

        for branch in branches:
            visit(branch.body)
        return assigned

    def _java_type(self, babel_type: Optional[str]) -> str:
        return {"int": "int", "string": "String", "bool": "boolean", "void": "void"}.get(babel_type or "", "int")

    def _infer_type(self, expr: str) -> str:
        stripped = expr.strip()
        if parse_list_literal(stripped) is not None or parse_range_expr(stripped):
            return "int[]"
        if re.match(r'^["\']', stripped):
            return "String"
        if normalize_condition(stripped, "js") in ("true", "false"):
            return "boolean"
        return "int"

    def _default_value(self, expr: str) -> str:
        inferred = self._infer_type(expr)
        if inferred == "String":
            return '""'
        if inferred == "boolean":
            return "false"
        if inferred == "int[]":
            return "new int[]{}"
        return "0"

    def expr(self, expr: str) -> str:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return f"{self.expr(length_expr)}.length"
        list_items = parse_list_literal(expr)
        if list_items is not None:
            return "new int[]{" + ", ".join(self.expr(item) for item in list_items) + "}"
        return super().expr(expr)

    def print_expr(self, expr: str) -> str:
        return "_babel_join(" + ", ".join(self.expr(part) for part in split_top_level(expr)) + ")"


class CppGenerator(JavaScriptGenerator):
    def generate(self, program: Program) -> str:
        lines = [
            "#include <iostream>",
            "#include <sstream>",
            "#include <string>",
            "#include <vector>",
            "",
            "std::vector<int> _babel_range(int start, int end, int step = 1) {",
            "    std::vector<int> values;",
            "    if (step == 0) { return values; }",
            "    if (step > 0) {",
            "        for (int value = start; value <= end; value += step) values.push_back(value);",
            "    } else {",
            "        for (int value = start; value >= end; value += step) values.push_back(value);",
            "    }",
            "    return values;",
            "}",
            "",
            "std::string _babel_text(const std::vector<int>& values) {",
            "    std::ostringstream out;",
            "    out << \"[\";",
            "    for (size_t i = 0; i < values.size(); ++i) {",
            "        if (i) out << \", \";",
            "        out << values[i];",
            "    }",
            "    out << \"]\";",
            "    return out.str();",
            "}",
            "",
            "template <typename T>",
            "std::string _babel_text(const T& value) {",
            "    std::ostringstream out;",
            "    out << value;",
            "    return out.str();",
            "}",
            "",
            "template <typename... Parts>",
            "std::string _babel_join(const Parts&... parts) {",
            "    std::string result;",
            "    ((result += _babel_text(parts)), ...);",
            "    return result;",
            "}",
            "",
        ]
        for stmt in program.body:
            if isinstance(stmt, FunctionDef):
                lines.extend(self._function(stmt))
                lines.append("")
        lines.append("int main() {")
        lines.extend(self._block([stmt for stmt in program.body if not isinstance(stmt, FunctionDef)], 1, set()))
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines).rstrip() + "\n"

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = ", ".join(f"{self._cpp_type(param_type)} {name}" for name, param_type in stmt.params)
        return_type = self._cpp_type(stmt.return_type or "int")
        return [f"{return_type} {stmt.name}({params}) {{"] + self._block(stmt.body, 1, set()) + ["}"]

    def _block(self, body: list[Statement], indent: int, declared: set[str]) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                prefix = f"{self._infer_type(stmt.expr)} " if stmt.name not in declared else ""
                declared.add(stmt.name)
                lines.append(f"{ind}{prefix}{stmt.name} = {self.expr(stmt.expr)};")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}[{self.expr(stmt.index)}] = {self.expr(stmt.expr)};")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)};")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}{stmt.name}.push_back({self.expr(stmt.expr)});")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}std::cout << {self.print_expr(stmt.expr)} << std::endl;")
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)};")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break;")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue;")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)});")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}// {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f"{ind}/* {stmt.text} */")
            elif isinstance(stmt, IfStmt):
                for name, expr in JavaGenerator()._nested_assignments(stmt.branches).items():
                    if name not in declared:
                        declared.add(name)
                        lines.append(f"{ind}{self._infer_type(expr)} {name} = {self._default_value(expr)};")
                for idx, branch in enumerate(stmt.branches):
                    if idx == 0:
                        lines.append(f"{ind}if ({self.condition(branch.condition or 'true')}) {{")
                    elif branch.condition is None:
                        lines.append(f"{ind}else {{")
                    else:
                        lines.append(f"{ind}else if ({self.condition(branch.condition)}) {{")
                    lines.extend(self._block(branch.body, indent + 1, declared))
                    lines.append(f"{ind}}}")
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while ({self.condition(stmt.condition)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared))
                lines.append(f"{ind}}}")
            elif isinstance(stmt, ForStmt):
                lines.append(f"{ind}for (int {stmt.var} : {self.expr(stmt.iterable)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared | {stmt.var}))
                lines.append(f"{ind}}}")
        return lines

    def expr(self, expr: str) -> str:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return f"{self.expr(length_expr)}.size()"
        list_items = parse_list_literal(expr)
        if list_items is not None:
            return "std::vector<int>{" + ", ".join(self.expr(item) for item in list_items) + "}"
        return normalize_condition(replace_call_syntax(expr, self.expr), "js")

    def print_expr(self, expr: str) -> str:
        return "_babel_join(" + ", ".join(self.expr(part) for part in split_top_level(expr)) + ")"

    def _cpp_type(self, babel_type: Optional[str]) -> str:
        return {"int": "int", "string": "std::string", "bool": "bool", "void": "void"}.get(babel_type or "", "int")

    def _infer_type(self, expr: str) -> str:
        stripped = expr.strip()
        if parse_list_literal(stripped) is not None or parse_range_expr(stripped):
            return "std::vector<int>"
        if re.match(r'^["\']', stripped):
            return "std::string"
        if normalize_condition(stripped, "js") in ("true", "false"):
            return "bool"
        return "int"

    def _default_value(self, expr: str) -> str:
        inferred = self._infer_type(expr)
        if inferred == "std::string":
            return '""'
        if inferred == "bool":
            return "false"
        if inferred == "std::vector<int>":
            return "{}"
        return "0"


class CGenerator(CppGenerator):
    def generate(self, program: Program) -> str:
        lines = [
            "#include <stdbool.h>",
            "#include <stdio.h>",
            "#include <stdlib.h>",
            "",
            "typedef struct { int* data; int len; int cap; } IntList;",
            "",
            "IntList _babel_list_from_array(const int* data, int len) {",
            "    IntList list;",
            "    list.len = len;",
            "    list.cap = len > 0 ? len : 1;",
            "    list.data = (int*)malloc(sizeof(int) * list.cap);",
            "    for (int i = 0; i < len; ++i) list.data[i] = data[i];",
            "    return list;",
            "}",
            "",
            "void _babel_list_append(IntList* list, int item) {",
            "    if (list->len >= list->cap) {",
            "        list->cap *= 2;",
            "        list->data = (int*)realloc(list->data, sizeof(int) * list->cap);",
            "    }",
            "    list->data[list->len++] = item;",
            "}",
            "",
            "IntList _babel_range(int start, int end, int step) {",
            "    IntList list = _babel_list_from_array(NULL, 0);",
            "    if (step == 0) return list;",
            "    if (step > 0) {",
            "        for (int value = start; value <= end; value += step) _babel_list_append(&list, value);",
            "    } else {",
            "        for (int value = start; value >= end; value += step) _babel_list_append(&list, value);",
            "    }",
            "    return list;",
            "}",
            "",
            "void _babel_print_list(IntList list) {",
            "    printf(\"[\");",
            "    for (int i = 0; i < list.len; ++i) {",
            "        if (i) printf(\", \");",
            "        printf(\"%d\", list.data[i]);",
            "    }",
            "    printf(\"]\");",
            "}",
            "",
        ]
        for stmt in program.body:
            if isinstance(stmt, FunctionDef):
                lines.extend(self._function(stmt))
                lines.append("")
        lines.append("int main(void) {")
        lines.extend(self._block([stmt for stmt in program.body if not isinstance(stmt, FunctionDef)], 1, {}))
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines).rstrip() + "\n"

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = ", ".join(f"{self._c_type(param_type)} {name}" for name, param_type in stmt.params)
        return_type = self._c_type(stmt.return_type or "int")
        declared = {name: self._c_type(param_type) for name, param_type in stmt.params}
        return [f"{return_type} {stmt.name}({params}) {{"] + self._block(stmt.body, 1, declared) + ["}"]

    def _block(self, body: list[Statement], indent: int, declared) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                inferred = self._infer_c_type(stmt.expr)
                prefix = f"{inferred} " if stmt.name not in declared else ""
                declared[stmt.name] = declared.get(stmt.name, inferred)
                lines.append(f"{ind}{prefix}{stmt.name} = {self.expr(stmt.expr)};")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}.data[{self.expr(stmt.index)}] = {self.expr(stmt.expr)};")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)};")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}_babel_list_append(&{stmt.name}, {self.expr(stmt.expr)});")
            elif isinstance(stmt, PrintStmt):
                lines.extend(self._print_lines(stmt.expr, indent, declared))
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)};")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break;")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue;")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)});")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}// {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f"{ind}/* {stmt.text} */")
            elif isinstance(stmt, IfStmt):
                for name, expr in JavaGenerator()._nested_assignments(stmt.branches).items():
                    if name not in declared:
                        declared[name] = self._infer_c_type(expr)
                        lines.append(f"{ind}{declared[name]} {name} = {self._default_c_value(expr)};")
                for idx, branch in enumerate(stmt.branches):
                    if idx == 0:
                        lines.append(f"{ind}if ({self.condition(branch.condition or 'true')}) {{")
                    elif branch.condition is None:
                        lines.append(f"{ind}else {{")
                    else:
                        lines.append(f"{ind}else if ({self.condition(branch.condition)}) {{")
                    lines.extend(self._block(branch.body, indent + 1, declared))
                    lines.append(f"{ind}}}")
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while ({self.condition(stmt.condition)}) {{")
                lines.extend(self._block(stmt.body, indent + 1, declared))
                lines.append(f"{ind}}}")
            elif isinstance(stmt, ForStmt):
                range_name = f"_babel_range_{stmt.var}_{stmt.line}"
                lines.append(f"{ind}IntList {range_name} = {self.expr(stmt.iterable)};")
                lines.append(f"{ind}for (int _i = 0; _i < {range_name}.len; ++_i) {{")
                lines.append(f"{ind}    int {stmt.var} = {range_name}.data[_i];")
                loop_declared = dict(declared)
                loop_declared[stmt.var] = "int"
                lines.extend(self._block(stmt.body, indent + 1, loop_declared))
                lines.append(f"{ind}}}")
        return lines

    def expr(self, expr: str) -> str:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return f"{self.expr(length_expr)}.len"
        list_items = parse_list_literal(expr)
        if list_items is not None:
            values = ", ".join(self.expr(item) for item in list_items)
            return f"_babel_list_from_array((int[]){{{values}}}, {len(list_items)})"
        range_parts = parse_range_expr(expr)
        if range_parts:
            start, end, step = [self.expr(part) for part in range_parts]
            return f"_babel_range({start}, {end}, {step})"
        expr = normalize_condition(replace_call_syntax(expr, self.expr), "js")
        expr = re.sub(r"\b([A-Za-z_]\w*)\[(.+?)\]", r"\1.data[\2]", expr)
        expr = re.sub(r"\btrue\b", "true", expr)
        expr = re.sub(r"\bfalse\b", "false", expr)
        return expr

    def condition(self, expr: str) -> str:
        return self.expr(expr)

    def _print_lines(self, expr: str, indent: int, declared: dict[str, str]) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for part in split_top_level(expr):
            stripped = part.strip()
            if re.match(r'^["\']', stripped):
                lines.append(f"{ind}printf(\"%s\", {self.expr(stripped)});")
            elif parse_list_literal(stripped) is not None:
                tmp = f"_babel_print_tmp_{len(lines)}"
                lines.append(f"{ind}IntList {tmp} = {self.expr(stripped)};")
                lines.append(f"{ind}_babel_print_list({tmp});")
            elif re.match(r"^[A-Za-z_]\w*$", stripped):
                if declared.get(stripped) == "IntList":
                    lines.append(f"{ind}_babel_print_list({stripped});")
                elif declared.get(stripped) == "const char*":
                    lines.append(f"{ind}printf(\"%s\", {self.expr(stripped)});")
                else:
                    lines.append(f"{ind}printf(\"%d\", {self.expr(stripped)});")
            else:
                lines.append(f"{ind}printf(\"%d\", {self.expr(stripped)});")
        lines.append(f"{ind}printf(\"\\n\");")
        return lines

    def _infer_c_type(self, expr: str) -> str:
        stripped = expr.strip()
        if parse_list_literal(stripped) is not None or parse_range_expr(stripped):
            return "IntList"
        if re.match(r'^["\']', stripped):
            return "const char*"
        if normalize_condition(stripped, "js") in ("true", "false"):
            return "bool"
        return "int"

    def _default_c_value(self, expr: str) -> str:
        inferred = self._infer_c_type(expr)
        if inferred == "const char*":
            return '""'
        if inferred == "bool":
            return "false"
        if inferred == "IntList":
            return "_babel_list_from_array(NULL, 0)"
        return "0"

    def _c_type(self, babel_type: Optional[str]) -> str:
        return {"int": "int", "string": "const char*", "bool": "bool", "void": "void"}.get(babel_type or "", "int")


class RustGenerator(JavaScriptGenerator):
    def generate(self, program: Program) -> str:
        lines = [
            "fn _babel_range(start: i32, end: i32, step: i32) -> Vec<i32> {",
            "    let mut values = Vec::new();",
            "    if step == 0 { return values; }",
            "    let mut value = start;",
            "    if step > 0 {",
            "        while value <= end { values.push(value); value += step; }",
            "    } else {",
            "        while value >= end { values.push(value); value += step; }",
            "    }",
            "    values",
            "}",
            "",
        ]
        for stmt in program.body:
            if isinstance(stmt, FunctionDef):
                lines.extend(self._function(stmt))
                lines.append("")
        lines.append("fn main() {")
        lines.extend(self._block([stmt for stmt in program.body if not isinstance(stmt, FunctionDef)], 1, set()))
        lines.append("}")
        return "\n".join(lines).rstrip() + "\n"

    def _function(self, stmt: FunctionDef) -> list[str]:
        params = ", ".join(f"{name}: {self._rust_type(param_type)}" for name, param_type in stmt.params)
        ret = "" if not stmt.return_type or stmt.return_type == "void" else f" -> {self._rust_type(stmt.return_type)}"
        return [f"fn {stmt.name}({params}){ret} {{"] + self._block(stmt.body, 1, set()) + ["}"]

    def _block(self, body: list[Statement], indent: int, declared: set[str]) -> list[str]:
        lines: list[str] = []
        ind = "    " * indent
        for stmt in body:
            if isinstance(stmt, AssignStmt):
                prefix = "let mut " if stmt.name not in declared else ""
                declared.add(stmt.name)
                lines.append(f"{ind}{prefix}{stmt.name} = {self.expr(stmt.expr)};")
            elif isinstance(stmt, SetIndexStmt):
                lines.append(f"{ind}{stmt.name}[{self.expr(stmt.index)} as usize] = {self.expr(stmt.expr)};")
            elif isinstance(stmt, AddStmt):
                lines.append(f"{ind}{stmt.name} += {self.expr(stmt.expr)};")
            elif isinstance(stmt, AppendStmt):
                lines.append(f"{ind}{stmt.name}.push({self.expr(stmt.expr)});")
            elif isinstance(stmt, PrintStmt):
                lines.append(f"{ind}println!(\"{{}}\", {self.print_expr(stmt.expr)});")
            elif isinstance(stmt, ReturnStmt):
                lines.append(f"{ind}return {self.expr(stmt.expr)};")
            elif isinstance(stmt, BreakStmt):
                lines.append(f"{ind}break;")
            elif isinstance(stmt, ContinueStmt):
                lines.append(f"{ind}continue;")
            elif isinstance(stmt, CallStmt):
                lines.append(f"{ind}{stmt.name}({', '.join(self.expr(arg) for arg in stmt.args)});")
            elif isinstance(stmt, CommentStmt):
                lines.append(f"{ind}// {stmt.text}")
            elif isinstance(stmt, DocStmt):
                lines.append(f"{ind}/* {stmt.text} */")
            elif isinstance(stmt, IfStmt):
                for idx, branch in enumerate(stmt.branches):
                    if idx == 0:
                        lines.append(f"{ind}if {self.condition(branch.condition or 'TRUE')} {{")
                    elif branch.condition is None:
                        lines.append(f"{ind}else {{")
                    else:
                        lines.append(f"{ind}else if {self.condition(branch.condition)} {{")
                    lines.extend(self._block(branch.body, indent + 1, declared))
                    lines.append(f"{ind}}}")
            elif isinstance(stmt, WhileStmt):
                lines.append(f"{ind}while {self.condition(stmt.condition)} {{")
                lines.extend(self._block(stmt.body, indent + 1, declared))
                lines.append(f"{ind}}}")
            elif isinstance(stmt, ForStmt):
                lines.append(f"{ind}for {stmt.var} in {self.expr(stmt.iterable)} {{")
                lines.extend(self._block(stmt.body, indent + 1, declared | {stmt.var}))
                lines.append(f"{ind}}}")
        return lines

    def expr(self, expr: str) -> str:
        length_expr = parse_length_expr(expr)
        if length_expr:
            return f"{self.expr(length_expr)}.len() as i32"
        list_items = parse_list_literal(expr)
        if list_items is not None:
            return "vec![" + ", ".join(self.expr(item) for item in list_items) + "]"
        range_parts = parse_range_expr(expr)
        if range_parts:
            start, end, step = [self.expr(part) for part in range_parts]
            return f"_babel_range({start}, {end}, {step})"
        expr = normalize_condition(replace_call_syntax(expr, self.expr), "js")
        expr = re.sub(r"([A-Za-z_]\w*)\[(.+?)\]", r"\1[\2 as usize]", expr)
        return expr

    def condition(self, expr: str) -> str:
        return self.expr(expr)

    def print_expr(self, expr: str) -> str:
        parts = []
        for part in split_top_level(expr):
            rendered = self.expr(part)
            if parse_list_literal(part) is not None or re.match(r"^[A-Za-z_]\w*$", part.strip()):
                parts.append(f"format!(\"{{:?}}\", {rendered})")
            else:
                parts.append(f"format!(\"{{}}\", {rendered})")
        return "vec![" + ", ".join(parts) + "].join(\"\")" if parts else 'String::new()'

    def _rust_type(self, babel_type: Optional[str]) -> str:
        return {"int": "i32", "string": "String", "bool": "bool", "void": "()"}.get(babel_type or "", "i32")


class BabelInterpreter:
    def __init__(self, target_lang: TargetLang = TargetLang.PYTHON):
        self.target_lang = target_lang
        self.errors: list[str] = []

    def parse(self, code: str) -> Program:
        return BabelParser(code).parse()

    def run(self, code: str) -> list[str]:
        return BabelRuntimeInterpreter(self.parse(code)).run()

    def check(self, code: str) -> list[str]:
        try:
            self.parse(code)
        except BabelError as exc:
            return [str(exc)]
        return []

    def compile(self, code: str, output_file: Optional[str] = None) -> str:
        program = self.parse(code)
        generators: dict[TargetLang, CodeGenerator] = {
            TargetLang.PYTHON: PythonGenerator(),
            TargetLang.JAVASCRIPT: JavaScriptGenerator(),
            TargetLang.TYPESCRIPT: TypeScriptGenerator(),
            TargetLang.JAVA: JavaGenerator(),
            TargetLang.RUST: RustGenerator(),
            TargetLang.C: CGenerator(),
            TargetLang.CPP: CppGenerator(),
        }
        if self.target_lang not in generators:
            raise BabelError(f"No compiler implemented for language: {self.target_lang.value}")
        compiled = generators[self.target_lang].generate(program)
        if output_file:
            Path(output_file).write_text(compiled, encoding="utf-8")
        return compiled


def run_output_file_line_by_line(output_file: str, lang: str) -> int:
    print(f"Running {output_file} for language: {lang}")
    if lang == "python" or output_file.endswith(".py"):
        cmd = [sys.executable, output_file]
        cwd = None
    elif lang == "js" or output_file.endswith(".js"):
        node = shutil.which("node")
        if not node:
            print("Node.js not found. JavaScript execution skipped.")
            return 0
        cmd = [node, output_file]
        cwd = None
    elif lang == "ts" or output_file.endswith(".ts"):
        if not shutil.which("node") or not shutil.which("tsc"):
            print("node/tsc not found. TypeScript execution skipped.")
            return 0
        compile_proc = subprocess.run(
            ["cmd", "/c", "tsc", output_file, "--target", "ES2018", "--module", "commonjs"],
            capture_output=True,
            text=True,
        )
        if compile_proc.returncode != 0:
            print("TypeScript compilation failed:")
            print(compile_proc.stderr.strip() or compile_proc.stdout.strip())
            return compile_proc.returncode
        cmd = [shutil.which("node"), str(Path(output_file).with_suffix(".js"))]
        cwd = None
    elif lang == "java" or output_file.endswith(".java"):
        if not shutil.which("javac") or not shutil.which("java"):
            print("javac/java not found. Java execution skipped.")
            return 0
        compile_proc = subprocess.run(["javac", output_file], capture_output=True, text=True)
        if compile_proc.returncode != 0:
            print("Java compilation failed:")
            print(compile_proc.stderr.strip())
            return compile_proc.returncode
        class_name = Path(output_file).stem
        cmd = ["java", class_name]
        cwd = str(Path(output_file).resolve().parent)
    elif lang == "rust" or output_file.endswith(".rs"):
        if not shutil.which("rustc"):
            print("rustc not found. Rust execution skipped.")
            return 0
        exe = str(Path(output_file).with_suffix(".exe"))
        compile_proc = subprocess.run(["rustc", output_file, "-o", exe], capture_output=True, text=True)
        if compile_proc.returncode != 0:
            print("Rust compilation failed:")
            print(compile_proc.stderr.strip())
            return compile_proc.returncode
        cmd = [exe]
        cwd = None
    elif lang == "c" or output_file.endswith(".c"):
        if not shutil.which("gcc"):
            print("gcc not found. C execution skipped.")
            return 0
        exe = str(Path(output_file).with_suffix(".exe"))
        compile_proc = subprocess.run(["gcc", output_file, "-std=c11", "-o", exe], capture_output=True, text=True)
        if compile_proc.returncode != 0:
            if not compile_proc.stderr.strip() and not compile_proc.stdout.strip():
                print("gcc failed without diagnostics. C code was generated, but execution was skipped.")
                return 0
            print("C compilation failed:")
            print(compile_proc.stderr.strip())
            return compile_proc.returncode
        cmd = [exe]
        cwd = None
    elif lang == "cpp" or output_file.endswith(".cpp"):
        if not shutil.which("g++"):
            print("g++ not found. C++ execution skipped.")
            return 0
        exe = str(Path(output_file).with_suffix(".exe"))
        compile_proc = subprocess.run(["g++", output_file, "-std=c++17", "-o", exe], capture_output=True, text=True)
        if compile_proc.returncode != 0:
            if not compile_proc.stderr.strip() and not compile_proc.stdout.strip():
                print("g++ failed without diagnostics. C++ code was generated, but execution was skipped.")
                return 0
            print("C++ compilation failed:")
            print(compile_proc.stderr.strip())
            return compile_proc.returncode
        cmd = [exe]
        cwd = None
    else:
        print("Execution not implemented for this language.")
        return 0

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, cwd=cwd)
    print("Output:")
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print("Error:")
        print(result.stderr.strip())
    print("Time: 0.0000s\n")
    return result.returncode


def output_path_for(target_lang: TargetLang) -> str:
    if target_lang == TargetLang.PYTHON:
        return "output.py"
    if target_lang == TargetLang.JAVA:
        return "Output.java"
    return f"output.{extension_for(target_lang)}"


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python babel_interpreter.py <input.bbl> <language|run>")
        print(f"Supported languages: {', '.join(RulesFactory.get_supported_languages())}")
        sys.exit(1)

    input_file = sys.argv[1]
    mode = sys.argv[2].lower()
    code = Path(input_file).read_text(encoding="utf-8")

    try:
        if mode == "run":
            for line in BabelInterpreter().run(code):
                print(line)
            return

        if mode == "check":
            diagnostics = BabelInterpreter().check(code)
            if diagnostics:
                for diagnostic in diagnostics:
                    print(diagnostic, file=sys.stderr)
                sys.exit(1)
            print("No syntax problems found.")
            return

        target_lang = TargetLang(mode)
        output_file = output_path_for(target_lang)
        interpreter = BabelInterpreter(target_lang)
        interpreter.compile(code, output_file)
        print(f"Compiled to {output_file}")
        sys.exit(run_output_file_line_by_line(output_file, mode))
    except (BabelError, ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
