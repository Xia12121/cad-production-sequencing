"""Conservative OpenSCAD source observations. No evaluation, imports or file access."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass

_TOKEN = re.compile(
    r'(?P<skip>\s+|//[^\n]*|/\*[\s\S]*?\*/)|(?P<string>"(?:\\.|[^"\\])*")'
    r"|(?P<external>\b(?:use|include)\s*<[^>]*>)"
    r"|(?P<id>\$?[a-zA-Z_]\w*)|(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"
    r"|(?P<punct>==|!=|>=|<=|&&|\|\||[(){}\[\],;:?!*+./%#=<>^\-])|(?P<bad>.)",
    re.ASCII,
)
_ID = re.compile(r"\$?[a-zA-Z_]\w*")
_SENSITIVE = re.compile(
    r"secret|passwd|password|token|api_?key|private_?key|credential|bearer|^sk$|^AKIA[0-9A-Z]{16}", re.I
)
_TRANSFORMS = {"translate", "rotate", "scale", "mirror", "multmatrix", "resize"}
_PRIMITIVES = {"cube", "sphere", "cylinder", "polyhedron", "polygon", "square", "circle"}
_GEOMETRY = _PRIMITIVES | {
    "difference",
    "intersection",
    "union",
    "linear_extrude",
    "rotate_extrude",
    "hull",
    "minkowski",
    "offset",
    "projection",
}
_CONTROL = {"if", "else", "for", "intersection_for", "let", "children", "child", "assign"}
_STATIC = "Static call candidates only. Units, solid count and component boundaries are unverified."
_DYNAMIC = "Conditional, loop or dynamic children present. Branches and multiplicity are unresolved."
_LIMIT = "Source complexity exceeds the static evidence budget."


@dataclass
class _Node:
    name: str
    line: int
    args: list[str]
    children: list[_Node]


def _lex(text, warnings):
    if len(text) > 500_000:
        raise ValueError(_LIMIT)
    tokens, lines = [], []
    line = 1
    for m in _TOKEN.finditer(text):
        value, kind = m.group(), m.lastgroup
        start = line
        line += value.count("\n")
        if kind == "skip":
            continue
        if kind == "bad" or (kind == "punct" and text.startswith("/*", m.start())):
            raise ValueError("Unsupported or malformed source syntax.")
        if kind == "external":
            warnings.add("External definitions were not read.")
            continue
        if kind == "string":
            warnings.add("String values redacted.")
            value = "<str>"
        if kind == "id" and (_SENSITIVE.search(value) or len(value) > 40):
            raise ValueError("Potentially sensitive identifier withheld.")
        if value in {"use", "include"}:
            raise ValueError("Unresolved external directive.")
        if value in {"import", "surface", "import_dxf", "import_stl"}:
            warnings.add("External geometry was not read.")
        if value in _CONTROL:
            warnings.add(_DYNAMIC)
        if value == "?":
            warnings.add("Conditional expressions are symbolic, not selected.")
        if value == "function":
            warnings.add("Custom functions are not evaluated.")
        if kind == "num" and len(value) > 16:
            value = "<number>"
            warnings.add("Long numeric literal withheld.")
        tokens.append(value)
        lines.append(start)
        if len(tokens) > 40_000:
            raise ValueError(_LIMIT)
    return tokens, lines


class _Parser:
    """Group statements and balanced expressions without interpreting the latter."""

    def __init__(self, text, warnings):
        self.t, self.lines = _lex(text, warnings)
        self.i = 0
        self.close = {}
        stack = []
        for i, t in enumerate(self.t):
            if t in ("(", "[", "{"):
                stack.append(i)
            elif t in (")", "]", "}"):
                if not stack or self.t[stack[-1]] != {")": "(", "]": "[", "}": "{"}[t]:
                    raise ValueError("Unbalanced delimiters.")
                self.close[stack.pop()] = i
        if stack:
            raise ValueError("Unbalanced delimiters.")

    def block(self, end, depth=0):
        result = []
        while self.i < end:
            result.append(self.statement(depth))
        if self.i != end:
            raise ValueError("Malformed block.")
        return result

    def statement(self, depth):
        if depth > 60:
            raise ValueError(_LIMIT)
        i = self.i
        name = self.t[i]
        self.i += 1
        line = self.lines[i]
        if name == ";":
            return _Node(";", line, [], [])
        if name == "{":
            children = self.block(self.close[i], depth + 1)
            self.i += 1
            return _Node("{}", line, [], children)
        if name == "!":
            raise ValueError("Root selection modifier requires review.")
        if name in ("*", "%", "#", "else"):
            return _Node(name, line, [], [self.statement(depth + 1)])
        if not _ID.fullmatch(name):
            raise ValueError("Unrecognized statement.")
        if name == "function" or self.t[self.i] == "=":
            end = self.t.index(";", self.i)
            node = _Node("function" if name == "function" else "=", line, self.t[i:end], [])
            self.i = end + 1
            return node
        if name == "module":
            if not _ID.fullmatch(self.t[self.i]):
                raise ValueError("Unsupported module declaration.")
            name = "module " + self.t[self.i]
            self.i += 1
        if self.t[self.i] != "(":
            raise ValueError("Missing call arguments.")
        end = self.close[self.i]
        args = self.t[self.i + 1 : end]
        self.i = end + 1
        child = self.statement(depth + 1)
        return _Node(name, line, args, child.children if child.name in (";", "{}") else [child])


def _split(tokens):
    parts, depth, start = [], 0, 0
    for i, t in enumerate(tokens):
        if t in ("[", "("):
            depth += 1
        elif t in ("]", ")"):
            depth -= 1
        elif t == "," and not depth:
            parts.append(tokens[start:i])
            start = i + 1
    if start < len(tokens):
        parts.append(tokens[start:])
    return parts


def _expr(tokens, env, warnings):
    # Substitute bounded symbolic expressions only, never evaluate user code.
    out = ""
    for i, t in enumerate(tokens):
        label = i + 1 < len(tokens) and tokens[i + 1] in {"=", "("}
        value = t if label else env.get(t, t)
        if value != t and any(op in value for op in "+-*/?:"):
            value = "(" + value + ")"
        out += value
        if len(out) > 130:
            warnings.add("Long evidence truncated.")
            return out[:127] + "..."
    return out


def _bindings(defn, call, outer, warnings):
    params, bound = _split(defn.args), {}
    keys = {p[0] for p in params}
    if len(keys) != len(params):
        raise ValueError("Ambiguous formal parameters.")
    for i, arg in enumerate(_split(call.args)):
        if len(arg) > 1 and arg[1] == "=":
            key, expr = arg[0], arg[2:]
        elif i < len(params):
            key, expr = params[i][0], arg
        else:
            warnings.add("Unmatched arguments.")
            continue
        if key in bound or key not in keys:
            warnings.add("Ambiguous parameter bindings.")
        bound[key] = _expr(expr, outer, warnings)
    for p in params:
        if p[0] not in bound:
            if len(p) > 2 and p[1] == "=":
                bound[p[0]] = _expr(p[2:], {}, warnings)
            else:
                warnings.add("Missing parameter value.")
    return bound


def _local(nodes, env, warnings):
    scope = env.copy()
    for n in nodes:
        if n.name == "=":
            key = n.args[0]
            if key in scope:
                warnings.add("Repeated binding or shadowing. Verify symbolic expressions.")
            scope[key] = _expr(n.args[2:], scope, warnings)
    return scope


def _candidates(nodes, env, transforms, warnings):
    env = _local(nodes, env, warnings)
    for n in nodes:
        if n.name in _TRANSFORMS:
            move = n.name + "(" + _expr(n.args, env, warnings) + ")"
            yield from _candidates(n.children, env, transforms + [move], warnings)
        elif n.name in {"color", "{}", "union", "render", "#"}:
            if n.name == "union":
                warnings.add("Explicit union may fuse multiple module outputs.")
            yield from _candidates(n.children, env, transforms, warnings)
        elif n.name in _CONTROL or n.name in ("*", "%"):
            warnings.add("Conditional or disabled call sites excluded from instance counts.")
        elif n.name.startswith("module "):
            warnings.add("Local module definitions require scope review.")
        elif n.name not in {"=", ";", "function", "echo"}:
            yield n, env, transforms


def _operations(defs):
    """Trace potential shape outputs without expanding recursion or dynamic children."""

    def calls(nodes):
        for node in nodes:
            if node.name in _CONTROL | {"*", "%"} or node.name.startswith("module "):
                continue
            yield node.name
            yield from calls(node.children)

    operations = {}
    parents = defaultdict(set)
    for name, node in defs.items():
        deps = set(calls(node.children))
        operations[name] = sorted(deps & _GEOMETRY)
        for child in deps & defs.keys():
            parents[child].add(name)
    shapes = {name for name, ops in operations.items() if _PRIMITIVES.intersection(ops)}
    stack = list(shapes)
    while stack:
        for caller in parents[stack.pop()] - shapes:
            shapes.add(caller)
            stack.append(caller)
    return operations, shapes | _PRIMITIVES


def _geometry(nodes, env, warnings, operations):
    env = _local(nodes, env, warnings)
    for n in nodes:
        if n.name in {"*", "%", "=", ";", "function", "echo"} or n.name.startswith("module "):
            continue
        if n.name in _CONTROL:
            continue
        if n.name in _GEOMETRY | _TRANSFORMS:
            yield n.name + "(" + _expr(n.args, env, warnings) + ")"
        elif n.name in operations:
            warnings.add("Nested helper call. Internal boundaries unresolved.")
            yield n.name + "(" + _expr(n.args, env, warnings) + ")"
            # Identify the helper's operations without evaluating its own scope.
            ops = operations[n.name]
            if ops:
                yield n.name + " uses " + ", ".join(ops)
        elif n.name not in {"{}", "color", "render", "#"}:
            warnings.add("Unresolved operation or external geometry omitted.")
            continue
        yield from _geometry(n.children, env, warnings, operations)


def _fit(data, warnings):
    kept = {}
    limits = {"arguments": 500, "transforms": 730, "geometry": 980}
    for key, value in data.items():
        if isinstance(value, (list, dict)):
            kept[key] = {} if isinstance(value, dict) else []
            items = value.items() if isinstance(value, dict) else enumerate(value)
            for subkey, item in items:
                previous = kept[key]
                kept[key] = (
                    previous | {subkey: item} if isinstance(previous, dict) else previous + [item]
                )
                if len(json.dumps(kept)) > limits[key]:
                    kept[key] = previous
                    warnings.add("Long evidence truncated.")
                    break
        else:
            kept[key] = value
    return kept


def extract_scad(text: str) -> list[dict]:
    """Return reachable module call sites, or one unresolved whole for review."""
    warnings = {_STATIC}
    results = []
    try:
        parser = _Parser(text, warnings)
        nodes = parser.block(len(parser.t))
        defs, roots = {}, []
        for n in nodes:
            if n.name.startswith("module "):
                name = n.name[7:]
                if name in defs:
                    raise ValueError("Multiple definitions of the same module.")
                defs[name] = n
            else:
                roots.append(n)
        operations, shape_calls = _operations(defs)
        global_env = _local(roots, {}, warnings)

        def size(body):
            return sum(1 + len(n.args) + size(n.children) for n in body)

        costs = {n: size(node.children) + len(node.args) for n, node in defs.items()}
        budget = 300_000

        def visit(n, outer, moves, path):
            nonlocal budget
            if n.name not in defs:
                warnings.add("Unresolved top-level geometry or call outside module boundaries.")
                return
            definition = defs[n.name]
            budget -= costs[n.name] + len(n.args) + 1
            if len(path) > 8 or budget < 0 or len(results) >= 500:
                raise ValueError(_LIMIT)
            ref = path + [f"{n.name}@L{n.line}"]
            bound = _bindings(definition, n, outer, warnings)
            env = global_env | bound
            body = definition.children
            parts = list(_candidates(body, env, moves, warnings))
            if len(parts) >= 2 and all(part.name in defs for part, _, _ in parts):
                warnings.add("Nested assembly split by reachable call sites. Check intended boundaries.")
                for child, local, tx in parts:
                    visit(child, local, tx, ref)
                return
            geometry = list(_geometry(body, env, warnings, operations))
            if not any(g.split("(", 1)[0] in shape_calls for g in geometry):
                warnings.add("Call with no identifiable geometry omitted.")
                return
            if n.children:
                warnings.add("Custom module children are unresolved.")
            results.append(
                {
                    "reference": f"call {len(results) + 1}: " + " > ".join(ref),
                    "evidence": _fit(
                        dict(
                            kind="scad_module_call",
                            module=n.name,
                            line=n.line,
                            definition_line=definition.line,
                            arguments=bound,
                            transforms=moves,
                            geometry=geometry,
                        ),
                        warnings,
                    ),
                }
            )

        for node, local, tx in _candidates(roots, {}, [], warnings):
            visit(node, local, tx, [])
    except (IndexError, KeyError, ValueError, RecursionError) as exc:
        warnings.add(str(exc) if isinstance(exc, ValueError) else "Malformed or deeply nested source.")
        results.clear()
    if not results:
        warnings.add("No confirmed part boundary. Review the design as one unresolved whole.")
        results.append({"reference": "whole source", "evidence": {"kind": "scad_whole_review"}})
    return [item | {"warnings": sorted(warnings)} for item in results]
