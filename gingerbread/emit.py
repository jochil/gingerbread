"""Gingerbread emitter: CheckedProgram -> readable Python (see docs/SPEC.md).

`emit(checked, source_name)` returns the whole generated file. The emitter is a small line writer
(`_Writer`) plus one method per AST class: `stmt_<Class>` writes the lines of a statement and
`expr_<Class>` returns the Python text of an expression together with its Python precedence, so
parentheses are added only where Python needs them (`_paren`).

Names come from `checked.py(scope, name)` and kinds from `checked.kind(scope, name)`; the emitter never
derives either itself. Helpers come from `helpers.REGISTRY`.
"""

import hashlib
import keyword
import re
import string
from contextlib import contextmanager

from gingerbread import ast
from gingerbread.ast import Format, Kind
from gingerbread.checker import avoiding_field, expand_shortest_way, search_fields
from gingerbread.errors import GingerbreadError
from gingerbread.helpers import REGISTRY, closure


def header_hash(body: str) -> str:
    """First 16 hex chars of SHA-256 over the UTF-8 bytes of `body` (line 3 to end of the file)."""
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


EDIT_NOTE = "# Edit freely: once this file changes, `gb build` stops overwriting it."

MAIN_BLOCK = [
    'if __name__ == "__main__":',
    "    wd = os.path.dirname(os.path.realpath(__file__))",
    '    name = sys.argv[1] if len(sys.argv) > 1 else "input"',
    '    with open(os.path.join(wd, name), "r") as f:',
    "        lines = f.readlines()",
    "",
    '    print("part1:", part1(lines.copy()))',
    '    print("part2:", part2(lines.copy()))',
]

ALWAYS_IMPORTED = ("import os", "import sys")


def emit(checked: ast.CheckedProgram, source_name: str) -> str:
    """The generated Python file for `checked`; line 1 names `source_name` (e.g. "day07.gb")."""
    return _Emitter(checked).file(source_name)


def expression(checked: ast.CheckedProgram, scope: str, expr: ast.Expr) -> str:
    """Python text of one expression as seen from `scope` (for tests and tools)."""
    return _Emitter(checked, scope).expr(expr).text


def format_imports(imports) -> list[str]:
    """Import lines: `import x` sorted, then `from x import a, b` sorted and merged per module.

    `os` and `sys` are always included (the main block uses them).
    """
    plain: set[str] = set(ALWAYS_IMPORTED)
    from_names: dict[str, set[str]] = {}
    for line in imports:
        if line.startswith("from "):
            module, _, names = line[len("from ") :].partition(" import ")
            from_names.setdefault(module, set()).update(n.strip() for n in names.split(","))
        else:
            plain.add(line)
    result = sorted(plain, key=lambda s: s[len("import ") :])
    result += [f"from {module} import {', '.join(sorted(from_names[module]))}" for module in sorted(from_names)]
    return result


# --- Python precedence --------------------------------------------------------------------------------

LAMBDA, COND, OR, AND, NOT, CMP, BOR, BXOR, BAND, SHIFT, ADD, MUL, UNARY, POW, ATOM = range(15)


class Code:
    """Python text of an expression and the precedence of its outermost operator.

    `negation` is set only on a single `==` / `!=` comparison: the text of the same comparison with
    the operator flipped, so `not` around it reads `a != b` instead of `not a == b`.
    """

    __slots__ = ("text", "prec", "negation")

    def __init__(self, text: str, prec: int = ATOM, negation: str | None = None):
        self.text = text
        self.prec = prec
        self.negation = negation


def _paren(code: Code, min_prec: int) -> str:
    """`code` as an operand that needs at least `min_prec`; parenthesized only if it binds weaker."""
    return f"({code.text})" if code.prec < min_prec else code.text


# op -> (Python operator, precedence)
BINARY = {
    "or": ("or", OR),
    "and": ("and", AND),
    "eq": ("==", CMP),
    "ne": ("!=", CMP),
    "lt": ("<", CMP),
    "gt": (">", CMP),
    "le": ("<=", CMP),
    "ge": (">=", CMP),
    "in": ("in", CMP),
    "not_in": ("not in", CMP),
    "union": ("|", BOR),
    "intersect": ("&", BAND),
    "add": ("+", ADD),
    "sub": ("-", ADD),
    "difference": ("-", ADD),
    "mul": ("*", MUL),
    "floordiv": ("//", MUL),
    "truediv": ("/", MUL),
    "mod": ("%", MUL),
    "pow": ("**", POW),
}


#: `==` / `!=` and their flipped operator; with `None` on either side they become `is` / `is not`
EQUALITY = {"eq": ("ne", "==", "is"), "ne": ("eq", "!=", "is not")}


def _equality(op: str, left: Code, right: Code) -> str:
    """`left == right` / `left != right`; a comparison with `None` uses `is` / `is not` (PEP 8)."""
    _, symbol, identity = EQUALITY[op]
    if "None" in (left.text, right.text):  # only `nothing` emits a bare `None`; names are lowercase
        symbol = identity
    return f"{_paren(left, CMP + 1)} {symbol} {_paren(right, CMP + 1)}"


def _binary(op: str, left: Code, right: Code) -> Code:
    """`left op right` with the parentheses Python needs (comparisons never chain by accident)."""
    if op in EQUALITY:
        return Code(_equality(op, left, right), CMP, negation=_equality(EQUALITY[op][0], left, right))
    symbol, prec = BINARY[op]
    if prec == POW:  # right-associative; the right operand may be unary (`2 ** -1`)
        return Code(f"{_paren(left, ATOM)} ** {_paren(right, UNARY)}", POW)
    if prec == CMP:
        return Code(f"{_paren(left, CMP + 1)} {symbol} {_paren(right, CMP + 1)}", CMP)
    return Code(f"{_paren(left, prec)} {symbol} {_paren(right, prec + 1)}", prec)


def _not(operand: Code) -> Code:
    """`not operand`; a single `==` / `!=` comparison flips its operator instead."""
    if operand.negation is not None:
        return Code(operand.negation, CMP, negation=operand.text)
    return Code(f"not {_paren(operand, NOT)}", NOT)


def _neg(operand: Code) -> Code:
    return Code(f"-{_paren(operand, UNARY)}", UNARY)


def _pystr(value: str) -> str:
    """A double-quoted Python string literal."""
    out = []
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif not ch.isprintable():
            out.append(repr(ch)[1:-1])
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


# --- what is not emitted yet ----------------------------------------------------------------------------

MILESTONE: dict[str, str] = {}  # AST class name -> the milestone that brings it (none left)

KIND_MILESTONE: dict[Kind, str] = {}  # kinds whose verbs come in a later milestone (none left)

COLLECTIONS = (
    Kind.LIST, Kind.STOCKING, Kind.LEDGER, Kind.TALLY, Kind.SACK, Kind.CHIMNEY, Kind.WORKSHOP, Kind.SPAN, Kind.GARLAND
)  # fmt: skip
CREATABLE = (*COLLECTIONS, Kind.FAMILY, Kind.ROADS)
KEYED = (Kind.LEDGER, Kind.TALLY)  # iterate with .items() for two names
PAIRED = (*KEYED, Kind.ROADS)  # a map of roads also gives (place, roads from it) pairs
#: kinds whose fixpoint snapshot is `.copy()` (spec: Loops over states); a map of roads and a family hold
#: dicts inside, so they get `copy.deepcopy`, like unknown kinds
SHALLOW_COPY = (Kind.LIST, Kind.SACK, Kind.CHIMNEY, Kind.GARLAND, Kind.WORKSHOP, Kind.STOCKING, Kind.LEDGER, Kind.TALLY)

DIRECTION_HELPERS = {d: d.upper().replace("-", "_") for d in ast.DIRECTIONS}
FOUR_DIRECTIONS = ["NORTH", "EAST", "SOUTH", "WEST"]
EIGHT_DIRECTIONS = ["NORTH", "NORTH_EAST", "EAST", "SOUTH_EAST", "SOUTH", "SOUTH_WEST", "WEST", "NORTH_WEST"]

#: BinOp results that are always a bool, and the ops that give a hashable result for hashable operands
BOOL_BINOPS = frozenset({"eq", "ne", "lt", "gt", "le", "ge", "in", "not_in", "within"})
ARITHMETIC = frozenset({"add", "sub", "mul", "floordiv", "truediv", "mod", "pow", "and", "or"})

#: string fields that may bind a name; `_hashable_names` treats any match as an unhashable binding
#: (conservative: generator variables count too).
BINDING_FIELDS = ("name", "names", "first", "second", "index_name", "priority_name")
#: nodes whose `name` field only reads a name
NOT_BINDING = (
    ast.Param, ast.Name, ast.PathOf, ast.Direction, ast.Show, ast.RepeatUntilStable, ast.RepeatSkippingCycles
)  # fmt: skip

NUMBERS_RE = 'r"-?\\d+"'


# --- string patterns (spec: Usage manual -> Strings; Decisions -> Scanning captures) ---------------------

#: the variable that holds a pattern's match object. `match` is a reserved Gingerbread word, so no user
#: name can be `match`; an `If` whose `and` chain holds several patterns also uses `match_2`, `match_3`, …,
#: which the checker's name hygiene keeps free (a user name `match-2` becomes `match_2_`).
MATCH = "match"

REGEX_SPECIAL = frozenset(".^$*+?{}[]\\|()")
#: characters escaped inside a `[^…]` class (plus `"`, as everywhere, and a leading `^`); the class
#: lists its characters in code point order, so `mul({a},{b})` gives `[^(),]`
CLASS_SPECIAL = frozenset("\\]-[")
REGEX_WHITESPACE = {"\n": "\\n", "\t": "\\t", "\r": "\\r", "\f": "\\f", "\v": "\\v"}


def pattern_pieces(pattern: str) -> list[tuple[str, bool]]:
    """`pattern` split into (text, is_placeholder) pieces; a placeholder's text is its name.

    Splits exactly like the parser's `_pattern_names`: `{` up to the next `}` is a placeholder (name
    stripped), and a `{` without a closing `}` is literal text.
    """
    pieces: list[tuple[str, bool]] = []
    i = 0
    while (start := pattern.find("{", i)) != -1 and (stop := pattern.find("}", start)) != -1:
        if start > i:
            pieces.append((pattern[i:start], False))
        pieces.append((pattern[start + 1 : stop].strip(), True))
        i = stop + 1
    if i < len(pattern):
        pieces.append((pattern[i:], False))
    return pieces


def _regex_char(ch: str, special: frozenset[str]) -> str:
    """One character of a raw-string regex: escaped only if it is in `special` (or a `"`)."""
    if ch in REGEX_WHITESPACE:
        return REGEX_WHITESPACE[ch]
    if ch in special or ch == '"':
        return "\\" + ch
    if not ch.isprintable():
        return f"\\x{ord(ch):02x}" if ord(ch) < 256 else f"\\u{ord(ch):04x}"
    return ch


def pattern_regex(pattern: str, scanning: bool) -> str:
    """The regex of a pattern, as the text inside `r"…"`.

    Literal text matches itself (only regex metacharacters are escaped). Whole-string forms use `(.*?)`
    groups. Scanning forms use `([^…]*?)`, where the class excludes every punctuation and whitespace
    character of the pattern's literal text, so a capture never runs over into the next match
    (`mul({a},{b})` -> `mul\\(([^(),]*?),([^(),]*?)\\)`). A placeholder that ends a scanning pattern is
    greedy (`[^…]*`), since a lazy group there would always capture nothing. `{_}` is the same piece
    without the group.
    """
    pieces = pattern_pieces(pattern)
    any_char = "."
    if scanning:
        literal = "".join(text for text, is_name in pieces if not is_name)
        excluded = set(ch for ch in literal if ch in string.punctuation or ch.isspace())
        if excluded:
            chars = sorted(excluded)
            first = "\\^" if chars[0] == "^" else _regex_char(chars[0], CLASS_SPECIAL)
            any_char = "[^" + first + "".join(_regex_char(ch, CLASS_SPECIAL) for ch in chars[1:]) + "]"
    out = []
    for k, (text, is_name) in enumerate(pieces):
        if not is_name:
            out.append("".join(_regex_char(ch, REGEX_SPECIAL) for ch in text))
            continue
        piece = any_char + ("*" if scanning and k == len(pieces) - 1 else "*?")
        out.append(piece if text == "_" else f"({piece})")
    return "".join(out)


def bound_names(names) -> list[str]:
    """The names a pattern binds, in order (`_` is matched, not bound)."""
    return [name for name in names if name != "_"]


def _and_chain_matches(cond: ast.Expr, unbound: bool = False) -> list[ast.Matches]:
    """The Matches of an `If` condition (the condition itself or in its `and` chain) that bind names,
    or with `unbound` those that bind none. Mirrors the checker's `_captures`."""
    if isinstance(cond, ast.Matches):
        return [cond] if bool(bound_names(cond.names)) != unbound else []
    if isinstance(cond, ast.BinOp) and cond.op == "and":
        return _and_chain_matches(cond.left, unbound) + _and_chain_matches(cond.right, unbound)
    return []


def _not_yet(node: ast.Node, what: str | None = None) -> GingerbreadError:
    name = type(node).__name__
    milestone = MILESTONE.get(name)
    if what is None:
        what = f"`{node.sentence}`" if node.sentence else name
    if milestone:
        return GingerbreadError(node.line, f"{what} ({name}) comes in {milestone}; the emitter cannot write it yet")
    return GingerbreadError(node.line, f"the emitter cannot write {what} ({name})")


# --- line writer ----------------------------------------------------------------------------------------


class _Writer:
    """Collects indented lines; `block()` indents and writes `pass` if the block got no code."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.depth = 0
        self.code_lines = 0

    def line(self, text: str) -> None:
        self.lines.append("    " * self.depth + text)
        if not text.startswith("#"):
            self.code_lines += 1

    @contextmanager
    def block(self):
        before = self.code_lines
        self.depth += 1
        try:
            yield
            if self.code_lines == before:
                self.line("pass")
        finally:
            self.depth -= 1


# --- the emitter ----------------------------------------------------------------------------------------


class _Emitter:
    def __init__(self, checked: ast.CheckedProgram, scope: str = ast.SHARED_SCOPE) -> None:
        self.checked = checked
        self.program = checked.program
        self.scope = scope
        self.imports: set[str] = set()
        self.helpers: set[str] = set(checked.helpers_used or ())
        self.hashable_cache: dict[str, frozenset[str]] = {}
        self.w = _Writer()
        self.go_to_fields: list[int] = []  # number of fields of each search whose next states are being written
        self.match_vars: dict[int, str] = {}  # id of a Matches in the `If` condition being written -> variable

    # --- file shape ---

    def file(self, source_name: str) -> str:
        functions = [self.parse_function(), self.part_function(1), self.part_function(2)]

        used = closure(self.helpers)
        for name in used:
            self.imports.update(REGISTRY[name].imports)
        constants = [REGISTRY[name].source for name in used if REGISTRY[name].is_constant]
        helper_defs = [REGISTRY[name].source.split("\n") for name in used if not REGISTRY[name].is_constant]

        out = format_imports(self.imports)
        if constants:
            out += ["", *constants]
        for chunk in [*helper_defs, *functions, MAIN_BLOCK]:
            out += ["", "", *chunk]
        body = "\n".join(out) + "\n"
        header = f"# Generated by Gingerbread from {source_name} · sha256:{header_hash(body)}\n{EDIT_NOTE}\n"
        return header + body

    def function(self, header: str, scope: str, write_body) -> list[str]:
        self.scope = scope
        self.w = _Writer()
        self.w.line(header)
        with self.w.block():
            write_body()
        return self.w.lines

    def shared_names(self) -> str:
        return ", ".join(self.checked.py(ast.SHARED_SCOPE, name) for name in self.checked.shared_names)

    def parse_function(self) -> list[str]:
        def body() -> None:
            self.nested_recipes()
            self.block(self.program.shared)
            names = self.shared_names()
            self.w.line(f"return {names}" if names else "return None")

        return self.function("def parse(lines):", ast.SHARED_SCOPE, body)

    def part_function(self, number: int) -> list[str]:
        part = self.program.part(number)

        def body() -> None:
            if part is None:
                self.w.line("return None")
                return
            names = self.shared_names()
            if names:
                self.w.line(f"{names} = parse(lines)")
            self.nested_recipes()
            self.block(part.body)

        return self.function(f"def part{number}(lines):", ast.part_scope(number), body)

    # --- recipes (spec: Code generation rules -> Recipes) ---

    def nested_recipes(self) -> None:
        """Every recipe the current function needs, as nested defs in dependency order.

        Each def has its header comment above it (above the decorator for `remembering`), and one blank
        line follows each def, so there is one between nested defs and one after the last.
        """
        outer = self.scope
        for recipe in self.checked.recipes_for(outer):
            self.comment(recipe)
            if recipe.remembering:
                self.imports.add("import functools")
                self.w.line("@functools.cache")
            self.scope = ast.recipe_scope(recipe.name)
            params = ", ".join(self.name(param.name, recipe.line) for param in recipe.params)
            self.w.line(f"def {self.checked.recipe_py(recipe.name)}({params}):")
            with self.w.block():
                self.block(recipe.body)
            self.scope = outer
            self.w.lines.append("")

    def stmt_Report(self, node: ast.Report) -> None:
        self.w.line("return None" if node.value is None else f"return {self.expr(node.value).text}")

    def stmt_ExprStmt(self, node: ast.ExprStmt) -> None:
        self.w.line(self.expr(node.call).text)

    # --- statements ---

    def block(self, body) -> None:
        for stmt in body:
            self.stmt(stmt)

    def comment(self, node: ast.Node) -> None:
        self.w.line(f"# [L{node.line}] {node.sentence}")

    def stmt(self, node: ast.Stmt) -> None:
        method = getattr(self, "stmt_" + type(node).__name__, None)
        if method is None:
            raise _not_yet(node)
        if not isinstance(node, ast.Note):
            self.comment(node)
        method(node)

    def stmt_Note(self, node: ast.Note) -> None:
        self.w.line(f"# {node.text}" if node.text else "#")

    def stmt_Unwrap(self, node: ast.Unwrap) -> None:
        self.w.line(f"{self.name(node.name)} = {self.unwrap_text(node.format)}")

    def unwrap_text(self, fmt: Format) -> str:
        if fmt == Format.TEXT:
            return '"".join(lines).rstrip("\\n")'
        if fmt == Format.LINES:
            return '[line.rstrip("\\n") for line in lines]'
        if fmt == Format.BLOCKS:
            self.helpers.add("split_blocks")
            return "split_blocks(lines)"
        if fmt == Format.NUMBERS:
            self.imports.add("import re")
            return f'[int(x) for x in re.findall({NUMBERS_RE}, "".join(lines))]'
        if fmt == Format.NUMBER_LINES:
            self.helpers.add("ints")
            return "[ints(line) for line in lines]"
        return '[list(line.rstrip("\\n")) for line in lines if line.strip()]'

    def assign(self, name: str, value: ast.Expr) -> None:
        self.w.line(f"{self.name(name)} = {self.expr(value).text}")

    def stmt_Let(self, node: ast.Let) -> None:
        self.assign(node.name, node.value)

    def stmt_Assign(self, node: ast.Assign) -> None:
        self.assign(node.name, node.value)

    def stmt_Reassign(self, node: ast.Reassign) -> None:
        self.assign(node.name, node.value)

    def stmt_IndexAssign(self, node: ast.IndexAssign) -> None:
        target = self.index(node.target, node.key, node).text
        self.w.line(f"{target} = {self.expr(node.value).text}")

    def stmt_Update(self, node: ast.Update) -> None:
        symbol = {"increase": "+=", "decrease": "-=", "multiply": "*="}[node.op]
        amount = self.expr(node.amount).text if node.amount is not None else "1"
        self.w.line(f"{self.expr(node.target).text} {symbol} {amount}")

    def stmt_Unpack(self, node: ast.Unpack) -> None:
        names = ", ".join(self.name(n) for n in node.names)
        self.w.line(f"{names} = {self.expr(node.value).text}")

    def stmt_Swap(self, node: ast.Swap) -> None:
        a, b = self.name(node.first), self.name(node.second)
        self.w.line(f"{a}, {b} = {b}, {a}")

    # collections (kinds from the checker; see spec Built-in data structures)

    def stmt_Create(self, node: ast.Create) -> None:
        kind = node.kind
        if kind not in CREATABLE:
            raise self.kind_error(node, "creating", node.name, kind)
        if node.priority is not None and kind != Kind.WORKSHOP:
            raise GingerbreadError(node.line, f"`with priority` only works for a workshop, not a {kind}")
        if node.default is not None and kind != Kind.LEDGER:
            raise GingerbreadError(node.line, f"`with default` only works for a ledger, not a {kind}")
        if kind == Kind.WORKSHOP:
            self.create_workshop(node)
            return
        items = ", ".join(_paren(self.expr(item), COND) for item in node.items)
        if kind in (Kind.LIST, Kind.SACK):
            value = f"[{items}]"
        elif kind in (Kind.CHIMNEY, Kind.GARLAND):
            self.imports.add("from collections import deque")
            value = f"deque([{items}])" if node.items else "deque()"
        elif kind == Kind.FAMILY:
            self.helpers.add("Family")
            value = f"Family([{items}])" if node.items else "Family()"
        elif kind == Kind.ROADS:
            if node.items:
                raise GingerbreadError(
                    node.line, f"a map of roads cannot hold items; write `Add a road from A to B to {node.name}.`"
                )
            self.imports.add("from collections import defaultdict")
            value = "defaultdict(dict)"
        elif kind == Kind.SPAN:
            if len(node.items) != 2:
                count = len(node.items)
                raise GingerbreadError(node.line, f"a span holds exactly two numbers (low and high), not {count}")
            value = f"({items})"
        elif kind == Kind.STOCKING:
            value = f"{{{items}}}" if node.items else "set()"
        elif kind == Kind.TALLY:
            self.imports.add("from collections import Counter")
            value = f"Counter([{items}])" if node.items else "Counter()"
        else:
            if node.items:
                raise GingerbreadError(
                    node.line, f"a ledger cannot hold items; write `{node.name} at KEY is now VALUE.` instead"
                )
            value = self.ledger_value(node.default)
        self.w.line(f"{self.name(node.name)} = {value}")

    def create_workshop(self, node: ast.Create) -> None:
        """`[]`, or `[(p, next(TIE), x), …]` (heapified when it holds several items)."""
        name = self.name(node.name)
        if not node.items:
            if node.priority is not None:
                raise GingerbreadError(node.line, "`with priority` needs items: `… holds X with priority P.`")
            self.w.line(f"{name} = []")
            return
        if node.priority is None:
            raise GingerbreadError(node.line, f"items in the workshop {node.name} need `with priority P`")
        entries = ", ".join(self.workshop_entry(item, node.priority) for item in node.items)
        self.w.line(f"{name} = [{entries}]")
        if len(node.items) > 1:
            self.imports.add("import heapq")
            self.w.line(f"heapq.heapify({name})")

    def workshop_entry(self, value: ast.Expr, priority: ast.Expr) -> str:
        """`(p, next(TIE), x)`: the TIE counter keeps equal priorities from comparing the items."""
        self.helpers.add("TIE")
        return f"({_paren(self.expr(priority), COND)}, next(TIE), {_paren(self.expr(value), COND)})"

    def ledger_value(self, default: ast.Expr | None) -> str:
        if default is None:
            return "{}"
        self.imports.add("from collections import defaultdict")
        if isinstance(default, ast.Int) and default.value == 0:
            return "defaultdict(int)"
        if isinstance(default, ast.List) and not default.items:
            return "defaultdict(list)"
        return f"defaultdict(lambda: {self.expr(default).text})"

    def stmt_Put(self, node: ast.Put) -> None:
        verb = "Put … at the front of" if node.end == "front" else "Put … into"
        kind = self.collection_kind(node, verb, node.target)
        if node.priority is not None and kind != Kind.WORKSHOP:
            raise GingerbreadError(node.line, f"`with priority` only works for a workshop, not a {kind}")
        target, value = self.name(node.target), self.expr(node.value).text
        if kind == Kind.WORKSHOP and node.end == "back":
            if node.priority is None:
                raise GingerbreadError(
                    node.line, f"{node.target} is a workshop: write `Put X into {node.target} with priority P.`"
                )
            self.imports.add("import heapq")
            self.w.line(f"heapq.heappush({target}, {self.workshop_entry(node.value, node.priority)})")
        elif kind == Kind.LIST and node.end == "front":
            self.w.line(f"{target}.insert(0, {value})")
        elif kind in (Kind.CHIMNEY, Kind.GARLAND) and node.end == "front":
            self.w.line(f"{target}.appendleft({value})")
        elif kind in (Kind.LIST, Kind.SACK, Kind.CHIMNEY, Kind.GARLAND) and node.end == "back":
            self.w.line(f"{target}.append({value})")
        elif kind == Kind.STOCKING and node.end == "back":
            self.w.line(f"{target}.add({value})")
        else:
            raise self.kind_error(node, verb, node.target, kind)

    def stmt_Take(self, node: ast.Take) -> None:
        verb = "Take … from" if node.end == "natural" else f"Take … from the {node.end} of"
        kind = self.collection_kind(node, verb, node.source)
        source, name = self.name(node.source), self.name(node.name)
        if node.priority_name is not None and kind != Kind.WORKSHOP:
            raise GingerbreadError(node.line, f"only a workshop has priorities, not a {kind} ({node.source})")
        if kind == Kind.WORKSHOP and node.end == "natural":
            self.imports.add("import heapq")
            priority = self.name(node.priority_name) if node.priority_name is not None else "_"
            self.w.line(f"{priority}, _, {name} = heapq.heappop({source})")
        elif kind == Kind.SACK and node.end in ("natural", "back"):
            self.w.line(f"{name} = {source}.pop()")
        elif kind == Kind.SACK:
            self.w.line(f"{name} = {source}.pop(0)")
        elif kind in (Kind.CHIMNEY, Kind.GARLAND) and node.end in ("natural", "front"):
            self.w.line(f"{name} = {source}.popleft()")
        elif kind in (Kind.CHIMNEY, Kind.GARLAND):
            self.w.line(f"{name} = {source}.pop()")
        else:
            raise self.kind_error(node, verb, node.source, kind)

    def stmt_Remove(self, node: ast.Remove) -> None:
        kind = self.collection_kind(node, "Remove", node.source)
        source, value = self.name(node.source), self.expr(node.value).text
        if kind in (Kind.LIST, Kind.SACK, Kind.CHIMNEY, Kind.GARLAND):
            self.w.line(f"{source}.remove({value})")
        elif kind == Kind.STOCKING:
            self.w.line(f"{source}.discard({value})")
        elif kind in KEYED:
            self.w.line(f"del {source}[{value}]")
        else:
            raise self.kind_error(node, "Remove", node.source, kind)

    def stmt_Count(self, node: ast.Count) -> None:
        kind = self.collection_kind(node, "Count", node.target)
        if kind != Kind.TALLY:
            raise self.kind_error(node, "Count", node.target, kind)
        self.w.line(f"{self.name(node.target)}[{self.expr(node.value).text}] += 1")

    def stmt_AddTo(self, node: ast.AddTo) -> None:
        kind = self.collection_kind(node, "Add … to … in", node.target)
        if kind not in KEYED:
            raise self.kind_error(node, "Add … to … in", node.target, kind)
        key, amount = self.expr(node.key).text, self.expr(node.amount).text
        self.w.line(f"{self.name(node.target)}[{key}] += {amount}")

    # garland, family and map of roads (the checker makes sure each verb gets its kind)

    def stmt_Rotate(self, node: ast.Rotate) -> None:
        self.w.line(f"{self.name(node.target)}.rotate({self.expr(node.amount).text})")

    def stmt_Join(self, node: ast.Join) -> None:
        self.w.line(self.call(f"{self.name(node.family)}.join", node.first, node.second).text)

    def stmt_AddRoad(self, node: ast.AddRoad) -> None:
        """`r[a][b] = n`, then `r[b][a] = n` both ways, or else `r.setdefault(b, {})`, so that every
        place is a key of the map (`the places of r` and the default moves of a search rely on it)."""
        roads = self.name(node.roads)
        a, b = self.expr(node.source).text, self.expr(node.dest).text
        length = self.expr(node.length).text if node.length is not None else "1"
        self.w.line(f"{roads}[{a}][{b}] = {length}")
        if node.both_ways:
            self.w.line(f"{roads}[{b}][{a}] = {length}")
        else:
            self.w.line(f"{roads}.setdefault({b}, {{}})")

    # control flow

    def stmt_If(self, node: ast.If) -> None:
        """`if`/`elif`/`else`. A branch whose condition is `E matches "PAT"` (alone or in an `and` chain)
        binds the pattern's names at the top of its block, from the match object (spec: Strings).

        The first branch with a lone pattern condition reads `match = re.fullmatch(…)` then `if match:`;
        an `elif` or an `and` chain binds the match object inline: `elif match := re.fullmatch(…):`.
        """
        for i, branch in enumerate(node.branches):
            if i > 0:
                self.comment(branch)
            keyword_ = "if" if i == 0 else "elif"
            matches = _and_chain_matches(branch.cond)
            variables = [MATCH if k == 0 else f"{MATCH}_{k + 1}" for k in range(len(matches))]
            if i == 0 and matches and branch.cond is matches[0]:
                self.w.line(f"{MATCH} = {self.regex_call('fullmatch', branch.cond.pattern, branch.cond.subject)}")
                self.w.line(f"if {MATCH}:")
            else:
                self.match_vars = {id(m): "" for m in _and_chain_matches(branch.cond, unbound=True)}
                self.match_vars.update({id(m): var for m, var in zip(matches, variables)})
                try:
                    self.w.line(f"{keyword_} {self.expr(branch.cond).text}:")
                finally:
                    self.match_vars = {}
            with self.w.block():
                for match, variable in zip(matches, variables):
                    self.bind_captures(match.names, variable)
                self.block(branch.body)
        if node.otherwise is not None:
            self.comment(node.otherwise)
            self.w.line("else:")
            with self.w.block():
                self.block(node.otherwise.body)

    def loop(self, header: str, body) -> None:
        self.w.line(header + ":")
        with self.w.block():
            self.block(body)

    def stmt_While(self, node: ast.While) -> None:
        cond = self.expr(node.cond)
        text = _not(cond).text if node.negate else cond.text
        self.loop(f"while {text}", node.body)

    def stmt_ForEach(self, node: ast.ForEach) -> None:
        names = ", ".join(self.name(n) for n in node.names)
        source = self.iteration(node.names, node.iterable, LAMBDA)
        if node.index_name is not None:
            if len(node.names) > 1:
                names = f"({names})"
            self.loop(f"for {self.name(node.index_name)}, {names} in enumerate({source})", node.body)
        else:
            self.loop(f"for {names} in {source}", node.body)

    def stmt_ForFromTo(self, node: ast.ForFromTo) -> None:
        start, stop = self.expr(node.start).text, self.expr(node.stop)
        if node.descending:
            limit = _binary("sub", stop, Code("1")).text
            self.loop(f"for {self.name(node.name)} in range({start}, {limit}, -1)", node.body)
        else:
            limit = _binary("add", stop, Code("1")).text
            self.loop(f"for {self.name(node.name)} in range({start}, {limit})", node.body)

    def stmt_ForBelow(self, node: ast.ForBelow) -> None:
        self.loop(f"for {self.name(node.name)} in range({self.expr(node.limit).text})", node.body)

    def stmt_Repeat(self, node: ast.Repeat) -> None:
        if node.count is None:
            self.loop("while True", node.body)
        else:
            self.loop(f"for _ in range({self.expr(node.count).text})", node.body)

    # combinatoric loops (spec: Built-in algorithms -> Other algorithms)

    def itertools_loop(self, names, func: str, args: list[str], body) -> None:
        self.imports.add("import itertools")
        targets = ", ".join(self.name(n) for n in names)
        self.loop(f"for {targets} in itertools.{func}({', '.join(args)})", body)

    def arg(self, expr: ast.Expr) -> str:
        return _paren(self.expr(expr), COND)

    def stmt_ForPairs(self, node: ast.ForPairs) -> None:
        self.itertools_loop(node.names, "combinations", [self.arg(node.source), "2"], node.body)

    def stmt_ForGroups(self, node: ast.ForGroups) -> None:
        self.itertools_loop([node.name], "combinations", [self.arg(node.source), self.arg(node.size)], node.body)

    def stmt_ForOrders(self, node: ast.ForOrders) -> None:
        self.itertools_loop([node.name], "permutations", [self.arg(node.source)], node.body)

    def stmt_ForChoices(self, node: ast.ForChoices) -> None:
        args = [self.arg(node.source), f"repeat={self.arg(node.size)}"]
        self.itertools_loop([node.name], "product", args, node.body)

    def stmt_ForProduct(self, node: ast.ForProduct) -> None:
        self.itertools_loop(node.names, "product", [self.arg(source) for source in node.sources], node.body)

    def stmt_ForWindows(self, node: ast.ForWindows) -> None:
        self.loop(f"for {self.name(node.name)} in {self.windows(node.source, node.size)}", node.body)

    # loops over states (spec: Built-in algorithms -> Loops over states; the code MUST match)

    def stmt_RepeatUntilStable(self, node: ast.RepeatUntilStable) -> None:
        name = self.name(node.name, node.line)
        self.w.line(f"{name}_before = None")
        self.w.line(f"while {name} != {name}_before:")
        with self.w.block():
            self.w.line(f"{name}_before = {self.snapshot(node.name)}")
            self.block(node.body)

    def snapshot(self, name: str) -> str:
        """A copy of NAME by kind: rows of a floorplan, `.copy()` of a collection, a value that is
        always an int, string, bool or tuple as it is, and `copy.deepcopy` for anything else."""
        kind, py = self.name_kind(name), self.name(name)
        if kind == Kind.FLOORPLAN:
            return f"[row[:] for row in {py}]"
        if kind in SHALLOW_COPY:
            return f"{py}.copy()"
        if kind == Kind.SPAN or name in self.hashable_names(self.scope):
            return py
        self.imports.add("import copy")
        return f"copy.deepcopy({py})"

    def stmt_RepeatSkippingCycles(self, node: ast.RepeatSkippingCycles) -> None:
        self.helpers.add("freeze")
        p = self.name(node.name, node.line)
        n = self.expr(node.count)
        lines = [
            f"{p}_seen = {{}}",
            f"{p}_i = 0",
            f"while {_binary('lt', Code(f'{p}_i'), n).text}:",
            f"    {p}_key = freeze({p})",
            f"    if {p}_seen is not None and {p}_key in {p}_seen:",
            f"        {p}_cycle = {p}_i - {p}_seen[{p}_key]",
            f"        {p}_i += ({_binary('sub', n, Code(f'{p}_i')).text}) // {p}_cycle * {p}_cycle",
            f"        {p}_seen = None",
            "        continue",
            f"    if {p}_seen is not None:",
            f"        {p}_seen[{p}_key] = {p}_i",
            f"    {p}_i += 1",
        ]
        for text in lines[:3]:
            self.w.line(text)
        with self.w.block():
            for text in lines[3:]:
                self.w.line(text.removeprefix("    "))
            self.block(node.body)

    def stmt_Stop(self, node: ast.Stop) -> None:
        self.w.line("break")

    def stmt_Skip(self, node: ast.Skip) -> None:
        self.w.line("continue")

    # output

    def stmt_Answer(self, node: ast.Answer) -> None:
        if self.scope == ast.SHARED_SCOPE:
            raise GingerbreadError(node.line, "Santa only receives a star inside `Part one:` or `Part two:`")
        self.w.line(f"return {self.expr(node.value).text}")

    def stmt_Whisper(self, node: ast.Whisper) -> None:
        self.w.line(f"print({', '.join(self.expr(v).text for v in node.values)})")

    def stmt_Show(self, node: ast.Show) -> None:
        self.helpers.add("show")
        self.w.line(f"show({self.name(node.name)})")

    # --- search (spec: Built-in algorithms -> Search, Emitted loops) ---

    def stmt_Search(self, node: ast.Search) -> None:
        for note in node.notes:
            self.stmt_Note(note)
        self.search(node)

    def stmt_ShortestWay(self, node: ast.ShortestWay) -> None:
        """Exactly the code of the long form; its one comment (written by `stmt`) stands for all."""
        self.search(expand_shortest_way(node))

    def stmt_GoTo(self, node: ast.GoTo) -> None:
        if not self.go_to_fields:
            raise GingerbreadError(node.line, "`Go to …` only belongs inside `The next states are:` of a search")
        values = [self.expr(value) for value in node.values]
        if len(values) == 1:
            self.w.line(f"yield {values[0].text}")
        else:
            self.w.line(f"yield ({', '.join(_paren(v, COND) for v in values)})")

    def sub_comment(self, node: ast.Node | None) -> None:
        """The `# [Ln]` comment of a search sub-sentence (none for the short form's made-up ones)."""
        if node is not None and node.sentence:
            self.comment(node)

    def nested_def(self, name: str, params: str, write_body, decorator: str | None = None) -> None:
        """A nested def; one blank line follows it (between nested defs and after the last)."""
        if decorator is not None:
            self.w.line(decorator)
        self.w.line(f"def {name}({params}):")
        with self.w.block():
            write_body()
        self.w.lines.append("")

    def search(self, node: ast.Search) -> None:
        """The nested functions of the sub-sentences, `NAME_starts`, then the loop of the goal kind."""
        outer = self.scope
        inner = ast.search_scope(outer, node.name)
        p = self.name(node.name, node.line)
        fields = search_fields(node)
        params = ", ".join(self.checked.py(inner, field) for field in fields)
        star = "*" if len(fields) > 1 else ""
        default_roads = node.next_states is None and self.expr_kind(node.space) == Kind.ROADS
        roads = self.grid(node.space) if default_roads else None

        self.scope = inner
        self.sub_comment(node.state)
        if node.next_states is not None:
            self.sub_comment(node.next_states)
            self.go_to_fields.append(len(fields))
            self.nested_def(f"{p}_next_states", params, lambda: self.block(node.next_states.body))
            self.go_to_fields.pop()
        elif roads is not None:  # map of roads default: the places its roads lead to
            moves = f"yield from {roads}[{params}]"
            self.nested_def(f"{p}_next_states", params, lambda: self.w.line(moves))
        else:  # grid default: the neighbors of the place
            self.helpers.add("neighbors4")
            space = self.grid(node.space)
            neighbors = f"yield from neighbors4({space}, {params})"
            self.nested_def(f"{p}_next_states", params, lambda: self.w.line(neighbors))
        if node.cost is not None:
            self.sub_comment(node.cost)
            cost = self.expr(node.cost.value).text
            self.nested_def(f"{p}_step_cost", params, lambda: self.w.line(f"return {cost}"))
        allowed = []
        if node.only_where is not None:
            self.sub_comment(node.only_where)
            allowed.append(self.expr(node.only_where.cond))
        if node.avoiding is not None:
            self.sub_comment(node.avoiding)
            place = self.checked.py(inner, avoiding_field(fields))
            cell = Code(f"{self.grid(node.space)}[{place}[0]][{place}[1]]")
            allowed.append(_binary("ne", cell, Code(_pystr(node.avoiding.text))))
        if allowed:
            cond = allowed[0] if len(allowed) == 1 else _binary("and", *allowed)
            self.nested_def(f"{p}_allowed", params, lambda: self.w.line(f"return {cond.text}"))
        if node.stop_when is not None:
            self.sub_comment(node.stop_when)
            goal = self.expr(node.stop_when.cond).text
            self.nested_def(f"{p}_is_goal", params, lambda: self.w.line(f"return {goal}"))
        if node.guess is not None:
            self.sub_comment(node.guess)
            guess = self.expr(node.guess.value).text
            self.nested_def(f"{p}_guess", params, lambda: self.w.line(f"return {guess}"))
        self.scope = outer

        for start in node.starts:
            self.sub_comment(start)
        starts = []
        for start in node.starts:
            values = [self.expr(value) for value in start.values]
            starts.append(values[0].text if len(values) == 1 else f"({', '.join(_paren(v, COND) for v in values)})")
        self.w.line(f"{p}_starts = [{', '.join(starts)}]")

        loop = _SearchLoop(p, star, bool(allowed), node, roads)
        if node.goal == ast.GoalKind.EVERY_REACHABLE:
            self.imports.add("from collections import deque")
            lines = loop.flood_fill()
        elif node.goal == ast.GoalKind.EVERY_WAY:
            self.imports.add("import functools")
            lines = loop.every_way()
        elif node.goal == ast.GoalKind.SHORTEST and node.cost is None:
            self.imports.add("from collections import deque")
            lines = loop.bfs()
        else:
            self.imports.add("import heapq")
            self.helpers.add("TIE")
            lines = loop.dijkstra()
        for text in lines:
            if text:
                self.w.line(text)
            else:
                self.w.lines.append("")

    def expr_PathOf(self, node: ast.PathOf) -> Code:
        return Code(f"{self.name(node.name, node.line)}_path")

    def expr_Neighbors(self, node: ast.Neighbors) -> Code:
        helper = "neighbors8" if node.eight else "neighbors4"
        self.helpers.add(helper)
        return self.call(helper, node.grid, node.place)

    # --- names and kinds ---

    def name(self, name: str, line: int | None = None) -> str:
        try:
            return self.checked.py(self.scope, name)
        except KeyError:
            raise GingerbreadError(line or 0, f"I don't know the name {name}") from None

    def name_kind(self, name: str) -> Kind:
        try:
            return self.checked.kind(self.scope, name)
        except KeyError:
            return Kind.UNKNOWN

    def expr_kind(self, expr: ast.Expr) -> Kind:
        """Kind of an expression when it is known statically, else Kind.UNKNOWN."""
        if isinstance(expr, ast.Name):
            return self.name_kind(expr.name)
        if isinstance(expr, ast.AsKind):
            return expr.kind
        if isinstance(expr, ast.BinOp) and expr.op in ("intersect", "union", "difference"):
            return Kind.STOCKING
        if isinstance(expr, ast.SpanRange):
            return Kind.SPAN
        if isinstance(expr, (ast.Flipped, ast.Columns, ast.Turned, ast.Copy)):  # mirrors the checker
            inner = expr.grid if isinstance(expr, (ast.Flipped, ast.Columns)) else expr.operand
            if self.expr_kind(inner) == Kind.FLOORPLAN:
                return Kind.FLOORPLAN
        return Kind.UNKNOWN

    def collection_kind(self, node: ast.Node, verb: str, name: str) -> Kind:
        """Kind of the collection a kind-dependent verb works on; errors for unknown or later kinds."""
        kind = self.name_kind(name)
        if kind == Kind.UNKNOWN:
            raise GingerbreadError(
                node.line,
                f"`{verb}` depends on what {name} is. Tell me what {name} is, "
                f"e.g. `A list called {name}.` or `Let {name} be … as a stocking.`",
            )
        if kind not in COLLECTIONS:
            raise self.kind_error(node, verb, name, kind)
        return kind

    def kind_error(self, node: ast.Node, verb: str, name: str, kind: Kind) -> GingerbreadError:
        if kind in KIND_MILESTONE:
            return GingerbreadError(node.line, f"`{verb}` on a {kind} ({name}) comes in {KIND_MILESTONE[kind]}")
        return GingerbreadError(node.line, f"`{verb}` does not work on {name}, which is a {kind}")

    def is_text(self, expr: ast.Expr) -> bool:
        """True if `expr` is statically known to be a string (for `read as`)."""
        if isinstance(expr, ast.Str):
            return True
        if isinstance(expr, ast.StringOp):
            return expr.op in ("trim", "replace", "join")
        if isinstance(expr, ast.Conversion):
            return expr.op == "text"
        if isinstance(expr, ast.Name):
            unwrap = self.program.unwrap
            rebound = self.scope != ast.SHARED_SCOPE and (self.scope, expr.name) in self.checked.kinds
            return unwrap is not None and unwrap.format == Format.TEXT and unwrap.name == expr.name and not rebound
        return False

    # --- expressions ---

    def expr(self, node: ast.Expr) -> Code:
        method = getattr(self, "expr_" + type(node).__name__, None)
        if method is None:
            raise _not_yet(node, f"`{type(node).__name__}` in `{node.sentence}`")
        return method(node)

    def call(self, func: str, *args: ast.Expr | Code) -> Code:
        texts = [_paren(a if isinstance(a, Code) else self.expr(a), COND) for a in args]
        return Code(f"{func}({', '.join(texts)})")

    def method(self, target: ast.Expr, name: str, *args: ast.Expr | Code) -> Code:
        return self.call(f"{_paren(self.expr(target), ATOM)}.{name}", *args)

    def lambda_key(self, key: ast.Expr) -> str:
        return f"key=lambda it: {self.expr(key).text}"

    def iteration(self, names, iterable: ast.Expr, min_prec: int) -> str:
        """The iterable of a loop or comprehension: `.items()` for a ledger/tally with two names."""
        code = self.expr(iterable)
        if len(names) == 2 and self.expr_kind(iterable) in PAIRED:
            return f"{_paren(code, ATOM)}.items()"
        return _paren(code, min_prec)

    def comprehension(self, element: str, names, iterable: ast.Expr, where: ast.Expr | None) -> str:
        targets = ", ".join(self.name(n) for n in names)
        text = f"{element} for {targets} in {self.iteration(names, iterable, OR)}"
        if where is not None:
            text += f" if {_paren(self.expr(where), OR)}"
        return text

    # atoms

    def expr_Name(self, node: ast.Name) -> Code:
        return Code(self.name(node.name, node.line))

    def expr_Int(self, node: ast.Int) -> Code:
        return Code(str(node.value), UNARY if node.value < 0 else ATOM)

    def expr_Str(self, node: ast.Str) -> Code:
        return Code(_pystr(node.value))

    def expr_Bool(self, node: ast.Bool) -> Code:
        return Code("True" if node.value else "False")

    def expr_Nothing(self, node: ast.Nothing) -> Code:
        return Code("None")

    def expr_It(self, node: ast.It) -> Code:
        return Code("it")

    def expr_Tuple(self, node: ast.Tuple) -> Code:
        items = [_paren(self.expr(item), COND) for item in node.items]
        return Code(f"({items[0]},)" if len(items) == 1 else f"({', '.join(items)})")

    def expr_List(self, node: ast.List) -> Code:
        return Code(f"[{', '.join(_paren(self.expr(item), COND) for item in node.items)}]")

    def expr_Call(self, node: ast.Call) -> Code:
        """`count_paths(start, goal)`; a remembering recipe gets `freeze(…)` around unhashable arguments."""
        recipe = self.checked.recipe(node.recipe)
        args = []
        for arg in node.args:
            text = _paren(self.expr(arg), COND)
            if recipe.remembering and not self.hashable(arg):
                self.helpers.add("freeze")
                text = f"freeze({text})"
            args.append(text)
        return Code(f"{self.checked.recipe_py(node.recipe)}({', '.join(args)})")

    def hashable(self, expr: ast.Expr) -> bool:
        """True if `expr` is statically hashable as it is (an int, string, bool or a tuple of those)."""
        return _hashable(expr, self.hashable_names(self.scope))

    def hashable_names(self, scope: str) -> frozenset[str]:
        """Names that always hold an int, string, bool or tuple of those in the function for `scope`.

        A part sees the hashable shared names it does not rebind. A recipe sees the shared names that
        are hashable in `parse` and in every part (it may be nested in any of them), and a remembering
        recipe also its parameters, which every call site froze already.
        """
        if scope in self.hashable_cache:
            return self.hashable_cache[scope]
        if "/search:" in scope:
            return frozenset()  # names of the search's nested functions: not analysed (yet)
        if scope.startswith("recipe:"):
            recipe = self.checked.recipe(scope.removeprefix("recipe:"))
            body = recipe.body
            outer = self.hashable_names(ast.SHARED_SCOPE)
            for part in self.program.parts:
                outer &= self.hashable_names(ast.part_scope(part.number))
            if recipe.remembering:
                outer |= {param.name for param in recipe.params}
        elif scope == ast.SHARED_SCOPE:
            body, outer = self.program.shared, frozenset()
        else:
            part = self.program.part(int(scope.removeprefix("part")))
            body = part.body if part is not None else ()
            outer = self.hashable_names(ast.SHARED_SCOPE)
        names = _hashable_names(body, outer)
        self.hashable_cache[scope] = names
        return names

    # operators

    def expr_BinOp(self, node: ast.BinOp) -> Code:
        if node.op == "within":
            self.span_operand(node, node.right, "`is within`")
            low, high = self.span_bounds(node.right)
            value = _paren(self.expr(node.left), CMP + 1)
            return Code(f"{_paren(low, CMP + 1)} <= {value} <= {_paren(high, CMP + 1)}", CMP)
        return _binary(node.op, self.expr(node.left), self.expr(node.right))

    def expr_UnaryOp(self, node: ast.UnaryOp) -> Code:
        operand = self.expr(node.operand)
        if node.op == "neg":
            return _neg(operand)
        if node.op == "not":
            return _not(operand)
        size = Code(f"len({_paren(operand, COND)})")
        return _binary("eq" if node.op == "empty" else "gt", size, Code("0"))

    def expr_Between(self, node: ast.Between) -> Code:
        low, value, high = (_paren(self.expr(e), CMP + 1) for e in (node.low, node.value, node.high))
        return Code(f"{low} <= {value} <= {high}", CMP)

    def expr_Conditional(self, node: ast.Conditional) -> Code:
        then = _paren(self.expr(node.then), OR)
        cond = _paren(self.expr(node.cond), OR)
        otherwise = _paren(self.expr(node.otherwise), COND)
        return Code(f"{then} if {cond} else {otherwise}", COND)

    # postfix forms

    def index(self, target: ast.Expr, key: ast.Expr, node: ast.Node) -> Code:
        """`target[key]`, or `grid[r][c]` for a floorplan place."""
        kind = self.expr_kind(target)
        if kind == Kind.STOCKING:
            raise GingerbreadError(node.line, "`at` does not work on a stocking (a set has no positions)")
        base = _paren(self.expr(target), ATOM)
        if kind == Kind.FLOORPLAN:
            if isinstance(key, ast.Tuple) and len(key.items) == 2:
                row, col = (_paren(self.expr(item), COND) for item in key.items)
            else:
                place = _paren(self.expr(key), ATOM)
                row, col = f"{place}[0]", f"{place}[1]"
            return Code(f"{base}[{row}][{col}]")
        return Code(f"{base}[{self.expr(key).text}]")

    def expr_Index(self, node: ast.Index) -> Code:
        return self.index(node.target, node.key, node)

    def expr_Sorted(self, node: ast.Sorted) -> Code:
        args = [_paren(self.expr(node.source), COND)]
        if node.key is not None:
            args.append(self.lambda_key(node.key))
        if node.descending:
            args.append("reverse=True")
        return Code(f"sorted({', '.join(args)})")

    def expr_Reversed(self, node: ast.Reversed) -> Code:
        return Code(f"list({self.call('reversed', node.source).text})")

    def expr_PairedWith(self, node: ast.PairedWith) -> Code:
        return Code(f"list({self.call('zip', node.left, node.right).text})")

    def expr_WithoutItem(self, node: ast.WithoutItem) -> Code:
        source = _paren(self.expr(node.source), ATOM)
        index = self.expr(node.index)
        after = _binary("add", index, Code("1")).text
        return Code(f"{source}[:{index.text}] + {source}[{after}:]", ADD)

    def expr_ReadAsFormat(self, node: ast.ReadAsFormat) -> Code:
        source = self.expr(node.source)
        fmt = node.format
        if self.is_text(node.source):
            if fmt == Format.TEXT:
                return source
            if fmt == Format.NUMBERS:
                self.imports.add("import re")
                return Code(f"[int(x) for x in re.findall({NUMBERS_RE}, {_paren(source, COND)})]")
            block = Code(f"{_paren(source, ATOM)}.splitlines()")
        else:
            block = source
        if fmt == Format.TEXT:
            return Code(f'"\\n".join({_paren(block, COND)})')
        if fmt == Format.LINES:
            return Code(f"list({_paren(block, COND)})")
        if fmt == Format.BLOCKS:
            self.helpers.add("split_blocks")
            return Code(f"split_blocks({_paren(block, COND)})")
        if fmt == Format.NUMBERS:
            self.imports.add("import re")
            return Code(f'[int(x) for x in re.findall({NUMBERS_RE}, "\\n".join({_paren(block, COND)}))]')
        if fmt == Format.NUMBER_LINES:
            self.helpers.add("ints")
            return Code(f"[ints(line) for line in {_paren(block, OR)}]")
        return Code(f"[list(line) for line in {_paren(block, OR)} if line.strip()]")

    # string patterns (spec: Usage manual -> Strings)

    def regex_call(self, func: str, pattern: str, source: ast.Expr | Code) -> str:
        """`re.fullmatch(r"…", s)` or `re.finditer(r"…", s)` for a pattern (see `pattern_regex`)."""
        self.imports.add("import re")
        code = source if isinstance(source, Code) else self.expr(source)
        regex = pattern_regex(pattern, scanning=func == "finditer")
        return f're.{func}(r"{regex}", {_paren(code, COND)})'

    def bind_captures(self, names, match: str) -> None:
        """`a, b = map(cap, match.groups())` (`a = cap(match[1])` for one name; nothing for none)."""
        bound = [self.name(name) for name in bound_names(names)]
        if not bound:
            return
        self.helpers.add("cap")
        if len(bound) == 1:
            self.w.line(f"{bound[0]} = cap({match}[1])")
        else:
            self.w.line(f"{', '.join(bound)} = map(cap, {match}.groups())")

    def expr_Matches(self, node: ast.Matches) -> Code:
        """`bool(re.fullmatch(…))`; in an `If` condition `match := re.fullmatch(…)` (see `stmt_If`)."""
        call = self.regex_call("fullmatch", node.pattern, node.subject)
        variable = self.match_vars.get(id(node))
        if variable:
            return Code(f"{variable} := {call}", LAMBDA)
        if variable == "":  # binds nothing: the match object is truthy enough
            return Code(call)
        return Code(f"bool({call})")

    def expr_EveryMatch(self, node: ast.EveryMatch) -> Code:
        """The capture tuples of all matches; one name gives its values, none the matched texts."""
        call = self.regex_call("finditer", node.pattern, node.source)
        bound = bound_names(node.names)
        if not bound:
            element = f"{MATCH}[0]"
        else:
            self.helpers.add("cap")
            element = f"cap({MATCH}[1])" if len(bound) == 1 else f"tuple(map(cap, {MATCH}.groups()))"
        return Code(f"[{element} for {MATCH} in {call}]")

    def stmt_ForEachMatch(self, node: ast.ForEachMatch) -> None:
        self.w.line(f"for {MATCH} in {self.regex_call('finditer', node.pattern, node.source)}:")
        with self.w.block():
            self.bind_captures(node.names, MATCH)
            self.block(node.body)

    def stmt_ReadAs(self, node: ast.ReadAs) -> None:
        """fullmatch, a ValueError naming the .gb line and the pattern if it fails, then the names."""
        source = self.expr(node.source)
        self.w.line(f"{MATCH} = {self.regex_call('fullmatch', node.pattern, source)}")
        self.w.line(f"if not {MATCH}:")
        with self.w.block():
            self.w.line(f"raise ValueError({self.read_as_message(node, source.text)})")
        self.bind_captures(node.names, MATCH)

    def read_as_message(self, node: ast.ReadAs, source: str) -> str:
        """`f"line 3: {s!r} does not match \\"{{a}},{{b}}\\""` (concatenation if `s` cannot sit in an f-string)."""
        pattern = _pystr(node.pattern)[1:-1]
        if any(ch in source for ch in '"\\{}\n'):
            return f'"line {node.line}: " + repr({source}) + " does not match \\"{pattern}\\""'
        pattern = pattern.replace("{", "{{").replace("}", "}}")
        return f'f"line {node.line}: {{{source}!r}} does not match \\"{pattern}\\""'

    def expr_AsKind(self, node: ast.AsKind) -> Code:
        func = {
            Kind.LIST: "list",
            Kind.SACK: "list",
            Kind.CHIMNEY: "deque",
            Kind.GARLAND: "deque",
            Kind.FAMILY: "Family",
            Kind.SPAN: "tuple",
            Kind.STOCKING: "set",
            Kind.LEDGER: "dict",
            Kind.TALLY: "Counter",
        }.get(node.kind)
        if node.kind == Kind.WORKSHOP:
            raise GingerbreadError(
                node.line, "`as a workshop` needs a priority per item; create a workshop and put items with priorities"
            )
        if func is None:
            raise self.kind_error(node, "as a …", "the value", node.kind)
        if node.kind == Kind.TALLY:
            self.imports.add("from collections import Counter")
        if node.kind in (Kind.CHIMNEY, Kind.GARLAND):
            self.imports.add("from collections import deque")
        if node.kind == Kind.FAMILY:
            self.helpers.add("Family")
        return self.call(func, node.operand)

    # value forms

    def expr_Aggregate(self, node: ast.Aggregate) -> Code:
        func = {"sum": "sum", "product": "math.prod", "least": "min", "greatest": "max"}[node.func]
        if func == "math.prod":
            self.imports.add("import math")
        if node.key is None:
            return self.call(func, node.operand)
        if node.func not in ("least", "greatest"):
            raise GingerbreadError(node.line, f"`by` only works with the least or the greatest, not the {node.func}")
        return Code(f"{func}({_paren(self.expr(node.operand), COND)}, {self.lambda_key(node.key)})")

    def expr_Generator(self, node: ast.Generator) -> Code:
        func = {"sum": "sum", "product": "math.prod", "least": "min", "greatest": "max", "list": "list", "set": "set"}
        if node.agg == "product":
            self.imports.add("import math")
        element = _paren(self.expr(node.element), COND)
        return Code(f"{func[node.agg]}({self.comprehension(element, node.names, node.iterable, node.where)})")

    def expr_Size(self, node: ast.Size) -> Code:
        return self.call("len", node.operand)

    def expr_HowMany(self, node: ast.HowMany) -> Code:
        kind = self.expr_kind(node.source)
        if kind == Kind.TALLY:
            return self.index(node.source, node.item, node)
        if kind in (Kind.STOCKING, Kind.LEDGER):  # unique keys: 0 or 1
            return Code(f"int({_binary('in', self.expr(node.item), self.expr(node.source)).text})")
        return self.method(node.source, "count", node.item)

    def expr_CountWhere(self, node: ast.CountWhere) -> Code:
        return Code(f"sum({self.comprehension('1', node.names, node.iterable, node.cond)})")

    def expr_AnyAll(self, node: ast.AnyAll) -> Code:
        func = "any" if node.quantifier == "any" else "all"
        cond = _paren(self.expr(node.cond), COND)
        return Code(f"{func}({self.comprehension(cond, node.names, node.iterable, None)})")

    def expr_Items(self, node: ast.Items) -> Code:
        stop = _binary("add", self.expr(node.stop), Code("1")).text
        return Code(f"{_paren(self.expr(node.source), ATOM)}[{self.expr(node.start).text}:{stop}]")

    def expr_First(self, node: ast.First) -> Code:
        source = _paren(self.expr(node.source), ATOM)
        if node.count is None:
            return Code(f"{source}[0]")
        return Code(f"{source}[:{self.expr(node.count).text}]")

    def expr_Last(self, node: ast.Last) -> Code:
        source = _paren(self.expr(node.source), ATOM)
        if node.count is None:
            return Code(f"{source}[-1]")
        return Code(f"{source}[{_neg(self.expr(node.count)).text}:]")

    def expr_Rest(self, node: ast.Rest) -> Code:
        return Code(f"{_paren(self.expr(node.source), ATOM)}[1:]")

    def expr_Copy(self, node: ast.Copy) -> Code:
        kind = self.expr_kind(node.operand)
        if node.deep or kind == Kind.FAMILY:  # a family's groups live in its dicts
            self.imports.add("import copy")
            return self.call("copy.deepcopy", node.operand)
        if kind == Kind.FLOORPLAN:
            return Code(f"[row[:] for row in {_paren(self.expr(node.operand), OR)}]")
        if kind in (Kind.UNKNOWN, Kind.SPAN):  # strings and tuples have no .copy()
            self.imports.add("import copy")
            return self.call("copy.copy", node.operand)
        return self.method(node.operand, "copy")

    def expr_MathFunc(self, node: ast.MathFunc) -> Code:
        args = [self.expr(a) for a in node.args]
        if node.func == "absolute":
            return self.call("abs", *args)
        if node.func == "sign":
            x = args[0]
            return _binary("sub", Code(f"({_binary('gt', x, Code('0')).text})"), Code(f"({_binary('lt', x, Code('0')).text})"))
        if node.func == "distance":
            p, q = (_paren(a, ATOM) for a in args)
            return Code(f"abs({p}[0] - {q}[0]) + abs({p}[1] - {q}[1])", ADD)
        self.imports.add("import math")
        if node.func == "sqrt":
            return self.call("math.isqrt", *args)
        func = f"math.{node.func}"
        if len(args) == 1:  # the gcd/lcm of a collection
            return Code(f"{func}(*{_paren(args[0], COND)})")
        return self.call(func, *args)

    def expr_Conversion(self, node: ast.Conversion) -> Code:
        if node.op in ("number_in", "numbers_in"):
            self.helpers.add("ints")
            numbers = self.call("ints", node.operand)
            return Code(f"{numbers.text}[0]") if node.op == "number_in" else numbers
        if node.op == "whole_numbers_in":
            self.imports.add("import re")
            return Code(f'[int(x) for x in re.findall(r"\\d+", {self.arg(node.operand)})]')
        if node.op == "digits":
            return Code(f"[int(c) for c in {self.call('str', node.operand).text}]")
        return self.call("int" if node.op in ("digit", "number_of") else "str", node.operand)

    def expr_StringOp(self, node: ast.StringOp) -> Code:
        op, operands = node.op, node.operands
        if op == "words":
            return self.method(operands[0], "split")
        if op == "characters":
            return self.call("list", operands[0])
        if op == "split":
            return self.method(operands[0], "split", operands[1])
        if op == "join":
            items = _paren(self.expr(operands[0]), OR)
            return Code(f"{_paren(self.expr(operands[1]), ATOM)}.join(str(v) for v in {items})")
        if op == "replace":
            return self.method(operands[0], "replace", operands[1], operands[2])
        if op == "trim":
            return self.method(operands[0], "strip")
        if op == "starts_with":
            return self.method(operands[0], "startswith", operands[1])
        if op == "ends_with":
            return self.method(operands[0], "endswith", operands[1])
        if op == "position":
            return self.method(operands[1], "index", operands[0])
        return _binary("in", self.expr(operands[1]), self.expr(operands[0]))  # contains

    def expr_Windows(self, node: ast.Windows) -> Code:
        return Code(f"list({self.windows(node.source, node.size)})")

    def windows(self, source_expr: ast.Expr, size_expr: ast.Expr) -> str:
        """`zip(*(xs[k:] for k in range(3)))`, with `k_` etc. if the source already uses `k`."""
        source = _paren(self.expr(source_expr), ATOM)
        var = "k"
        while keyword.iskeyword(var) or _mentions(source, var):
            var += "_"
        size = _paren(self.expr(size_expr), COND)
        return f"zip(*({source}[{var}:] for {var} in range({size})))"

    # other algorithms

    def expr_SmallestWhere(self, node: ast.SmallestWhere) -> Code:
        """`smallest_where(lo, hi, lambda n: COND)`: a binary search for the first n where COND holds."""
        self.helpers.add("smallest_where")
        test = f"lambda {self.name(node.name, node.line)}: {self.expr(node.cond).text}"
        return Code(f"smallest_where({self.arg(node.low)}, {self.arg(node.high)}, {test})")

    def expr_PolygonArea(self, node: ast.PolygonArea) -> Code:
        self.helpers.add("polygon_area")
        return self.call("polygon_area", node.points)

    def expr_PolygonInnerPoints(self, node: ast.PolygonInnerPoints) -> Code:
        self.helpers.add("inner_points")
        return self.call("inner_points", node.points)

    def keyed(self, node: ast.Node, operand: ast.Expr, what: str, kinds) -> None:
        kind = self.expr_kind(operand)
        if kind != Kind.UNKNOWN and kind not in kinds:
            raise GingerbreadError(node.line, f"{what} does not work on a {kind}")

    def expr_Keys(self, node: ast.Keys) -> Code:
        self.keyed(node, node.operand, "`the keys of`", KEYED)
        return self.call("list", node.operand)

    def expr_Values(self, node: ast.Values) -> Code:
        self.keyed(node, node.operand, "`the values of`", KEYED)
        return Code(f"list({self.method(node.operand, 'values').text})")

    def expr_Total(self, node: ast.Total) -> Code:
        self.keyed(node, node.operand, "`the total of`", (Kind.TALLY,))
        return self.method(node.operand, "total")

    def expr_MostCommon(self, node: ast.MostCommon) -> Code:
        self.keyed(node, node.tally, "`the N most common in`", (Kind.TALLY,))
        return self.method(node.tally, "most_common", node.count)

    # family and map of roads

    def expr_Related(self, node: ast.Related) -> Code:
        self.keyed(node, node.family, "`are related in`", (Kind.FAMILY,))
        family = _paren(self.expr(node.family), ATOM)
        first, second = (self.call(f"{family}.find", e) for e in (node.first, node.second))
        return _binary("eq", first, second)

    def expr_Groups(self, node: ast.Groups) -> Code:
        self.keyed(node, node.family, "`the groups of`", (Kind.FAMILY,))
        return self.method(node.family, "groups")

    def expr_GroupCount(self, node: ast.GroupCount) -> Code:
        self.keyed(node, node.family, "`the number of groups in`", (Kind.FAMILY,))
        return Code(f"len({self.method(node.family, 'groups').text})")

    def expr_RoadsFrom(self, node: ast.RoadsFrom) -> Code:
        self.keyed(node, node.roads, "`the roads from`", (Kind.ROADS,))
        return Code(f"list({_paren(self.expr(node.roads), ATOM)}[{self.expr(node.place).text}])")

    def expr_RoadLength(self, node: ast.RoadLength) -> Code:
        self.keyed(node, node.roads, "`the length of road`", (Kind.ROADS,))
        roads = _paren(self.expr(node.roads), ATOM)
        return Code(f"{roads}[{self.expr(node.source).text}][{self.expr(node.dest).text}]")

    def expr_RoadPlaces(self, node: ast.RoadPlaces) -> Code:
        self.keyed(node, node.roads, "`the places of`", (Kind.ROADS,))
        return self.call("list", node.roads)

    def expr_TopoOrder(self, node: ast.TopoOrder) -> Code:
        self.keyed(node, node.roads, "`the order of … by dependencies`", (Kind.ROADS,))
        self.helpers.add("topo_order")
        return self.call("topo_order", node.roads)

    # sack and span (spans are inclusive `(lo, hi)` tuples)

    def expr_Top(self, node: ast.Top) -> Code:
        kind = self.expr_kind(node.source)
        if kind not in (Kind.SACK, Kind.LIST, Kind.UNKNOWN):
            raise GingerbreadError(node.line, f"`the top of` only works on a sack, not a {kind}")
        return Code(f"{_paren(self.expr(node.source), ATOM)}[-1]")

    def span_operand(self, node: ast.Node, operand: ast.Expr, what: str) -> None:
        kind = self.expr_kind(operand)
        if kind not in (Kind.SPAN, Kind.UNKNOWN):
            raise GingerbreadError(node.line, f"{what} works on a span, not a {kind}")

    def span_bounds(self, span: ast.Expr) -> tuple[Code, Code]:
        """Low and high end of a span: the parts of `the span from A to B`, else `s[0]` and `s[1]`."""
        if isinstance(span, ast.SpanRange):
            return self.expr(span.low), self.expr(span.high)
        base = _paren(self.expr(span), ATOM)
        return Code(f"{base}[0]"), Code(f"{base}[1]")

    def expr_SpanRange(self, node: ast.SpanRange) -> Code:
        return Code(f"({_paren(self.expr(node.low), COND)}, {_paren(self.expr(node.high), COND)})")

    def expr_SpanLength(self, node: ast.SpanLength) -> Code:
        self.span_operand(node, node.span, "`the length of`")
        low, high = self.span_bounds(node.span)
        return _binary("add", _binary("sub", high, low), Code("1"))

    def expr_Overlap(self, node: ast.Overlap) -> Code:
        for operand in (node.first, node.second):
            self.span_operand(node, operand, "`the overlap of`")
        self.helpers.add("overlap")
        return self.call("overlap", node.first, node.second)

    def expr_Merged(self, node: ast.Merged) -> Code:
        self.helpers.add("merge_spans")
        return self.call("merge_spans", node.spans)

    # floorplans and directions (spec: Built-in data structures -> Floorplan)

    def grid(self, grid: ast.Expr) -> str:
        return _paren(self.expr(grid), ATOM)

    def expr_Height(self, node: ast.Height) -> Code:
        return self.call("len", node.grid)

    def expr_Width(self, node: ast.Width) -> Code:
        return Code(f"len({self.grid(node.grid)}[0])")

    def expr_Corner(self, node: ast.Corner) -> Code:
        g = self.grid(node.grid)
        vertical, horizontal = node.corner.split("-")
        row = "0" if vertical == "top" else f"len({g}) - 1"
        col = "0" if horizontal == "left" else f"len({g}[0]) - 1"
        return Code(f"({row}, {col})")

    def expr_Inside(self, node: ast.Inside) -> Code:
        g, p = self.grid(node.grid), _paren(self.expr(node.place), ATOM)
        return Code(f"0 <= {p}[0] < len({g}) and 0 <= {p}[1] < len({g}[0])", AND)

    def expr_GridShows(self, node: ast.GridShows) -> Code:
        cell = self.index(node.grid, node.place, node)
        return _binary("eq", cell, self.expr(node.char))

    def expr_Direction(self, node: ast.Direction) -> Code:
        name = DIRECTION_HELPERS[node.name]
        self.helpers.add(name)
        return Code(name)

    def expr_Directions(self, node: ast.Directions) -> Code:
        names = EIGHT_DIRECTIONS if node.eight else FOUR_DIRECTIONS
        self.helpers.update(names)
        return Code(f"[{', '.join(names)}]")

    def expr_Moved(self, node: ast.Moved) -> Code:
        self.helpers.add("move")
        args = [node.place, node.direction] + ([node.count] if node.count is not None else [])
        return self.call("move", *args)

    def expr_Turned(self, node: ast.Turned) -> Code:
        if self.expr_kind(node.operand) == Kind.FLOORPLAN:
            if node.way != "right":  # the checker reports this; hand-built ASTs may still get here
                raise GingerbreadError(node.line, f"a floorplan can only be turned right: `{node.sentence}`")
            return Code(f"[list(r) for r in zip(*{self.grid(node.operand)}[::-1])]")
        if node.way == "around":
            d = _paren(self.expr(node.operand), ATOM)
            return Code(f"(-{d}[0], -{d}[1])")
        helper = "turn_left" if node.way == "left" else "turn_right"
        self.helpers.add(helper)
        return self.call(helper, node.operand)

    def expr_Flipped(self, node: ast.Flipped) -> Code:
        return Code(f"[row[:] for row in {self.grid(node.grid)}[::-1]]")

    def expr_Columns(self, node: ast.Columns) -> Code:
        return Code(f"[list(c) for c in zip(*{self.grid(node.grid)})]")

    def expr_PlaceWhere(self, node: ast.PlaceWhere) -> Code:
        self.helpers.add("find")
        return self.call("find", node.grid, node.char)

    def expr_GridPlaces(self, node: ast.GridPlaces) -> Code:
        self.helpers.add("places")
        return self.call("places", node.grid, *([node.char] if node.char is not None else []))

    def expr_DirectionCalled(self, node: ast.DirectionCalled) -> Code:
        self.helpers.add("ARROWS")
        return Code(f"ARROWS[{_paren(self.expr(node.symbol), COND)}]")


class _SearchLoop:
    """The loop lines of one search, exactly as in the spec (Emitted loops), as text without indentation.

    `p` is the search's Python name (the prefix of every loop variable) and `star` is `*` when states
    are tuples. Sub-sentences that were not given leave their part out: no `allowed` check without
    `Only where`/`Avoiding`, no goal check without `Stop when`, `+ 1` without `Every step costs`, the
    plain cost as heap key without `Guessing by`. `roads` is the map of roads of a search that uses its
    default moves: without `Every step costs`, a step then costs the road's length, inline.
    """

    def __init__(self, p: str, star: str, allowed: bool, node: ast.Search, roads: str | None = None) -> None:
        self.p, self.star, self.allowed, self.roads = p, star, allowed, roads
        self.goal = node.stop_when is not None
        self.cost = node.cost is not None
        self.guess = node.guess is not None
        self.path = node.remember_path is not None

    def call(self, suffix: str, state: str) -> str:
        return f"{self.p}_{suffix}({self.star}{state})"

    def head(self) -> list[str]:
        p = self.p
        lines = [f"{p} = None"]
        if self.path:
            lines += [f"{p}_path = None", f"{p}_parent = {{s: None for s in {p}_starts}}"]
        return lines

    def goal_check(self, result: str) -> list[str]:
        """`if NAME_is_goal(…): NAME = …; break`, walking back into NAME_path when it is remembered."""
        if not self.goal:
            return []
        p = self.p
        lines = [f"if {self.call('is_goal', f'{p}_state')}:", f"    {p} = {result}"]
        if self.path:
            lines += [
                f"    {p}_path = []",
                f"    while {p}_state is not None:",
                f"        {p}_path.append({p}_state)",
                f"        {p}_state = {p}_parent[{p}_state]",
                f"    {p}_path.reverse()",
            ]
        return lines + ["    break"]

    def parent(self, indent: str) -> list[str]:
        return [f"{indent}{self.p}_parent[{self.p}_next] = {self.p}_state"] if self.path else []

    def bfs(self) -> list[str]:
        p = self.p
        skip = f"{p}_next in {p}_seen"
        if self.allowed:
            skip += f" or not {self.call('allowed', f'{p}_next')}"
        body = [
            f"{p}_state, {p}_steps = {p}_queue.popleft()",
            *self.goal_check(f"{p}_steps"),
            f"for {p}_next in {self.call('next_states', f'{p}_state')}:",
            f"    if {skip}:",
            "        continue",
            f"    {p}_seen.add({p}_next)",
            *self.parent("    "),
            f"    {p}_queue.append(({p}_next, {p}_steps + 1))",
        ]
        return [
            *self.head(),
            f"{p}_seen = set({p}_starts)",
            f"{p}_queue = deque((s, 0) for s in {p}_starts)",
            f"while {p}_queue:",
            *("    " + line for line in body),
        ]

    def dijkstra(self) -> list[str]:
        p = self.p
        start_key = self.call("guess", "s") if self.guess else "0"
        key = f"{p}_new + {self.call('guess', f'{p}_next')}" if self.guess else f"{p}_new"
        if self.cost:
            step = self.call("step_cost", f"{p}_next")
        else:
            step = f"{self.roads}[{p}_state][{p}_next]" if self.roads else "1"
        allowed = [f"    if not {self.call('allowed', f'{p}_next')}:", "        continue"] if self.allowed else []
        body = [
            f"_, _, {p}_cost, {p}_state = heapq.heappop({p}_heap)",
            f"if {p}_cost > {p}_best[{p}_state]:",
            "    continue",
            *self.goal_check(f"{p}_cost"),
            f"for {p}_next in {self.call('next_states', f'{p}_state')}:",
            *allowed,
            f"    {p}_new = {p}_cost + {step}",
            f"    if {p}_next not in {p}_best or {p}_new < {p}_best[{p}_next]:",
            f"        {p}_best[{p}_next] = {p}_new",
            *self.parent("        "),
            f"        heapq.heappush({p}_heap, ({key}, next(TIE), {p}_new, {p}_next))",
        ]
        return [
            *self.head(),
            f"{p}_best = {{s: 0 for s in {p}_starts}}",
            f"{p}_heap = [({start_key}, next(TIE), 0, s) for s in {p}_starts]",
            f"heapq.heapify({p}_heap)",
            f"while {p}_heap:",
            *("    " + line for line in body),
        ]

    def flood_fill(self) -> list[str]:
        p = self.p
        skip = f"{p}_next in {p}"
        if self.allowed:
            skip += f" or not {self.call('allowed', f'{p}_next')}"
        return [
            f"{p} = {{s: 0 for s in {p}_starts}}",
            f"{p}_queue = deque({p}_starts)",
            f"while {p}_queue:",
            f"    {p}_state = {p}_queue.popleft()",
            f"    for {p}_next in {self.call('next_states', f'{p}_state')}:",
            f"        if {skip}:",
            "            continue",
            f"        {p}[{p}_next] = {p}[{p}_state] + 1",
            f"        {p}_queue.append({p}_next)",
        ]

    def every_way(self) -> list[str]:
        p = self.p
        ways = f"sum({p}_ways(n) for n in {self.call('next_states', f'{p}_state')}"
        ways += f" if {self.call('allowed', 'n')})" if self.allowed else ")"
        return [
            "@functools.cache",
            f"def {p}_ways({p}_state):",
            f"    if {self.call('is_goal', f'{p}_state')}:",
            "        return 1",
            f"    return {ways}",
            "",
            f"{p} = sum({p}_ways(s) for s in {p}_starts)",
        ]


def _hashable(expr: ast.Expr, names: frozenset[str]) -> bool:
    """True if `expr` is statically an int, string, bool or None, or a tuple of those.

    `names` are the names known to hold such a value. Anything else gets `freeze(…)` at a remembering
    recipe's call site, which is harmless for a value that turns out to be hashable after all.
    """
    match expr:
        case ast.Int() | ast.Str() | ast.Bool() | ast.Nothing():
            return True
        case ast.Name(name=name):
            return name in names
        case ast.Tuple(items=items):
            return all(_hashable(item, names) for item in items)
        case ast.BinOp(op=op, left=left, right=right):
            return op in BOOL_BINOPS or (op in ARITHMETIC and _hashable(left, names) and _hashable(right, names))
        case ast.UnaryOp(op="neg", operand=operand):
            return _hashable(operand, names)
        case ast.UnaryOp():
            return True  # not, is empty, is not empty
        case ast.Conditional(then=then, otherwise=otherwise):
            return _hashable(then, names) and _hashable(otherwise, names)
        case ast.Conversion(op=op):
            return op in ("number_in", "number_of", "digit", "text")
        case ast.StringOp(op=op):
            return op not in ("words", "characters", "split")
        case ast.Aggregate(func=func) | ast.Generator(agg=func):
            return func in ("sum", "product")
        case (
            ast.MathFunc() | ast.Size() | ast.HowMany() | ast.CountWhere() | ast.AnyAll() | ast.Between()
            | ast.Matches() | ast.GridShows() | ast.Inside() | ast.SpanLength() | ast.Total() | ast.Height()
            | ast.Width() | ast.Corner() | ast.SpanRange()
        ):  # fmt: skip
            return True
    return False


def _hashable_names(body, outer: frozenset[str]) -> frozenset[str]:
    """Names bound in `body` only by `Let`/`is called`/`is now`/`Increase …` with hashable values or as
    the counter of `For every … from/below`, plus the `outer` names that `body` never binds.

    Any other binding form (loops over collections, Take, Unpack, generator variables, …) makes a
    name unhashable. The result is the greatest fixpoint: start from every candidate and drop names
    whose values need a dropped name, until nothing changes.
    """
    values: dict[str, list[ast.Expr]] = {}
    other: set[str] = set()
    for node in (n for stmt in body for n in ast.walk(stmt)):
        if isinstance(node, (ast.Let, ast.Assign, ast.Reassign)):
            values.setdefault(node.name, []).append(node.value)
        elif isinstance(node, ast.Update) and isinstance(node.target, ast.Name):
            values.setdefault(node.target.name, []).append(node.amount or ast.Int(1, line=0, sentence=""))
        elif isinstance(node, (ast.ForFromTo, ast.ForBelow)):
            values.setdefault(node.name, [])
        elif not isinstance(node, NOT_BINDING):
            for field_name in BINDING_FIELDS:
                value = getattr(node, field_name, None)
                other.update([value] if isinstance(value, str) else value if isinstance(value, tuple) else ())
    local = set(values) - other
    unbound_outer = outer - set(values) - other
    while True:
        names = frozenset(local | unbound_outer)
        dropped = {name for name in local if not all(_hashable(v, names) for v in values[name])}
        if not dropped:
            return names
        local -= dropped


def _mentions(text: str, identifier: str) -> bool:
    """True if `identifier` occurs in `text` as a whole word."""
    return re.search(rf"(?<![\w.]){re.escape(identifier)}(?!\w)", text) is not None
