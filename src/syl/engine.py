#!/usr/bin/env python3
"""SYL reference interpreter, .bezeme translator, and local web server."""

from __future__ import annotations

import argparse
import ast
import html
import json
import logging
import operator
import os
import re
import secrets
import sys
import threading
import webbrowser
import base64
import binascii
from http.cookies import SimpleCookie
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import parse_qs, unquote, urlsplit

from .ambar import AmbarError, SylAmbarMotoru, sanitize_html
from .auth import SessionStore, hash_password, verify_password
from .security import SylGuvenlikKalkani
from .sylsir import SylsirMotoru, SylsirError
from .syldamga import generate_syldamga_qr_png, SyldamgaError, validate_web_link


LOG = logging.getLogger("syl")
SYL_VERSION = "2.655"
__version__ = SYL_VERSION
MAX_SOURCE_BYTES = 64 * 1024
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_OUTPUT_BYTES = 64 * 1024
MAX_LOOP_ITEMS = 10_000
MAX_CALL_DEPTH = 100
MAX_PUBLIC_DEMO_USERS = 100

STYLE_PROPERTIES = {
    "arkaplan": "background",
    "yazi-rengi": "color",
    "genislik": "width",
    "yukseklik": "height",
    "kose-yuvarla": "border-radius",
    "golge": "box-shadow",
    "canlandir": "animation",
    "kenarlik": "border",
    "bosluk": "gap",
    "ic-bosluk": "padding",
    "dis-bosluk": "margin",
    "yazi-tipi": "font-family",
    "yazi-boyutu": "font-size",
    "yazi-kalinligi": "font-weight",
    "hizala": "text-align",
    "opaklik": "opacity",
    "konum": "position",
    "katman": "z-index",
    "izgara-sablonu": "grid-template-columns",
    "gecis": "transition",
    "donustur": "transform",
}


class SylError(Exception):
    """A source-level SYL error with a useful diagnostic."""


@dataclass
class Statement:
    kind: str
    value: Any
    line: int
    body: list[Statement] = field(default_factory=list)
    alternative: list[Statement] = field(default_factory=list)


@dataclass
class UserFunction:
    name: str
    parameters: list[str]
    body: list[Statement]


class _ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


def _strip_comment(line: str) -> str:
    quote: str | None = None
    escaped = False
    for index, character in enumerate(line):
        if escaped:
            escaped = False
            continue
        if character == "\\" and quote:
            escaped = True
        elif quote:
            if character == quote:
                quote = None
        elif character in {"'", '"'}:
            quote = character
        elif character == "#":
            return line[:index]
    return line


class Parser:
    def __init__(self, source: str):
        self.lines: list[tuple[str, int]] = []
        for line_number, raw in enumerate(source.splitlines(), start=1):
            if "\t" in raw[: len(raw) - len(raw.lstrip())]:
                raise SylError(f"Line {line_number}: tabs are not allowed")
            cleaned = _strip_comment(raw).rstrip()
            if not cleaned.strip():
                continue
            self.lines.append((cleaned.strip(), line_number))
        self.index = 0

    def parse(self) -> list[Statement]:
        statements, _ = self._parse_block(None)
        return statements

    def _parse_block(self, opening_line: int | None) -> tuple[list[Statement], bool]:
        statements: list[Statement] = []
        while self.index < len(self.lines):
            text, line = self.lines[self.index]
            upper = text.upper()
            if upper in {"BITIR", "END"}:
                self.index += 1
                if opening_line is None:
                    raise SylError(f"Line {line}: unexpected {text}")
                return statements, True
            if re.fullmatch(r"(?:ELSE|DEGILSE)\s+(?:BEGIN|BASLA)", text, re.I):
                raise SylError(f"Line {line}: ELSE has no matching IF block")
            self.index += 1
            if upper.startswith(("IF ", "EGER ")):
                condition = self._block_condition(text, line)
                body = self._read_child_block(line)
                alternative: list[Statement] = []
                if self.index < len(self.lines):
                    next_text, _ = self.lines[self.index]
                    if re.fullmatch(r"(?:ELSE|DEGILSE)\s+(?:BEGIN|BASLA)", next_text, re.I):
                        self.index += 1
                        alternative = self._read_child_block(line)
                statements.append(Statement("if", condition, line, body, alternative))
            elif upper.startswith(("LOOP ", "DONGU ")):
                match = re.fullmatch(
                    r"(?:LOOP|DONGU)\s+([A-Za-z_]\w*)\s+(?:IN|ICIN)\s+(.+?)\s+(?:BEGIN|BASLA)",
                    text,
                    re.I,
                )
                if not match:
                    raise SylError(f"Line {line}: expected LOOP name IN expression BEGIN")
                body = self._read_child_block(line)
                statements.append(Statement("loop", (match.group(1), match.group(2)), line, body))
            elif upper.startswith(("FUNC ", "FONKSIYON ")):
                match = re.fullmatch(
                    r"(?:FUNC|FONKSIYON)\s+([A-Za-z_]\w*)\s*\((.*?)\)\s+(?:BEGIN|BASLA)",
                    text,
                    re.I,
                )
                if not match:
                    raise SylError(f"Line {line}: expected FUNC name(parameters) BEGIN")
                parameters = [item.strip() for item in match.group(2).split(",") if item.strip()]
                if any(not re.fullmatch(r"[A-Za-z_]\w*", item) for item in parameters):
                    raise SylError(f"Line {line}: invalid function parameter")
                if len(set(parameters)) != len(parameters):
                    raise SylError(f"Line {line}: duplicate function parameter")
                body = self._read_child_block(line)
                statements.append(Statement("function", (match.group(1), parameters), line, body))
            else:
                statements.append(self._parse_simple_statement(text, line))
        if opening_line is not None:
            raise SylError(f"Line {opening_line}: block was not closed with BITIR/END")
        return statements, False

    def _read_child_block(self, parent_line: int) -> list[Statement]:
        if self.index >= len(self.lines):
            raise SylError(f"Line {parent_line}: expected a block ending with BITIR/END")
        body, _ = self._parse_block(parent_line)
        if not body:
            raise SylError(f"Line {parent_line}: block cannot be empty")
        return body

    @staticmethod
    def _parse_simple_statement(text: str, line: int) -> Statement:
        if not text.endswith(";"):
            raise SylError(f"Line {line}: simple statements must end with ';'")
        statement = text[:-1].strip()
        if not statement:
            raise SylError(f"Line {line}: empty statement")
        db_open = re.fullmatch(r"(?:AMBAR_AC|OPEN_DB)\s+(.+)", statement, re.I)
        if db_open:
            return Statement("db_open", db_open.group(1), line)
        db_insert = re.fullmatch(
            r"(?:AMBARA_AT|DB_INSERT)\s+((?:\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'))\s+(\{.*\})",
            statement,
            re.I,
        )
        if db_insert:
            return Statement("db_insert", (db_insert.group(1), db_insert.group(2)), line)
        db_find = re.fullmatch(
            r"(?:AMBARDAN_BUL|DB_FIND)\s+([A-Za-z_]\w*)\s*=\s*"
            r"((?:\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'))"
            r"(?:\s+(?:FILTRE|WHERE)\s+(\{.*\}))?",
            statement,
            re.I,
        )
        if db_find:
            return Statement(
                "db_find",
                (db_find.group(1), db_find.group(2), db_find.group(3)),
                line,
            )
        db_delete = re.fullmatch(
            r"(?:AMBAR_SIL|DB_DELETE)\s+"
            r"((?:\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'))\s+"
            r"((?:\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'))\s+(.+)",
            statement,
            re.I,
        )
        if db_delete:
            return Statement(
                "db_delete",
                (db_delete.group(1), db_delete.group(2), db_delete.group(3)),
                line,
            )
        db_update = re.fullmatch(
            r"(?:AMBARA_GUNCELLE|DB_UPDATE)\s+"
            r"((?:\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'))\s+"
            r"(\{.*\})\s+(\{.*\})",
            statement,
            re.I,
        )
        if db_update:
            return Statement("db_update", db_update.groups(), line)
        assignment = re.fullmatch(
            r"(?:(?:LET|TANIMLA)\s+)?([A-Za-z_]\w*)\s*<-\s*(.+)",
            statement,
            re.I,
        )
        if assignment:
            return Statement("assign", (assignment.group(1), assignment.group(2)), line)
        if re.match(r"^(?:LET|TANIMLA)\b", statement, re.I):
            raise SylError(f"Line {line}: use '<-' for variable assignment")
        if re.match(r"^(?:PRINT|YAZDIR)\s+", statement, re.I):
            expression = statement.split(None, 1)[1]
            return Statement("print", expression, line)
        returned = re.fullmatch(r"(?:RETURN|GERI_DON)(?:\s+(.+))?", statement, re.I)
        if returned:
            return Statement("return", returned.group(1) or "None", line)
        return Statement("expression", statement, line)

    @staticmethod
    def _block_condition(text: str, line: int) -> str:
        match = re.fullmatch(r"(?:IF|EGER)\s+(.+?)\s+(?:BEGIN|BASLA)", text, re.I)
        if not match:
            raise SylError(f"Line {line}: expected IF expression BEGIN")
        return match.group(1)


class Runtime:
    def __init__(
        self,
        root: str | Path | None = None,
        *,
        max_steps: int = 20_000,
        max_loop_items: int = MAX_LOOP_ITEMS,
        max_output_bytes: int = MAX_OUTPUT_BYTES,
    ):
        self.root = Path(root or Path.cwd()).resolve()
        self.ambar_root = Path(os.environ.get("SYL_AMBAR_DIR", self.root)).resolve()
        self.max_steps = max_steps
        self.max_loop_items = max_loop_items
        self.max_output_bytes = max_output_bytes
        self.steps = 0
        self.call_depth = 0
        self.output: list[str] = []
        self.output_bytes = 0
        self.routes: dict[str, Path] = {}
        self.module_hooks: dict[str, Callable[..., Any] | None] = {}
        self.ambar: SylAmbarMotoru | None = None
        self.sessions = SessionStore()
        self._ambar_file: str | None = None
        self._ambar_encrypt_hook: Callable[[bytes], bytes] | None = None
        self._ambar_decrypt_hook: Callable[[bytes], bytes] | None = None
        self.public_demo = False
        self.demo_reset_seconds = 0
        self.demo_reset_error: str | None = None
        self.demo_lock = threading.RLock()
        self.api_key: str | None = None
        self.variables: dict[str, Any] = {
            "title": f"SYL v{SYL_VERSION}",
            "author": "Mustafa SOYLU",
            "version": f"v{SYL_VERSION}",
        }
        self._builtins: dict[str, Callable[..., Any]] = {
            "print": self._print,
            "yazdir": self._print,
            "range": self._range,
            "len": len,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "abs": abs,
            "min": min,
            "max": max,
            "round": round,
            "sayfa": self._route,
            "route": self._route,
            "sunucu_baslat": self._start_server,
            "start_server": self._start_server,
            "bezeme_yukle": self._load_style,
            "load_style": self._load_style,
            "modul_bagla": self._register_hook_from_syl,
        }

    def register_module_hook(self, name: str, callback: Callable[..., Any]) -> None:
        if not name.strip():
            raise ValueError("Module hook name cannot be empty")
        if not callable(callback):
            raise TypeError("Module hook must be callable")
        self.module_hooks[name.upper()] = callback

    def call_module_hook(self, name: str, *args: Any, **kwargs: Any) -> Any:
        hook = self.module_hooks.get(name.upper())
        if hook is None:
            raise SylError(f"Module hook {name!r} is not registered")
        return hook(*args, **kwargs)

    def register_ambar_crypto_hooks(
        self,
        encrypt: Callable[[bytes], bytes],
        decrypt: Callable[[bytes], bytes],
    ) -> None:
        if not callable(encrypt) or not callable(decrypt):
            raise TypeError("SYLSIR encryption and decryption hooks must be callable")
        self._ambar_encrypt_hook = encrypt
        self._ambar_decrypt_hook = decrypt
        if self.ambar is not None:
            self.ambar.set_encryption_hooks(encrypt, decrypt)

    def open_ambar(self, file_name: str) -> SylAmbarMotoru:
        try:
            self.ambar = SylAmbarMotoru(
                file_name,
                self.ambar_root,
                encrypt_hook=self._ambar_encrypt_hook,
                decrypt_hook=self._ambar_decrypt_hook,
            )
        except AmbarError as error:
            raise SylError(str(error)) from error
        self._ambar_file = os.path.basename(file_name)
        return self.ambar

    def reset_demo_data(self) -> int:
        with self.demo_lock:
            if self.ambar is None:
                self.open_ambar("syl_data.ambar")
            if self.ambar is None:
                raise SylError("Could not open the SYLAMBAR demo store")
            removed = self.ambar.clear()
            self.sessions.clear()
            self.demo_reset_error = None
            return removed

    def run_source(self, source: str) -> str:
        if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
            raise SylError("Source exceeds the 64 KiB limit")
        statements = Parser(source).parse()
        self._execute(statements, self.variables)
        return "".join(self.output)

    def evaluate_template(self, source: str) -> str:
        def substitute(match: re.Match[str]) -> str:
            expression = match.group(1).strip()
            if not expression:
                return ""
            value = self._evaluate(expression, self.variables)
            return html.escape(str(value), quote=True)

        return re.sub(r"\{\{\s*(.*?)\s*\}\}", substitute, source, flags=re.DOTALL)

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > self.max_steps:
            raise SylError(f"Execution limit exceeded ({self.max_steps} steps)")

    def _execute(self, statements: Iterable[Statement], environment: dict[str, Any]) -> None:
        for statement in statements:
            self._tick()
            try:
                if statement.kind == "assign":
                    name, expression = statement.value
                    environment[name] = self._evaluate(expression, environment)
                elif statement.kind == "print":
                    self._evaluate(f"print({statement.value})", environment)
                elif statement.kind == "expression":
                    self._evaluate(statement.value, environment)
                elif statement.kind == "if":
                    branch = statement.body if self._evaluate(statement.value, environment) else statement.alternative
                    self._execute(branch, environment)
                elif statement.kind == "loop":
                    name, expression = statement.value
                    iterable = self._evaluate(expression, environment)
                    try:
                        iterator = iter(iterable)
                    except TypeError as error:
                        raise SylError("LOOP expression must be iterable") from error
                    for index, value in enumerate(iterator):
                        if index >= self.max_loop_items:
                            raise SylError(f"Loop limit exceeded ({self.max_loop_items} items)")
                        environment[name] = value
                        self._execute(statement.body, environment)
                elif statement.kind == "function":
                    name, parameters = statement.value
                    environment[name] = UserFunction(name, parameters, statement.body)
                elif statement.kind == "db_open":
                    file_name = self._evaluate(statement.value, environment)
                    if not isinstance(file_name, str):
                        raise SylError("AMBAR_AC expects a filename string")
                    self.open_ambar(file_name)
                elif statement.kind == "db_insert":
                    self._require_ambar().insert(
                        self._evaluate(statement.value[0], environment),
                        self._evaluate(statement.value[1], environment),
                    )
                elif statement.kind == "db_find":
                    name, table_expression, filter_expression = statement.value
                    filters = (
                        self._evaluate(filter_expression, environment)
                        if filter_expression
                        else None
                    )
                    environment[name] = self._require_ambar().find(
                        self._evaluate(table_expression, environment),
                        filters,
                    )
                elif statement.kind == "db_delete":
                    table_expression, field_expression, value_expression = statement.value
                    environment["_syl_deleted"] = self._require_ambar().delete(
                        self._evaluate(table_expression, environment),
                        {
                            self._evaluate(field_expression, environment):
                            self._evaluate(value_expression, environment)
                        },
                    )
                elif statement.kind == "db_update":
                    table_expression, filter_expression, changes_expression = statement.value
                    environment["_syl_updated"] = self._require_ambar().update(
                        self._evaluate(table_expression, environment),
                        self._evaluate(filter_expression, environment),
                        self._evaluate(changes_expression, environment),
                    )
                elif statement.kind == "return":
                    if self.call_depth == 0:
                        raise SylError("RETURN can only be used inside a function")
                    raise _ReturnSignal(self._evaluate(statement.value, environment))
                else:
                    raise SylError(f"Line {statement.line}: unsupported statement")
            except SylError as error:
                if str(error).startswith("Line "):
                    raise
                raise SylError(f"Line {statement.line}: {error}") from error
            except (ArithmeticError, TypeError, ValueError, NameError, IndexError, KeyError) as error:
                raise SylError(f"Line {statement.line}: {error}") from error

    def _evaluate(self, expression: str, environment: dict[str, Any]) -> Any:
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as error:
            raise SylError(f"invalid expression: {error.msg}") from error
        if sum(1 for _ in ast.walk(tree)) > 256:
            raise SylError("Expression is too complex")
        return self._eval_node(tree.body, environment)

    def _eval_node(self, node: ast.AST, environment: dict[str, Any]) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float, bool, type(None))):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in environment:
                return environment[node.id]
            builtin = self._builtins.get(node.id.lower())
            if builtin is not None:
                return builtin
            raise SylError(f"unknown name {node.id!r}")
        if isinstance(node, (ast.List, ast.Tuple)):
            values = [self._eval_node(item, environment) for item in node.elts]
            return values if isinstance(node, ast.List) else tuple(values)
        if isinstance(node, ast.Dict):
            return {
                self._eval_node(key, environment): self._eval_node(value, environment)
                for key, value in zip(node.keys, node.values)
                if key is not None
            }
        if isinstance(node, ast.BinOp):
            operations: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
                ast.FloorDiv: operator.floordiv,
                ast.Mod: operator.mod,
                ast.Pow: operator.pow,
            }
            function = operations.get(type(node.op))
            if function is None:
                raise SylError("operator is not supported")
            left = self._eval_node(node.left, environment)
            right = self._eval_node(node.right, environment)
            if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and abs(right) > 100:
                raise SylError("exponent is outside the safe limit")
            if (
                isinstance(node.op, ast.Add)
                and isinstance(left, (str, list, tuple))
                and isinstance(right, type(left))
                and len(left) + len(right) > self.max_output_bytes
            ):
                raise SylError("Expression result is too large")
            if isinstance(node.op, ast.Mult):
                sequence = left if isinstance(left, (str, list, tuple)) else right
                count = right if sequence is left else left
                if isinstance(sequence, (str, list, tuple)) and isinstance(count, int):
                    if len(sequence) * max(0, count) > self.max_output_bytes:
                        raise SylError("Expression result is too large")
            result = function(left, right)
            if isinstance(result, (str, list, tuple)) and len(result) > self.max_output_bytes:
                raise SylError("Expression result is too large")
            return result
        if isinstance(node, ast.UnaryOp):
            operations: dict[type[ast.unaryop], Callable[[Any], Any]] = {
                ast.UAdd: operator.pos,
                ast.USub: operator.neg,
                ast.Not: operator.not_,
            }
            function = operations.get(type(node.op))
            if function is None:
                raise SylError("unary operator is not supported")
            return function(self._eval_node(node.operand, environment))
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                result: Any = True
                for value in node.values:
                    result = self._eval_node(value, environment)
                    if not result:
                        return result
                return result
            if isinstance(node.op, ast.Or):
                result = False
                for value in node.values:
                    result = self._eval_node(value, environment)
                    if result:
                        return result
                return result
        if isinstance(node, ast.Compare):
            comparisons: dict[type[ast.cmpop], Callable[[Any, Any], bool]] = {
                ast.Eq: operator.eq,
                ast.NotEq: operator.ne,
                ast.Lt: operator.lt,
                ast.LtE: operator.le,
                ast.Gt: operator.gt,
                ast.GtE: operator.ge,
                ast.In: lambda left, right: left in right,
                ast.NotIn: lambda left, right: left not in right,
            }
            left = self._eval_node(node.left, environment)
            for operation, comparator in zip(node.ops, node.comparators):
                function = comparisons.get(type(operation))
                if function is None:
                    raise SylError("comparison is not supported")
                right = self._eval_node(comparator, environment)
                if not function(left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.Subscript):
            value = self._eval_node(node.value, environment)
            index = self._eval_node(node.slice, environment)
            return value[index]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = self._eval_node(node.func, environment)
            if node.keywords:
                if function not in {self._start_server}:
                    raise SylError("keyword arguments are supported only by START_SERVER")
                arguments = [self._eval_node(arg, environment) for arg in node.args]
                keywords = {item.arg: self._eval_node(item.value, environment) for item in node.keywords}
                return function(*arguments, **keywords)
            arguments = [self._eval_node(argument, environment) for argument in node.args]
            if isinstance(function, UserFunction):
                return self._call_user_function(function, arguments, environment)
            if callable(function) and function in self._builtins.values():
                return function(*arguments)
            raise SylError(f"{node.func.id!r} is not callable")
        raise SylError(f"unsupported expression: {type(node).__name__}")

    def _call_user_function(
        self, function: UserFunction, arguments: list[Any], environment: dict[str, Any]
    ) -> Any:
        if len(arguments) != len(function.parameters):
            raise SylError(
                f"{function.name} expects {len(function.parameters)} argument(s), got {len(arguments)}"
            )
        self.call_depth += 1
        if self.call_depth > MAX_CALL_DEPTH:
            self.call_depth -= 1
            raise SylError(f"Function call depth exceeded ({MAX_CALL_DEPTH})")
        local = dict(environment)
        local.update(zip(function.parameters, arguments))
        try:
            try:
                self._execute(function.body, local)
            except _ReturnSignal as signal:
                return signal.value
            return None
        finally:
            self.call_depth -= 1

    def _print(self, *values: Any) -> None:
        text = " ".join(str(value) for value in values) + "\n"
        size = len(text.encode("utf-8"))
        if self.output_bytes + size > self.max_output_bytes:
            raise SylError(f"Output limit exceeded ({self.max_output_bytes} bytes)")
        self.output.append(text)
        self.output_bytes += size

    def _range(self, *args: int) -> range:
        result = range(*args)
        if len(result) > self.max_loop_items:
            raise SylError(f"range exceeds the {self.max_loop_items}-item limit")
        return result

    def _register_hook_from_syl(self, name: str) -> None:
        key = str(name).strip().upper()
        if not key:
            raise SylError("module hook name cannot be empty")
        self.module_hooks.setdefault(key, None)

    def _require_ambar(self) -> SylAmbarMotoru:
        if self.ambar is None:
            raise SylError("Open an ambar database first with AMBAR_AC")
        return self.ambar

    def _route(self, path: str, file_name: str) -> None:
        route = str(path)
        if not route.startswith("/") or "?" in route or "#" in route or ".." in route:
            raise SylError("route path must be an absolute URL path without traversal")
        target = self._resolve_file(str(file_name))
        self.routes[route] = target

    def _load_style(self, file_name: str) -> str:
        name = Path(str(file_name)).name
        if not name.endswith(".bezeme") or name != str(file_name):
            raise SylError("LOAD_STYLE expects a .bezeme file in the project directory")
        return f'<link rel="stylesheet" href="/{html.escape(name, quote=True)}">'

    def _start_server(
        self,
        port: int = 8080,
        host: str = "127.0.0.1",
        open_browser: bool = False,
        api_key: str | None = None,
    ) -> None:
        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise SylError("port must be an integer between 1 and 65535")
        run_server(self, host, port, open_browser, api_key)

    def _resolve_file(self, file_name: str) -> Path:
        target = (self.root / file_name).resolve()
        try:
            target.relative_to(self.root)
        except ValueError as error:
            raise SylError("file path must remain inside the project directory") from error
        if not target.is_file():
            raise SylError(f"file not found: {file_name}")
        return target


def compile_bezeme(source: str) -> str:
    """Translate Turkish style-property names and return compact CSS."""
    without_comments = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)

    def translate(match: re.Match[str]) -> str:
        prefix, property_name, colon = match.groups()
        css_name = STYLE_PROPERTIES.get(property_name.lower(), property_name)
        return f"{prefix}{css_name}{colon}"

    translated = re.sub(
        r"([;{]\s*)([A-Za-z_][A-Za-z0-9_-]*)(\s*:)",
        translate,
        without_comments,
    )
    compact = re.sub(r"\s+", " ", translated).strip()
    compact = re.sub(r"\s*([{};:,])\s*", r"\1", compact)
    return compact


def _write_response(
    handler: BaseHTTPRequestHandler,
    status: int,
    body: bytes,
    content_type: str,
    *,
    cors: bool = False,
    extra_headers: dict[str, str] | None = None,
) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
    handler.send_header("Permissions-Policy", "camera=(self), geolocation=(), microphone=(self)")
    handler.send_header("Cache-Control", "no-store")
    for name, value in (extra_headers or {}).items():
        handler.send_header(name, value)
    if cors:
        handler.send_header("Access-Control-Allow-Origin", "*")
        handler.send_header("Access-Control-Allow-Headers", "Content-Type, SYL-ANAHTAR, X-SYL-CSRF")
        handler.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
    handler.end_headers()
    handler.wfile.write(body)


def _demo_reset_worker(runtime: Runtime, stop_event: threading.Event) -> None:
    while not stop_event.wait(runtime.demo_reset_seconds):
        try:
            removed = runtime.reset_demo_data()
            LOG.info("Public demo reset completed; removed %d records", removed)
        except (AmbarError, OSError, SylError) as error:
            runtime.demo_reset_error = str(error)
            LOG.error("Public demo reset failed: %s", error)


class SylWebSunucusu:
    def __init__(
        self,
        runtime: Runtime,
        host: str,
        port: int,
        api_key: str,
    ):
        self.runtime = runtime
        self.host = host
        self.port = port
        self.api_key = api_key
        self.guard = SylGuvenlikKalkani()

    def serve_forever(self, open_browser: bool = False) -> None:
        server = ThreadingHTTPServer(
            (self.host, self.port),
            _make_handler(self.runtime, self.api_key, self.guard),
        )
        server.daemon_threads = True
        reset_stop = threading.Event()
        reset_worker = None
        if self.runtime.demo_reset_seconds:
            reset_worker = threading.Thread(
                target=_demo_reset_worker,
                args=(self.runtime, reset_stop),
                name="syl-demo-reset",
                daemon=True,
            )
            reset_worker.start()
        display_host = self.host if self.host not in {"0.0.0.0", "::"} else "127.0.0.1"
        address = f"http://{display_host}:{self.port}/"
        print(f"SYL server running at {address} (Ctrl+C to stop)", flush=True)
        if open_browser:
            threading.Timer(0.5, webbrowser.open, args=(address,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping SYL server.", flush=True)
        finally:
            reset_stop.set()
            if reset_worker is not None:
                reset_worker.join(timeout=2)
            server.server_close()


def _make_handler(
    runtime: Runtime,
    api_key: str,
    guard: SylGuvenlikKalkani,
) -> type[BaseHTTPRequestHandler]:
    class SylRequestHandler(BaseHTTPRequestHandler):
        server_version = f"SYL/{SYL_VERSION}"
        sys_version = ""
        auth_guard = SylGuvenlikKalkani(requests_per_second=4)

        def do_GET(self) -> None:
            requested_path = unquote(urlsplit(self.path).path)
            if requested_path == "/api/cms/static-export":
                try:
                    session = runtime.sessions.get(self._read_cookie("syl_session"))
                    user = self._authenticated_user(session)
                    if user is None or str(user.get("rol")) not in {"editor", "admin"}:
                        self._json_api_response(403, {"error": "Editor or admin role required"})
                        return
                    if runtime.ambar is None:
                        runtime.open_ambar("syl_data.ambar")
                    ambar = runtime.ambar
                    if ambar is None:
                        raise SylError("Could not open SYLAMBAR store")
                    published = [
                        record for record in ambar.find("cms_icerikler")
                        if record.get("durum") == "yayında"
                    ]
                    pages = {}
                    for record in published:
                        title = html.escape(str(record.get("baslik", "")), quote=True)
                        body = html.escape(str(record.get("govde", ""))).replace("\n", "<br>")
                        pages[f"/{record.get('slug', '')}"] = (
                            "<!doctype html><html lang=\"tr\"><meta charset=\"utf-8\">"
                            f"<title>{title}</title><main><h1>{title}</h1><p>{body}</p></main></html>"
                        )
                    self._audit(user, "statik_disa_aktarim", "cms")
                    body = json.dumps(pages, ensure_ascii=False).encode("utf-8")
                    _write_response(
                        self,
                        200,
                        body,
                        "application/json; charset=utf-8",
                        extra_headers={"Content-Disposition": "attachment; filename=syl-static-pages.json"},
                    )
                except (SylError, AmbarError) as error:
                    self._json_api_response(400, {"error": str(error)})
                return
            if requested_path == "/api/cms/backup":
                try:
                    if not guard.allow_request(self.client_address[0], now=None):
                        self._json_api_response(429, {"error": "Rate limit exceeded"})
                        return
                    session = runtime.sessions.get(self._read_cookie("syl_session"))
                    user = self._authenticated_user(session)
                    if user is None or user.get("rol") != "admin":
                        self._json_api_response(403, {"error": "Admin role required"})
                        return
                    if runtime.ambar is None:
                        runtime.open_ambar("syl_data.ambar")
                    ambar = runtime.ambar
                    if ambar is None:
                        raise SylError("Could not open SYLAMBAR store")
                    with ambar.lock:
                        body = json.dumps(ambar._tables, ensure_ascii=False, sort_keys=True).encode("utf-8")
                    self._audit(user, "yedekleme", "cms")
                    _write_response(
                        self,
                        200,
                        body,
                        "application/json; charset=utf-8",
                        extra_headers={"Content-Disposition": "attachment; filename=syl-cms-backup.json"},
                    )
                except (SylError, AmbarError) as error:
                    self._json_api_response(400, {"error": str(error)})
                return
            if requested_path.startswith("/d/"):
                seal_id = requested_path[3:].strip("/")
                try:
                    if runtime.ambar is None:
                        runtime.open_ambar("syl_data.ambar")
                    records = runtime.ambar.find("syldamga_kayitlar", {"id": seal_id}) if runtime.ambar else []
                    if not records:
                        self.send_error(404, "SYLDAMGA seal not found")
                        return
                    target = validate_web_link(str(records[0].get("target", "")))
                    self.send_response(302)
                    self.send_header("Location", target)
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                except (SylError, SyldamgaError) as error:
                    self.send_error(404, str(error))
                return
            if requested_path == "/api/syldamga/qr":
                if not guard.allow_request(self.client_address[0]):
                    self._json_api_response(429, {"error": "Rate limit exceeded"})
                    return
                query = parse_qs(urlsplit(self.path).query)
                text = query.get("url", query.get("text", [""]))[0]
                try:
                    if "url" in query:
                        text = validate_web_link(text)
                    body = generate_syldamga_qr_png(text)
                    _write_response(
                        self,
                        200,
                        body,
                        "image/png",
                    )
                except (SyldamgaError, ValueError) as error:
                    self._json_api_response(400, {"error": str(error)})
                return
            if requested_path == "/manifest.json":
                manifest = {
                    "name": "SYL · Bozok2027",
                    "short_name": "SYL",
                    "start_url": "/",
                    "display": "standalone",
                    "scope": "/",
                    "background_color": "#0b0e16",
                    "theme_color": "#0b0e16",
                    "description": "SYL bilingual language and web runtime demo",
                    "icons": [
                        {
                            "src": "/syl-icon.svg",
                            "sizes": "192x192",
                            "type": "image/svg+xml",
                            "purpose": "any maskable",
                        }
                    ],
                }
                body = json.dumps(manifest, ensure_ascii=False).encode("utf-8")
                _write_response(
                    self,
                    200,
                    body,
                    "application/manifest+json; charset=utf-8",
                )
                return
            if requested_path == "/__health":
                status = 503 if runtime.demo_reset_error else 200
                message = (
                    f"SYL v{SYL_VERSION} demo reset error\n"
                    if runtime.demo_reset_error
                    else f"SYL v{SYL_VERSION} ready\n"
                )
                _write_response(
                    self,
                    status,
                    message.encode("utf-8"),
                    "text/plain; charset=utf-8",
                )
                return
            target = runtime.routes.get(requested_path)
            if target is None:
                relative = requested_path.lstrip("/") or ""
                if any(part.startswith(".") for part in Path(relative).parts):
                    self.send_error(404)
                    return
                try:
                    target = runtime._resolve_file(relative)
                except SylError:
                    self.send_error(404)
                    return
            try:
                if target.stat().st_size > MAX_FILE_BYTES:
                    self.send_error(413, "File exceeds the 2 MiB limit")
                    return
                content = target.read_bytes()
                if target.suffix == ".syl":
                    rendered = runtime.evaluate_template(content.decode("utf-8"))
                    body = rendered.encode("utf-8")
                    content_type = "text/html; charset=utf-8"
                elif target.suffix == ".bezeme":
                    body = compile_bezeme(content.decode("utf-8")).encode("utf-8")
                    content_type = "text/css; charset=utf-8"
                else:
                    body = content
                    content_type = _content_type(target)
                _write_response(self, 200, body, content_type)
            except (OSError, UnicodeDecodeError, SylError) as error:
                LOG.warning("Unable to serve %s: %s", target.name, error)
                self.send_error(500, "Unable to render this resource")

        def do_OPTIONS(self) -> None:
            if urlsplit(self.path).path in {"/api/ambar", "/api/cms", "/api/auth"}:
                _write_response(
                    self,
                    204,
                    b"",
                    "application/json; charset=utf-8",
                    cors=True,
                )
                return
            self.send_error(404)

        def do_POST(self) -> None:
            requested_path = urlsplit(self.path).path
            if requested_path == "/api/syldamga/register":
                if not guard.allow_request(self.client_address[0]):
                    self._json_api_response(429, {"error": "Rate limit exceeded"})
                    return
                try:
                    payload = self._read_json_body()
                    target = validate_web_link(str(payload.get("target", "")).strip())
                    style = str(payload.get("style", "kilim")).strip().lower()
                    glyph = str(payload.get("glyph", "gokturk")).strip().lower()
                    fingerprint = str(payload.get("fingerprint", "")).strip().lower()
                    image = str(payload.get("image", "")).strip()
                    text = str(payload.get("text", "")).strip()
                    if len(text) > 4000:
                        raise ValueError("Text must be at most 4000 characters")
                    if image:
                        if not re.fullmatch(r"data:image/(?:jpeg|png);base64,[A-Za-z0-9+/=]+", image):
                            raise ValueError("Image must be a JPEG or PNG data URL")
                        if len(image) > 50 * 1024:
                            raise ValueError("Image thumbnail exceeds 50 KiB")
                    if style not in {"kilim", "gokturk", "oran"}:
                        raise ValueError("Invalid visual style")
                    if glyph not in {"gokturk", "kilim", "rune"}:
                        raise ValueError("Invalid glyph style")
                    if not re.fullmatch(r"[01]{64}", fingerprint):
                        raise ValueError("Fingerprint must be a 64-bit binary hash")
                    with runtime.demo_lock:
                        if runtime.ambar is None:
                            runtime.open_ambar("syl_data.ambar")
                        if runtime.ambar is None:
                            raise SylError("Could not open SYLDAMGA store")
                        seal_id = "SYL-" + secrets.token_hex(8).upper()
                        record = runtime.ambar.insert("syldamga_kayitlar", {
                            "id": seal_id,
                            "target": target,
                            "style": style,
                            "glyph": glyph,
                            "fingerprint": fingerprint,
                            "image": image,
                            "text": text,
                        })
                    share_url = f"/d/{seal_id}"
                    self._json_api_response(201, {
                        "id": seal_id,
                        "share_url": share_url,
                        "target": target,
                        "record": record,
                    })
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError, AmbarError, SylError, SyldamgaError) as error:
                    self._json_api_response(400, {"error": str(error)})
                except OSError as error:
                    LOG.warning("SYLDAMGA registration failed: %s", error)
                    self._json_api_response(500, {"error": "SYLDAMGA registration failed"})
                return
            if requested_path == "/api/syldamga/resolve":
                if not guard.allow_request(self.client_address[0]):
                    self._json_api_response(429, {"error": "Rate limit exceeded"})
                    return
                try:
                    payload = self._read_json_body()
                    fingerprint = str(payload.get("fingerprint", "")).strip().lower()
                    if not re.fullmatch(r"[01]{64}", fingerprint):
                        raise ValueError("Fingerprint must be a 64-bit binary hash")
                    if runtime.ambar is None:
                        runtime.open_ambar("syl_data.ambar")
                    records = runtime.ambar.find("syldamga_kayitlar") if runtime.ambar else []

                    def distance(left: str, right: str) -> int:
                        return sum(a != b for a, b in zip(left, right))

                    matches = [
                        (distance(fingerprint, str(record.get("fingerprint", ""))), record)
                        for record in records
                        if re.fullmatch(r"[01]{64}", str(record.get("fingerprint", "")))
                    ]
                    if not matches:
                        self._json_api_response(404, {"error": "No SYLDAMGA seal found"})
                        return
                    best_distance, record = min(matches, key=lambda item: item[0])
                    if best_distance > 18:
                        self._json_api_response(404, {
                            "error": "No matching SYLDAMGA seal",
                            "distance": best_distance,
                        })
                        return
                    target = validate_web_link(str(record["target"]))
                    self._json_api_response(200, {
                        "id": record["id"],
                        "target": target,
                        "share_url": f"/d/{record['id']}",
                        "distance": best_distance,
                    })
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError, AmbarError, SylError, SyldamgaError) as error:
                    self._json_api_response(400, {"error": str(error)})
                return
            if urlsplit(self.path).path == "/api/auth":
                self._handle_auth_api()
                return
            if urlsplit(self.path).path == "/api/sylsir":
                self._handle_sylsir_api(api_key)
                return
            if urlsplit(self.path).path == "/api/ambar":
                self._handle_ambar_api()
                return
            if urlsplit(self.path).path != "/__run":
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.send_error(400, "Invalid Content-Length")
                return
            if length < 0 or length > MAX_SOURCE_BYTES:
                self.send_error(413, "Request exceeds the 64 KiB limit")
                return
            source = self.rfile.read(length).decode("utf-8", errors="replace")
            playground = Runtime(
                root=runtime.root,
                max_steps=5_000,
                max_loop_items=1_000,
                max_output_bytes=16 * 1024,
            )
            try:
                result = playground.run_source(source)
                response = {"output": result, "error": None}
                status = 200
            except SylError as error:
                response = {"output": "", "error": str(error)}
                status = 400
            body = json.dumps(response, ensure_ascii=False).encode("utf-8")
            _write_response(self, status, body, "application/json; charset=utf-8")

        def _read_cookie(self, name: str) -> str | None:
            cookies = SimpleCookie()
            cookies.load(self.headers.get("Cookie", ""))
            cookie = cookies.get(name)
            return cookie.value if cookie else None

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 64 * 1024:
                raise ValueError("Request must be 1–64 KiB")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            return payload

        def _authenticated_user(self, session: Any) -> dict[str, Any] | None:
            if session is None or runtime.ambar is None:
                return None
            matches = runtime.ambar.find("kullanicilar", {"_id": session.user_id})
            return matches[0] if matches else None

        def _session_cookie(self, token: str, max_age: int) -> str:
            secure = (
                "; Secure"
                if runtime.public_demo
                or os.environ.get("SYL_COOKIE_SECURE", "").strip().lower() in {"1", "true", "yes"}
                else ""
            )
            return (
                f"syl_session={token}; HttpOnly; SameSite=Strict; "
                f"Path=/; Max-Age={max_age}{secure}"
            )

        def _require_cms_user(self, minimum_role: str = "kullanici") -> tuple[Any, dict[str, Any]]:
            session = runtime.sessions.get(self._read_cookie("syl_session"))
            if session is None:
                raise ValueError("CMS authentication required")
            csrf = self.headers.get("X-SYL-CSRF")
            if not runtime.sessions.verify_csrf(session, csrf):
                raise ValueError("Invalid or missing CSRF token")
            user = self._authenticated_user(session)
            if user is None:
                raise ValueError("Current user no longer exists")
            role_levels = {"kullanici": 1, "editor": 2, "admin": 3}
            if role_levels.get(str(user.get("rol")), 0) < role_levels[minimum_role]:
                raise ValueError("Insufficient CMS role")
            return session, user

        def _audit(self, user: dict[str, Any], action: str, target: str, details: dict[str, Any] | None = None) -> None:
            if runtime.ambar is None:
                return
            runtime.ambar.insert("cms_denetim", {
                "kullanici_id": user["_id"],
                "eposta": user["eposta"],
                "eylem": action,
                "hedef": target,
                "detay": details or {},
            })

        def _handle_auth_api(self) -> None:
            with runtime.demo_lock:
                self._handle_auth_api_locked()

        def _handle_auth_api_locked(self) -> None:
            if not self.auth_guard.allow_request(self.client_address[0]):
                self._json_api_response(429, {"error": "Authentication rate limit exceeded"})
                return
            try:
                payload = self._read_json_body()
                operation = payload.get("islem", payload.get("operation"))
                if operation not in {
                    "kayit", "register", "giris", "login", "cikis", "logout", "ben", "me",
                    "sifre_degistir", "change_password",
                }:
                    raise ValueError("Unknown auth operation")

                if runtime.ambar is None:
                    runtime.open_ambar("syl_data.ambar")
                ambar = runtime.ambar
                if ambar is None:
                    raise SylError("Could not open the SYLAMBAR store")

                current = runtime.sessions.get(self._read_cookie("syl_session"))
                if operation in {"cikis", "logout"}:
                    runtime.sessions.delete(self._read_cookie("syl_session"))
                    cookie = self._session_cookie("", 0)
                    self._json_api_response(200, {"cikis": True}, extra_headers={"Set-Cookie": cookie})
                    return
                if operation in {"ben", "me"}:
                    if current is None:
                        self._json_api_response(401, {"error": "Authentication required"})
                        return
                    users = ambar.find("kullanicilar", {"_id": current.user_id})
                    if not users:
                        runtime.sessions.delete(current.token)
                        self._json_api_response(401, {"error": "User no longer exists"})
                        return
                    user = users[0]
                    self._json_api_response(
                        200,
                        {
                            "kullanici": {"_id": user["_id"], "eposta": user["eposta"], "rol": user["rol"]},
                            "csrf": current.csrf_token,
                        },
                    )
                    return
                if operation in {"sifre_degistir", "change_password"}:
                    if current is None:
                        self._json_api_response(401, {"error": "Authentication required"})
                        return
                    current_password = payload.get("mevcut_parola", payload.get("current_password"))
                    new_password = payload.get("yeni_parola", payload.get("new_password"))
                    users = ambar.find("kullanicilar", {"_id": current.user_id})
                    if not users or not isinstance(current_password, str):
                        self._json_api_response(401, {"error": "Current password is invalid"})
                        return
                    user = users[0]
                    if not verify_password(current_password, user.get("parola_hash", "")):
                        self._json_api_response(401, {"error": "Current password is invalid"})
                        return
                    try:
                        encoded = hash_password(str(new_password))
                    except ValueError as error:
                        raise ValueError(str(error)) from error
                    ambar.update("kullanicilar", {"_id": user["_id"]}, {"parola_hash": encoded})
                    runtime.sessions.delete_for_user(user["_id"])
                    self._audit(user, "parola_degistirme", "kullanicilar")
                    cookie = self._session_cookie("", 0)
                    self._json_api_response(
                        200,
                        {"degisti": True},
                        extra_headers={"Set-Cookie": cookie},
                    )
                    return

                email = str(payload.get("eposta", payload.get("email", ""))).strip().lower()
                password = payload.get("parola", payload.get("password"))
                if "@" not in email or len(email) > 320:
                    raise ValueError("Valid email address is required")
                if not isinstance(password, str):
                    raise ValueError("Password is required")

                if operation in {"kayit", "register"}:
                    users = ambar.find("kullanicilar")
                    if any(user.get("eposta") == email for user in users):
                        raise ValueError("Email is already registered")
                    if runtime.public_demo and len(users) >= MAX_PUBLIC_DEMO_USERS:
                        self._json_api_response(429, {"error": "Demo registration limit reached"})
                        return
                    role = (
                        "editor"
                        if runtime.public_demo
                        else "admin" if not users else "kullanici"
                    )
                    record = ambar.insert(
                        "kullanicilar",
                        {"eposta": email, "parola_hash": hash_password(password), "rol": role},
                    )
                    session = runtime.sessions.create(record["_id"])
                else:
                    matches = ambar.find("kullanicilar", {"eposta": email})
                    if not matches or not verify_password(password, matches[0].get("parola_hash", "")):
                        raise ValueError("Invalid email or password")
                    runtime.sessions.delete_for_user(matches[0]["_id"])
                    session = runtime.sessions.create(matches[0]["_id"])
                    record = matches[0]

                cookie = self._session_cookie(session.token, runtime.sessions.lifetime_seconds)
                self._json_api_response(
                    200,
                    {
                        "kullanici": {"_id": record["_id"], "eposta": record["eposta"], "rol": record["rol"]},
                        "csrf": session.csrf_token,
                    },
                    extra_headers={"Set-Cookie": cookie},
                )
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, AmbarError, SylError) as error:
                self._json_api_response(400, {"error": str(error)})

        def _handle_sylsir_api(self, api_key: str) -> None:
            try:
                provided_key = self.headers.get("SYL-ANAHTAR")
                if not guard.verify_key(provided_key, api_key):
                    self._json_api_response(401, {"error": "Invalid or missing SYL-ANAHTAR"})
                    return
                payload = self._read_json_body()
                operation = payload.get("islem", payload.get("operation"))
                key_text = payload.get("anahtar", payload.get("key"))
                data_text = payload.get("veri", payload.get("data"))
                if not isinstance(key_text, str) or not isinstance(data_text, str):
                    raise ValueError("key and data are required")
                key = base64.urlsafe_b64decode(key_text + "=" * (-len(key_text) % 4))
                motor = SylsirMotoru.from_bytes(key)
                if operation in {"sifrele", "encrypt"}:
                    result = base64.urlsafe_b64encode(motor.encrypt(data_text.encode("utf-8"))).decode("ascii")
                    self._json_api_response(200, {"veri": result})
                elif operation in {"coz", "decrypt"}:
                    encrypted = base64.urlsafe_b64decode(data_text + "=" * (-len(data_text) % 4))
                    result = motor.decrypt(encrypted).decode("utf-8")
                    self._json_api_response(200, {"veri": result})
                else:
                    raise ValueError("islem must be sifrele/coz")
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, SylsirError) as error:
                self._json_api_response(400, {"error": str(error)})

        def _handle_ambar_api(self) -> None:
            with runtime.demo_lock:
                self._handle_ambar_api_locked()

        def _handle_ambar_api_locked(self) -> None:
            if not guard.allow_request(self.client_address[0]):
                self._json_api_response(429, {"error": "Rate limit exceeded"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json_api_response(400, {"error": "Invalid Content-Length"})
                return
            if length <= 0 or length > 256 * 1024:
                self._json_api_response(413, {"error": "Request must be 1–256 KiB"})
                return
            try:
                request = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(request, dict):
                    raise ValueError("JSON body must be an object")
                payload = sanitize_html(request)
                table = payload.get("tablo", payload.get("table"))
                if isinstance(table, str) and table.startswith("cms_"):
                    operation = payload.get("islem", payload.get("operation"))
                    minimum_role = "kullanici"
                    if operation in {"ekle", "insert", "guncelle", "update"}:
                        minimum_role = "editor"
                    if operation in {"sil", "delete"}:
                        minimum_role = "admin"
                    _, cms_user = self._require_cms_user(minimum_role)
                else:
                    provided_key = self.headers.get("SYL-ANAHTAR")
                    if not guard.verify_key(provided_key, api_key):
                        self._json_api_response(
                            401,
                            {"error": "Invalid or missing SYL-ANAHTAR"},
                        )
                        return
                    cms_user = None
                result = self._dispatch_ambar(payload)
                if cms_user is not None:
                    operation = payload.get("islem", payload.get("operation"))
                    self._audit(
                        cms_user,
                        str(operation),
                        str(table),
                        {"sonuc": result},
                    )
                self._json_api_response(200, result)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, AmbarError, SylError) as error:
                self._json_api_response(400, {"error": str(error)})
            except (OSError, TypeError) as error:
                LOG.warning("SYLAMBAR API operation failed: %s", error)
                self._json_api_response(500, {"error": "SYLAMBAR storage operation failed"})

        def _dispatch_ambar(self, payload: dict[str, Any]) -> dict[str, Any]:
            operation = payload.get("islem", payload.get("operation"))
            operations = {
                "ekle": "insert",
                "insert": "insert",
                "bul": "find",
                "find": "find",
                "guncelle": "update",
                "update": "update",
                "sil": "delete",
                "delete": "delete",
            }
            if not isinstance(operation, str):
                raise ValueError("islem must be ekle/bul/guncelle/sil")
            normalized = operations.get(operation)
            if normalized is None:
                raise ValueError("islem must be ekle/bul/guncelle/sil")
            table = payload.get("tablo", payload.get("table"))
            if not isinstance(table, str) or not table:
                raise ValueError("tablo must be a non-empty string")
            if runtime.ambar is None:
                runtime.open_ambar("syl_data.ambar")
            ambar = runtime.ambar
            if ambar is None:
                raise SylError("Could not open the SYLAMBAR store")
            if normalized == "insert":
                record = payload.get("veri", payload.get("data"))
                if not isinstance(record, dict):
                    raise ValueError("veri must be a JSON object")
                if table == "cms_icerikler":
                    slug = str(record.get("slug", "")).strip().lower()
                    if not slug:
                        slug = re.sub(r"[^a-z0-9]+", "-", str(record.get("baslik", "")).lower()).strip("-")
                    if not re.fullmatch(r"[a-z0-9-]+", slug):
                        raise ValueError("slug must contain lowercase letters, numbers, and hyphen")
                    record["slug"] = slug
                    if ambar.find(table, {"slug": slug}):
                        raise ValueError("Content slug already exists")
                    if record.get("durum") not in {"taslak", "inceleme", "yayında", "arşiv"}:
                        record["durum"] = "taslak"
                if table in {"cms_kategoriler", "cms_etiketler"}:
                    slug = str(record.get("slug", "")).strip().lower()
                    if not re.fullmatch(r"[a-z0-9-]+", slug):
                        raise ValueError("slug must contain lowercase letters, numbers, and hyphen")
                    if ambar.find(table, {"slug": slug}):
                        raise ValueError("Slug already exists")
                if table == "cms_medya":
                    data_url = str(record.get("veri_url", ""))
                    if not re.fullmatch(r"data:[^;]+;base64,[A-Za-z0-9+/=]+", data_url):
                        raise ValueError("Media must be a valid base64 data URL")
                    if len(data_url) > 256 * 1024:
                        raise ValueError("Media data exceeds 256 KiB")
                return {"kayit": ambar.insert(table, record)}
            if normalized == "find":
                filters = payload.get("filtre", payload.get("filter", {}))
                return {"kayitlar": ambar.find(table, filters)}
            if normalized == "update":
                filters = payload.get("filtre", payload.get("filter"))
                changes = payload.get("degisiklikler", payload.get("changes"))
                if not isinstance(changes, dict):
                    raise ValueError("degisiklikler must be a JSON object")
                if table == "cms_icerikler":
                    if "slug" in changes:
                        slug = str(changes["slug"]).strip().lower()
                        if not re.fullmatch(r"[a-z0-9-]+", slug):
                            raise ValueError("slug must contain lowercase letters, numbers, and hyphen")
                        for record in ambar.find(table):
                            if record.get("slug") == slug and record.get("_id") != (filters or {}).get("_id"):
                                raise ValueError("Content slug already exists")
                        changes["slug"] = slug
                    if "durum" in changes and changes["durum"] not in {"taslak", "inceleme", "yayında", "arşiv"}:
                        raise ValueError("Invalid content lifecycle state")
                if table in {"cms_kategoriler", "cms_etiketler"} and "slug" in changes:
                    slug = str(changes["slug"]).strip().lower()
                    if not re.fullmatch(r"[a-z0-9-]+", slug):
                        raise ValueError("slug must contain lowercase letters, numbers, and hyphen")
                    for record in ambar.find(table):
                        if record.get("slug") == slug and record.get("_id") != (filters or {}).get("_id"):
                            raise ValueError("Slug already exists")
                    changes["slug"] = slug
                if table == "cms_medya" and "veri_url" in changes:
                    data_url = str(changes["veri_url"])
                    if not re.fullmatch(r"data:[^;]+;base64,[A-Za-z0-9+/=]+", data_url):
                        raise ValueError("Media must be a valid base64 data URL")
                    if len(data_url) > 256 * 1024:
                        raise ValueError("Media data exceeds 256 KiB")
                return {"guncellenen": ambar.update(table, filters, changes)}
            filters = payload.get("filtre", payload.get("filter"))
            if filters is None:
                field_name = payload.get("alan", payload.get("field"))
                if not isinstance(field_name, str) or "deger" not in payload and "value" not in payload:
                    raise ValueError("sil requires filtre or alan/deger")
                filters = {field_name: payload.get("deger", payload.get("value"))}
            return {"silinen": ambar.delete(table, filters)}

        def _json_api_response(
            self,
            status: int,
            data: dict[str, Any],
            *,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            _write_response(
                self,
                status,
                body,
                "application/json; charset=utf-8",
                cors=True,
                extra_headers=extra_headers,
            )

        def log_message(self, format_string: str, *args: Any) -> None:
            LOG.info("%s - %s", self.address_string(), format_string % args)

    return SylRequestHandler


def _content_type(path: Path) -> str:
    types = {
        ".html": "text/html; charset=utf-8",
        ".md": "text/markdown; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".ico": "image/x-icon",
        ".txt": "text/plain; charset=utf-8",
    }
    return types.get(path.suffix.lower(), "application/octet-stream")


def run_server(
    runtime: Runtime,
    host: str = "127.0.0.1",
    port: int = 8080,
    open_browser: bool = False,
    api_key: str | None = None,
) -> None:
    public_demo = os.environ.get("SYL_PUBLIC_DEMO", "").strip().lower() in {
        "1", "true", "yes",
    }
    if public_demo:
        if not api_key:
            raise SylError("SYL_PUBLIC_DEMO requires a private SYL_API_KEY")
        if os.environ.get("SYL_COOKIE_SECURE", "").strip().lower() not in {
            "1", "true", "yes",
        }:
            raise SylError("Public demo requires SYL_COOKIE_SECURE=1 behind HTTPS")
        encoded_key = os.environ.get("SYL_AMBAR_KEY", "")
        try:
            ambar_key = base64.b64decode(
                encoded_key.encode("ascii"),
                altchars=b"-_",
                validate=True,
            )
        except (binascii.Error, UnicodeEncodeError) as error:
            raise SylError("SYL_PUBLIC_DEMO requires a valid base64url SYL_AMBAR_KEY") from error
        try:
            cipher = SylsirMotoru.from_bytes(ambar_key)
        except SylsirError as error:
            raise SylError("SYL_PUBLIC_DEMO requires a valid 32-byte SYL_AMBAR_KEY") from error
        runtime.register_ambar_crypto_hooks(cipher.encrypt, cipher.decrypt)
        try:
            runtime.ambar_root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise SylError(f"Cannot create SYLAMBAR data directory: {error}") from error
        try:
            reset_seconds = int(os.environ.get("SYL_DEMO_RESET_SECONDS", "900"))
        except ValueError as error:
            raise SylError("SYL_DEMO_RESET_SECONDS must be an integer") from error
        if reset_seconds != 900:
            raise SylError("The public demo data reset interval is fixed at 900 seconds")
        runtime.public_demo = True
        runtime.demo_reset_seconds = reset_seconds
        runtime.variables["demo_notice"] = (
            "Ortak public demo · tüm veriler 15 dakikada silinir · gerçek kişisel bilgi girmeyin"
        )
        runtime.open_ambar("syl_data.ambar")
    else:
        runtime.variables["demo_notice"] = (
            "Yerel geliştirme örneği · gerçek kişisel veya gizli bilgi girmeyin"
        )
    generated_key = api_key is None
    selected_key = api_key or secrets.token_urlsafe(32)
    if not selected_key:
        raise SylError("API key cannot be empty")
    runtime.api_key = selected_key
    runtime.variables["api_key"] = (
        selected_key if host in {"127.0.0.1", "::1", "localhost"} else ""
    )
    if generated_key:
        print(f"SYL-ANAHTAR (generated; keep private): {selected_key}", flush=True)
    SylWebSunucusu(runtime, host, port, selected_key).serve_forever(open_browser)


def main(argv: list[str] | None = None) -> int:
    argument_parser = argparse.ArgumentParser(
        description="Run a SYL program, serve a .syl page, or translate .bezeme styles."
    )
    argument_parser.add_argument("file", type=Path, help="SYL source or HTML .syl template")
    argument_parser.add_argument("--host", default="127.0.0.1", help="web server interface")
    argument_parser.add_argument(
        "--port",
        type=int,
        default=os.environ.get("PORT", "8080"),
        help="web server port (or set PORT)",
    )
    argument_parser.add_argument(
        "--api-key",
        default=os.environ.get("SYL_API_KEY"),
        help="SYLAMBAR API key (or set SYL_API_KEY; otherwise generated)",
    )
    argument_parser.add_argument(
        "--no-browser", action="store_true", help="do not open the browser for a web page"
    )
    argument_parser.add_argument(
        "--version", action="version", version=f"SYL motor {SYL_VERSION}"
    )
    arguments = argument_parser.parse_args(argv)
    source_path = arguments.file.resolve()
    if not source_path.is_file():
        argument_parser.error(f"file not found: {arguments.file}")
    try:
        source = source_path.read_text(encoding="utf-8")
        if len(source.encode("utf-8")) > MAX_FILE_BYTES:
            raise SylError("Source file exceeds the 2 MiB limit")
        runtime = Runtime(root=source_path.parent)
        if re.match(r"\s*(?:<!doctype\s+html|<html\b)", source, re.I):
            runtime.routes["/"] = source_path
            run_server(
                runtime,
                arguments.host,
                arguments.port,
                not arguments.no_browser,
                arguments.api_key,
            )
        elif source_path.suffix == ".bezeme":
            print(compile_bezeme(source))
        else:
            output = runtime.run_source(source)
            sys.stdout.write(output)
        return 0
    except (OSError, UnicodeDecodeError, SylError) as error:
        print(f"SYL error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
