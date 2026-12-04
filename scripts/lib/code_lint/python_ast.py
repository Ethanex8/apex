"""Python AST docstring, function length, return-tuple, import, and assertion gates.

Purpose:
  Verify Python files enforce module/class/function docstrings, `<= 80`-LOC limits,
  named return types (`<= 2` tuple items), top-level imports, reasoned pragmas, and
  single-invariant non-tautological `test_*.py` assertions.

Usage:
  from lib.code_lint.python_ast import check_python_file

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import ast
import io
import tokenize
from pathlib import Path

from lib.code_lint.config import (
    MAX_FUNC_LINES,
    MAX_RETURN_TUPLE_ITEMS,
    NOQA_EXPLAINED_RE,
    PRAGMA_RE,
    has_code_gate_exemption,
    has_preceding_comment,
)
from lib.enums import CodeGate
from lib.paths import relativize_path


def _python_comment_map(text: str) -> dict[int, list[str]]:
    """Map 1-based line numbers to tokenized Python `COMMENT` strings."""
    comments: dict[int, list[str]] = {}
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            comments.setdefault(tok.start[0], []).append(tok.string)
    return comments


def _check_python_pragmas(
    comments: dict[int, list[str]], lines: list[str], rel: Path, errors: list[str]
) -> None:
    """Scan tokenized Python `COMMENT` entries so unexplained `# noqa` / `# type: ignore` fail fast."""
    for ln_num, line_comments in comments.items():
        for comment in line_comments:
            if (
                PRAGMA_RE.search(comment)
                and not NOQA_EXPLAINED_RE.search(comment)
                and not has_preceding_comment(lines, ln_num, py_comments=comments)
            ):
                errors.append(
                    f"[{rel}:{ln_num}] Unexplained '# noqa'/'# type: ignore' pragma; add '— <reason>'"
                )


def _subscript_head_name(node: ast.expr) -> str | None:
    """Return the bare type name for `Name` or `Attribute` subscript bases (`tuple`, `Callable`, `Literal`)."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_untyped_or_generic_return(ret_node: ast.expr | None) -> bool:
    """Return True when `ret_node` is absent or permits an untyped/generic return (`Any`, `object`, bare `tuple`)."""
    if ret_node is None:
        return True
    if isinstance(ret_node, ast.Constant) and isinstance(ret_node.value, str):
        try:
            return _is_untyped_or_generic_return(ast.parse(ret_node.value, mode="eval").body)
        except SyntaxError:
            return False
    if isinstance(ret_node, ast.BinOp) and isinstance(ret_node.op, ast.BitOr):
        return _is_untyped_or_generic_return(ret_node.left) or _is_untyped_or_generic_return(ret_node.right)
    if isinstance(ret_node, ast.Subscript) and _subscript_head_name(ret_node.value) in {"Optional", "Union"}:
        elts = ret_node.slice.elts if isinstance(ret_node.slice, ast.Tuple) else [ret_node.slice]
        return any(_is_untyped_or_generic_return(elt) for elt in elts)
    return _subscript_head_name(ret_node) in {"Any", "object", "tuple", "Tuple"}


def _large_return_tuple_arity(ret_node: ast.expr | None) -> int | None:
    """Return element count if `ret_node` yields a `> MAX_RETURN_TUPLE_ITEMS` tuple (skipping `Literal`/`Callable` params)."""
    if ret_node is None:
        return None
    if isinstance(ret_node, ast.Constant) and isinstance(ret_node.value, str):
        try:
            return _large_return_tuple_arity(ast.parse(ret_node.value, mode="eval").body)
        except SyntaxError:
            return None
    if isinstance(ret_node, ast.Subscript):
        head = _subscript_head_name(ret_node.value)
        if head == "Literal":
            return None
        if head == "Callable" and isinstance(ret_node.slice, ast.Tuple) and len(ret_node.slice.elts) == 2:
            # Inspect only `Callable[[params...], return_type]`'s return position, not callback argument types.
            return _large_return_tuple_arity(ret_node.slice.elts[1])
        if (
            head in {"tuple", "Tuple"}
            and isinstance(ret_node.slice, ast.Tuple)
            and len(ret_node.slice.elts) > MAX_RETURN_TUPLE_ITEMS
        ):
            return len(ret_node.slice.elts)
        return _large_return_tuple_arity(ret_node.slice)
    for child in ast.iter_child_nodes(ret_node):
        if isinstance(child, ast.expr) and (arity := _large_return_tuple_arity(child)) is not None:
            return arity
    return None


def _large_return_stmt_arity(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> int | None:
    """Return tuple arity if any direct `return a, b, c` in `fn_node` exceeds `MAX_RETURN_TUPLE_ITEMS`."""
    stack: list[ast.AST] = list(fn_node.body)
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if (
            isinstance(cur, ast.Return)
            and isinstance(cur.value, ast.Tuple)
            and len(cur.value.elts) > MAX_RETURN_TUPLE_ITEMS
        ):
            return len(cur.value.elts)
        stack.extend(ast.iter_child_nodes(cur))
    return None


def _is_tautological_assert(test_node: ast.expr) -> bool:
    """Return True when a test assertion checks only constant literals (`assert True`, `assert 1 == 1`)."""
    if isinstance(test_node, ast.Constant):
        return True
    if isinstance(test_node, ast.Compare) and isinstance(test_node.left, ast.Constant):
        return all(isinstance(comp, ast.Constant) for comp in test_node.comparators)
    return False


def _check_python_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    lines: list[str],
    py_comments: dict[int, list[str]],
    rel: Path,
    errors: list[str],
) -> None:
    """Enforce docstring, length cap, and return-tuple clarity on a Python function or method."""
    if not ast.get_docstring(node):
        errors.append(f"[{rel}:{node.lineno}] Missing docstring on function '{node.name}'")
    first_ln = min([d.lineno for d in node.decorator_list] + [node.lineno])
    end_ln = node.end_lineno or node.lineno
    length = end_ln - node.lineno + 1
    if length > MAX_FUNC_LINES and not has_code_gate_exemption(
        lines, first_ln, CodeGate.ALLOW_LONG_DISPATCH, py_comments=py_comments
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Function '{node.name}' is {length} lines "
            f"(limit {MAX_FUNC_LINES}; split or add '# code-gate: {CodeGate.ALLOW_LONG_DISPATCH} (<reason>)')"
        )
    arity = _large_return_tuple_arity(node.returns)
    # Only fall back to return-statement inspection when unannotated/generic so `-> tuple[str, ...]` stays allowed.
    if arity is None and _is_untyped_or_generic_return(node.returns):
        arity = _large_return_stmt_arity(node)
    if arity is not None and not has_code_gate_exemption(
        lines, first_ln, CodeGate.ALLOW_TUPLE_RETURN, py_comments=py_comments
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Function '{node.name}' returns a {arity}-item positional tuple "
            f"(limit {MAX_RETURN_TUPLE_ITEMS}); return a @dataclass or NamedTuple"
        )


def _check_function_local_imports(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    lines: list[str],
    py_comments: dict[int, list[str]],
    rel: Path,
    seen_imports: set[tuple[int, int]],
    errors: list[str],
) -> None:
    """Flag nested `import` statements inside `fn_node` unless exempted via `allow-local-import`."""
    for sub in ast.walk(fn_node):
        if not isinstance(sub, (ast.Import, ast.ImportFrom)):
            continue
        key = (sub.lineno, sub.col_offset)
        # `ast.walk(tree)` visits nested functions both inside enclosing functions and standalone.
        if key in seen_imports or has_code_gate_exemption(
            lines,
            sub.lineno,
            CodeGate.ALLOW_LOCAL_IMPORT,
            allow_inline=True,
            end_lineno=sub.end_lineno,
            py_comments=py_comments,
        ):
            continue
        seen_imports.add(key)
        errors.append(
            f"[{rel}:{sub.lineno}] Local import inside function; move to module top "
            f"or add '# code-gate: {CodeGate.ALLOW_LOCAL_IMPORT} (<reason>)'"
        )


def _check_test_assert(
    node: ast.Assert, lines: list[str], py_comments: dict[int, list[str]], rel: Path, errors: list[str]
) -> None:
    """Enforce single-invariant and non-tautological assertions inside `test_*.py` files."""
    if (
        isinstance(node.test, ast.BoolOp)
        and isinstance(node.test.op, ast.And)
        and not has_code_gate_exemption(
            lines,
            node.lineno,
            CodeGate.ALLOW_COMPOUND_ASSERT,
            allow_inline=True,
            end_lineno=node.end_lineno,
            py_comments=py_comments,
        )
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Compound 'assert ... and ...' in test file; "
            "split into one invariant per assert"
        )
    elif _is_tautological_assert(node.test) and not has_code_gate_exemption(
        lines,
        node.lineno,
        CodeGate.ALLOW_TAUTOLOGY,
        allow_inline=True,
        end_lineno=node.end_lineno,
        py_comments=py_comments,
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Tautological constant assert in test file; assert a real computed invariant"
        )


def check_python_file(path: Path, root_dir: Path) -> list[str]:
    """Validate AST docstrings, function lengths, tuple returns, imports, and test asserts."""
    rel = relativize_path(path, root_dir)
    text = path.read_text(encoding="utf-8")
    # Match `ast.parse`/`tokenize.generate_tokens` newline boundaries (`\n`/`\r\n`/`\r`).
    lines = [ln.rstrip("\r\n") for ln in io.StringIO(text)]
    errors: list[str] = []

    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [f"[{rel}:{exc.lineno}] Python syntax error: {exc.msg}"]

    if not ast.get_docstring(tree):
        errors.append(f"[{rel}:1] Missing module docstring")

    py_comments = _python_comment_map(text)
    seen_imports: set[tuple[int, int]] = set()
    is_test_file = path.name.startswith("test_")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and not ast.get_docstring(node):
            errors.append(f"[{rel}:{node.lineno}] Missing docstring on class '{node.name}'")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _check_python_function(node, lines, py_comments, rel, errors)
            _check_function_local_imports(node, lines, py_comments, rel, seen_imports, errors)
        elif is_test_file and isinstance(node, ast.Assert):
            _check_test_assert(node, lines, py_comments, rel, errors)

    _check_python_pragmas(py_comments, lines, rel, errors)
    return errors
