"""Golden tests for the emitter: tests/cases/NAME.gb -> NAME.expected.py, without parser or checker.

Each case's AST is built by hand below, exactly as the parser will produce it from NAME.gb: every
node's line and sentence come from lexing the .gb file, and a test checks that the AST covers every
sentence of the file. `bind()` stands in for the checker (names, kinds, Python names). Once parser and
checker land, tests/test_golden.py checks the same files end to end.

Every expected file must equal the emitter output (ignoring line 1), run on NAME.input with the
expected output, and compile on Python 3.11.
"""

import builtins
import keyword
import pathlib
import shutil
import subprocess
import sys
from dataclasses import fields, replace

import pytest

from ast_examples import EXAMPLE1, EXAMPLE1_CHECKED
from gingerbread import ast as A
from gingerbread.ast import Format, Kind
from gingerbread.emit import emit
from gingerbread.helpers import REGISTRY
from gingerbread.lexer import lex

CASES = pathlib.Path(__file__).resolve().parent / "cases"

# --- AST builders ---------------------------------------------------------------------------------------

_Z = {"line": 0, "sentence": ""}


def x(cls, *args, **kw):
    """An expression node; its line/sentence are filled in by the statement that holds it."""
    return cls(*args, **kw, **_Z)


def n(name):
    return x(A.Name, name)


def i(value):
    return x(A.Int, value)


def s(value):
    return x(A.Str, value)


def op(name, left, right):
    return x(A.BinOp, name, left, right)


def un(name, operand):
    return x(A.UnaryOp, name, operand)


def tup(*items):
    return x(A.Tuple, items)


def lst(*items):
    return x(A.List, items)


def agg(func, operand, key=None):
    return x(A.Aggregate, func, operand, key)


def sop(name, *operands):
    return x(A.StringOp, name, operands)


IT = x(A.It)


def _place(value, pos):
    """Give every expression node in `value` the line/sentence `pos` (statements keep their own)."""
    if isinstance(value, A.Expr):
        changes = {f.name: _place(getattr(value, f.name), pos) for f in fields(value) if f.name not in _Z}
        return replace(value, **changes, **pos)
    if isinstance(value, tuple):
        return tuple(_place(item, pos) for item in value)
    return value


class Gb:
    """Statement builder for one case: line numbers and sentences come from lexing NAME.gb."""

    def __init__(self, name: str) -> None:
        self.source = (CASES / f"{name}.gb").read_text(encoding="utf-8")
        self.sentences = {sentence.line: sentence for sentence in lex(self.source)}

    def pos(self, line: int) -> dict:
        return {"line": line, "sentence": self.sentences[line].text}

    def __call__(self, line: int, cls, *args, **kw):
        pos = self.pos(line)
        return cls(*_place(args, pos), **{k: _place(v, pos) for k, v in kw.items()}, **pos)

    def note(self, line: int):
        return A.Note(self.sentences[line].note.strip(), **self.pos(line))

    def branch(self, line: int, cond, *body):
        return A.IfBranch(_place(cond, self.pos(line)), body, **self.pos(line))

    def otherwise(self, line: int, *body):
        return A.Otherwise(body, **self.pos(line))

    def if_(self, *branches, otherwise=None):
        return A.If(branches, otherwise, line=branches[0].line, sentence=branches[0].sentence)

    def part(self, line: int, number: int, *body):
        return A.Part(number, body, **self.pos(line))

    def program(self, *shared, parts=(), header=None):
        return A.Program(header=header, shared=shared, recipes=(), parts=parts, line=1, sentence="")


# --- a stand-in for the checker -----------------------------------------------------------------------

_MODULES = {"re", "math", "heapq", "itertools", "functools", "collections", "copy", "os", "sys"}


def py_name(raw: str) -> str:
    """Spec name hygiene: hyphens -> underscores, trailing underscore for Python and helper names."""
    name = raw.replace("-", "_")
    if keyword.iskeyword(name) or name in dir(builtins) or name in _MODULES or name in REGISTRY or name == "lines":
        name += "_"
    return name


def bind(program: A.Program) -> A.CheckedProgram:
    """The CheckedProgram a correct checker produces for the (M1, recipe-free) cases below."""
    kinds: dict = {}
    python_names: dict = {}
    shared: list[str] = []

    def bound(scope: str, name: str, kind: Kind = Kind.UNKNOWN) -> None:
        if (scope, name) in kinds:
            return
        kinds[(scope, name)] = kind
        python_names[(scope, name)] = py_name(name)
        if scope == A.SHARED_SCOPE:
            shared.append(name)

    def visit(scope: str, stmt: A.Stmt) -> None:
        for node in A.walk(stmt):
            if isinstance(node, A.Unwrap):
                kind = {Format.FLOORPLAN: Kind.FLOORPLAN, Format.TEXT: Kind.UNKNOWN}.get(node.format, Kind.LIST)
                bound(scope, node.name, kind)
            elif isinstance(node, A.Let):
                bound(scope, node.name, node.value.kind if isinstance(node.value, A.AsKind) else Kind.UNKNOWN)
            elif isinstance(node, A.Assign):
                bound(scope, node.name)
            elif isinstance(node, A.Create):
                bound(scope, node.name, node.kind)
            elif isinstance(node, A.Unpack):
                for name in node.names:
                    bound(scope, name)
            elif isinstance(node, (A.ForFromTo, A.ForBelow)):
                bound(scope, node.name)
            elif isinstance(node, (A.ForEach, A.Generator, A.CountWhere, A.AnyAll)):
                for name in node.names:
                    bound(scope, name)
                if isinstance(node, A.ForEach) and node.index_name:
                    bound(scope, node.index_name)

    for stmt in program.shared:
        visit(A.SHARED_SCOPE, stmt)
    for part in program.parts:
        for stmt in part.body:
            visit(A.part_scope(part.number), stmt)
    return A.CheckedProgram(program, kinds, python_names, recipe_calls={}, shared_names=shared)


# --- the cases ----------------------------------------------------------------------------------------


def unwrap_text(g: Gb):
    return g.program(
        g(1, A.Unwrap, Format.TEXT, "puzzle"),
        parts=(
            g.part(3, 1, g(4, A.Answer, x(A.Size, n("puzzle")))),
            g.part(6, 2, g(7, A.Answer, sop("words", n("puzzle")))),
        ),
    )


def unwrap_numbers(g: Gb):
    return g.program(
        g(1, A.Unwrap, Format.NUMBERS, "values"),
        parts=(g.part(3, 1, g(4, A.Answer, agg("sum", n("values")))),),
    )


def unwrap_number_lines(g: Gb):
    return g.program(
        g(1, A.Unwrap, Format.NUMBER_LINES, "reports"),
        parts=(
            g.part(3, 1, g(4, A.Answer, agg("sum", x(A.First, n("reports"))))),
            g.part(6, 2, g(7, A.Answer, x(A.Size, n("reports")))),
        ),
    )


def unwrap_floorplan(g: Gb):
    return g.program(
        g(1, A.Unwrap, Format.FLOORPLAN, "grid"),
        parts=(
            g.part(3, 1, g(4, A.Answer, x(A.Size, n("grid")))),
            g.part(6, 2, g(7, A.Answer, x(A.Index, n("grid"), tup(i(1), i(2))))),
        ),
    )


def unwrap_blocks(g: Gb):
    def section(k, fmt):
        return x(A.ReadAsFormat, x(A.Index, n("sections"), i(k)), fmt)

    return g.program(
        g(1, A.Unwrap, Format.BLOCKS, "sections"),
        g(2, A.Let, "rules", section(0, Format.NUMBER_LINES)),
        g(3, A.Let, "updates", section(1, Format.LINES)),
        g(4, A.Let, "picture", section(2, Format.FLOORPLAN)),
        g(5, A.Let, "all", section(1, Format.NUMBERS)),
        g(6, A.Let, "memo", x(A.ReadAsFormat, s("7 8\n9"), Format.NUMBER_LINES)),
        parts=(
            g.part(8, 1, g(9, A.Answer, agg("sum", x(A.First, n("rules"))))),
            g.part(
                11,
                2,
                g(12, A.Whisper, (n("updates"), n("picture"))),
                g(13, A.Whisper, (section(2, Format.TEXT),)),
                g(14, A.Answer, op("add", agg("sum", n("all")), agg("sum", x(A.Last, n("memo"))))),
            ),
        ),
    )


def variables(g: Gb):
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Let, "amount", i(10)),
                g(5, A.Assign, i(3), "step"),
                g(6, A.Reassign, "amount", op("add", n("amount"), n("step"))),
                g(7, A.Update, "increase", n("amount")),
                g(8, A.Update, "increase", n("amount"), op("mul", n("step"), i(2))),
                g(9, A.Update, "decrease", n("amount"), i(1)),
                g(10, A.Update, "multiply", n("amount"), i(2)),
                g(11, A.Create, Kind.LIST, "xs", items=(i(1), i(2), i(3))),
                g(12, A.IndexAssign, n("xs"), i(0), n("amount")),
                g(13, A.Update, "increase", x(A.Index, n("xs"), i(1)), i(5)),
                g(14, A.Let, "len", op("add", x(A.Size, n("xs")), x(A.Size, n("rows")))),
                g(
                    15,
                    A.Answer,
                    op("add", op("add", x(A.Index, n("xs"), i(0)), x(A.Index, n("xs"), i(1))), n("len")),
                ),
            ),
        ),
    )


def operators(g: Gb):
    a, b, c = n("a"), n("b"), n("c")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Let, "a", i(7)),
                g(5, A.Let, "b", i(-2)),
                g(6, A.Let, "c", op("mul", op("add", a, b), i(3))),
                g(7, A.Let, "d", op("add", a, op("mul", b, i(3)))),
                g(8, A.Let, "e", un("neg", op("add", a, b))),
                g(9, A.Let, "f", op("floordiv", i(-7), i(2))),
                g(10, A.Let, "g", op("truediv", i(7), i(2))),
                g(11, A.Let, "h", op("mod", i(-7), i(3))),
                g(12, A.Let, "k", op("pow", i(2), op("pow", i(3), i(2)))),
                g(13, A.Let, "m", op("pow", op("pow", i(2), i(3)), i(2))),
                g(14, A.Let, "n", op("sub", a, op("sub", b, c))),
                g(15, A.Whisper, tuple(n(v) for v in "cdefghkmn")),
                g(16, A.Let, "big", x(A.Conditional, a, op("gt", a, b), b)),
                g(
                    17,
                    A.Let,
                    "ok",
                    op("or", op("and", op("ge", a, i(7)), un("not", op("le", b, i(-3)))), op("in", a, lst(i(1), i(2)))),
                ),
                g(18, A.Let, "mid", x(A.Between, a, b, i(10))),
                g(19, A.Let, "lonely", un("empty", lst())),
                g(20, A.Let, "crowded", un("not_empty", n("rows"))),
                g(21, A.Let, "odd", op("ne", op("mod", a, i(2)), i(0))),
                g(22, A.Whisper, tuple(n(v) for v in ("big", "ok", "mid", "lonely", "crowded", "odd"))),
                g(23, A.Answer, op("eq", op("lt", a, b), op("gt", b, a))),
            ),
        ),
    )


def control(g: Gb):
    amount, nn = n("amount"), n("n")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Assign, i(0), "amount"),
                g(
                    5,
                    A.ForEach,
                    ("row",),
                    n("rows"),
                    (
                        g.if_(
                            g.branch(6, op("eq", n("row"), s("skip")), g(7, A.Skip)),
                            g.branch(8, op("eq", n("row"), s("stop")), g(9, A.Stop)),
                            g.branch(10, op("gt", x(A.Size, n("row")), i(3)), g(11, A.Update, "increase", amount, i(10))),
                            otherwise=g.otherwise(12, g(13, A.Update, "increase", amount)),
                        ),
                    ),
                ),
                g(14, A.ForEach, ("row",), n("rows"), (g(15, A.Update, "increase", amount, n("i")),), index_name="i"),
                g(16, A.ForFromTo, "x", i(1), i(3), (g(17, A.Update, "increase", amount, n("x")),)),
                g(18, A.ForFromTo, "x", i(3), i(1), (g(19, A.Update, "multiply", amount, n("x")),), descending=True),
                g(20, A.ForBelow, "x", i(2), (g(21, A.Update, "decrease", amount, n("x")),)),
                g(22, A.Repeat, i(2), (g(23, A.Update, "increase", amount),)),
                g(24, A.Let, "n", i(0)),
                g(25, A.While, op("lt", nn, i(5)), (g(26, A.Update, "increase", nn),)),
                g(
                    27,
                    A.While,
                    op("or", op("eq", nn, i(0)), op("lt", nn, i(0))),
                    (g(28, A.Update, "decrease", nn, i(2)),),
                    negate=True,
                ),
                g(
                    29,
                    A.Repeat,
                    None,
                    (
                        g(30, A.Update, "increase", nn),
                        g.if_(g.branch(31, op("ge", nn, i(3)), g(32, A.Stop))),
                    ),
                ),
                g(
                    33,
                    A.ForEach,
                    ("a", "b"),
                    lst(tup(i(1), i(2)), tup(i(3), i(4))),
                    (g(34, A.Update, "increase", amount, op("mul", n("a"), n("b"))),),
                ),
                g(35, A.Answer, op("add", amount, nn)),
            ),
        ),
    )


def values(g: Gb):
    xs, xx, rows = n("xs"), n("x"), n("rows")

    def gen(agg_name, element, where=None):
        return x(A.Generator, agg_name, element, ("x",), xs, where)

    def math(func, *args):
        return x(A.MathFunc, func, args)

    return g.program(
        g(1, A.Unwrap, Format.NUMBER_LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Let, "xs", x(A.First, rows)),
                g(5, A.Let, "p", tup(i(1), i(2))),
                g(6, A.Let, "q", tup(i(4), i(-2))),
                g(7, A.Whisper, (agg("sum", xs), agg("product", xs), agg("least", xs), agg("greatest", xs))),
                g(8, A.Let, "low", agg("least", xs, op("mod", IT, i(4)))),
                g(9, A.Let, "high", agg("greatest", rows, agg("sum", IT))),
                g(10, A.Let, "squares", gen("sum", op("mul", xx, xx), op("gt", xx, i(2)))),
                g(11, A.Let, "bumped", gen("list", op("add", xx, i(1)))),
                g(12, A.Let, "parities", gen("set", op("mod", xx, i(2)))),
                g(13, A.Let, "prod", gen("product", xx)),
                g(14, A.Let, "smallest", gen("least", xx)),
                g(15, A.Let, "largest", gen("greatest", xx)),
                g(
                    16,
                    A.Whisper,
                    tuple(n(v) for v in ("low", "high", "squares", "bumped", "parities", "prod", "smallest", "largest")),
                ),
                g(
                    17,
                    A.Whisper,
                    (
                        x(A.Index, xs, i(1)),
                        x(A.Items, xs, i(1), i(2)),
                        x(A.First, xs, i(2)),
                        x(A.Last, xs),
                        x(A.Last, xs, i(2)),
                        x(A.Rest, xs),
                    ),
                ),
                g(18, A.Let, "ones", x(A.HowMany, i(1), xs)),
                g(19, A.Let, "big", x(A.CountWhere, ("x",), xs, op("ge", xx, i(3)))),
                g(20, A.Let, "has", x(A.AnyAll, "any", ("x",), xs, op("eq", xx, i(5)))),
                g(21, A.Let, "positive", x(A.AnyAll, "every", ("x",), xs, op("gt", xx, i(0)))),
                g(22, A.Whisper, (x(A.Size, xs), n("ones"), n("big"), n("has"), n("positive"))),
                g(
                    23,
                    A.Whisper,
                    (x(A.PairedWith, xs, x(A.Last, rows)), x(A.WithoutItem, xs, i(0)), x(A.Windows, i(2), xs)),
                ),
                g(
                    24,
                    A.Whisper,
                    (
                        x(A.Sorted, xs),
                        x(A.Sorted, xs, un("neg", IT)),
                        x(A.Sorted, xs, descending=True),
                        x(A.Reversed, xs),
                    ),
                ),
                g(25, A.Whisper, (x(A.Sorted, xs, op("mod", IT, i(3)), True),)),
                g(26, A.Whisper, (x(A.Copy, xs), x(A.Copy, rows, True))),
                g(
                    27,
                    A.Whisper,
                    (math("absolute", i(-5)), math("sign", i(-5)), math("gcd", i(12), i(18)), math("lcm", xs)),
                ),
                g(28, A.Whisper, (math("sqrt", i(17)), math("distance", n("p"), n("q")))),
                g(29, A.Answer, op("add", agg("sum", xs), i(1))),
            ),
        ),
    )


def strings(g: Gb):
    head = n("head")
    second = x(A.Index, n("rows"), i(1))
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Let, "head", x(A.First, n("rows"))),
                g(5, A.Let, "pieces", sop("words", s("to be or"))),
                g(6, A.Let, "letters", sop("characters", head)),
                g(7, A.Let, "fields", sop("split", head, s(","))),
                g(8, A.Let, "glued", sop("join", lst(i(1), i(2), i(3)), s("-"))),
                g(9, A.Let, "changed", sop("replace", head, s(","), s(";"))),
                g(10, A.Let, "tidy", sop("trim", s("  pad  "))),
                g(11, A.Whisper, tuple(n(v) for v in ("pieces", "letters", "fields", "glued", "changed", "tidy"))),
                g(
                    12,
                    A.Let,
                    "flags",
                    lst(sop("starts_with", head, s("a")), sop("ends_with", head, s("z")), sop("contains", head, s(","))),
                ),
                g(13, A.Let, "spot", sop("position", s(","), head)),
                g(14, A.Let, "num", x(A.Conversion, "number_in", second)),
                g(15, A.Let, "nums", x(A.Conversion, "numbers_in", second)),
                g(16, A.Let, "ds", x(A.Conversion, "digits", i(4096))),
                g(17, A.Let, "d", x(A.Conversion, "digit", s("7"))),
                g(18, A.Let, "label", x(A.Conversion, "text", i(42))),
                g(19, A.Whisper, tuple(n(v) for v in ("flags", "spot", "num", "nums", "ds", "d", "label"))),
                g(20, A.Answer, op("add", n("num"), n("d"))),
            ),
        ),
    )


def output(g: Gb):
    return g.program(
        g.note(2),
        g(3, A.Unwrap, Format.LINES, "rows"),
        header=A.Header(3, 2025, **g.pos(1)),
        parts=(
            g.part(
                5,
                1,
                g.note(6),
                g(7, A.Whisper, (s("rows:"), x(A.Size, n("rows")))),
                g(8, A.Show, "rows"),
                g(9, A.Answer, x(A.Size, n("rows"))),
            ),
            g.part(
                11,
                2,
                g(12, A.Let, "grid", x(A.Generator, "list", sop("characters", n("row")), ("row",), n("rows"))),
                g(13, A.Show, "grid"),
                g(14, A.Answer, x(A.Nothing)),
            ),
        ),
    )


def list_verbs(g: Gb):
    xs = n("xs")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.LIST, "empty-list"),
                g(5, A.Create, Kind.LIST, "xs", items=(i(3), i(1), i(2))),
                g(6, A.Put, i(4), "xs"),
                g(7, A.Put, i(0), "xs", "front"),
                g(8, A.Remove, i(1), "xs"),
                g(9, A.IndexAssign, xs, i(0), i(9)),
                g(10, A.Put, x(A.Size, xs), "empty-list"),
                g(11, A.Let, "ys", x(A.AsKind, n("rows"), Kind.LIST)),
                g(
                    12,
                    A.ForEach,
                    ("a", "b"),
                    lst(lst(i(1), i(2)), lst(i(3), i(4))),
                    (g(13, A.Put, op("mul", n("a"), n("b")), "xs"),),
                ),
                g(14, A.Whisper, (xs, n("empty-list"), n("ys"))),
                g(15, A.Answer, agg("sum", xs)),
            ),
        ),
    )


def stocking_verbs(g: Gb):
    seen, odds, small = n("seen"), n("odds"), n("small")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.STOCKING, "seen"),
                g(5, A.Create, Kind.STOCKING, "odds", items=(i(1), i(3), i(5))),
                g(6, A.Put, i(3), "seen"),
                g(7, A.Put, i(4), "seen"),
                g(8, A.Remove, i(4), "seen"),
                g(9, A.Remove, i(99), "seen"),
                g(10, A.Let, "small", x(A.AsKind, lst(i(1), i(2), i(3), i(2)), Kind.STOCKING)),
                g(11, A.Let, "both", op("intersect", odds, small)),
                g(12, A.Let, "either", op("union", odds, small)),
                g(13, A.Let, "extra", op("difference", odds, small)),
                g(14, A.Whisper, (x(A.Sorted, n("both")), x(A.Sorted, n("either")), x(A.Sorted, n("extra")))),
                g(
                    15,
                    A.ForEach,
                    ("a", "b"),
                    x(A.AsKind, lst(tup(i(1), i(2))), Kind.STOCKING),
                    (g(16, A.Put, op("add", n("a"), n("b")), "seen"),),
                ),
                g.if_(g.branch(17, op("in", i(3), seen), g(18, A.Whisper, (s("three is in"), x(A.Sorted, seen))))),
                g(19, A.Answer, op("add", x(A.HowMany, i(3), seen), x(A.Size, seen))),
            ),
        ),
    )


def ledger_verbs(g: Gb):
    ages, counts = n("ages"), n("counts")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.LEDGER, "ages"),
                g(5, A.IndexAssign, ages, s("elf"), i(300)),
                g(6, A.IndexAssign, ages, s("kid"), i(7)),
                g(7, A.Remove, s("kid"), "ages"),
                g(8, A.Create, Kind.LEDGER, "counts", default=i(0)),
                g(9, A.AddTo, i(5), s("a"), "counts"),
                g(10, A.Create, Kind.LEDGER, "groups", default=lst()),
                g(11, A.IndexAssign, n("groups"), s("x"), lst(i(1))),
                g(12, A.Let, "missing", x(A.Index, n("groups"), s("y"))),
                g(13, A.Create, Kind.LEDGER, "names", default=s("?")),
                g(14, A.Let, "who", x(A.Index, n("names"), i(3))),
                g(15, A.Let, "copied", x(A.AsKind, lst(tup(i(1), s("one"))), Kind.LEDGER)),
                g(16, A.ForEach, ("k", "v"), ages, (g(17, A.Whisper, (n("k"), n("v"))),)),
                g(18, A.ForEach, ("k",), counts, (g(19, A.Whisper, (n("k"),)),)),
                g(
                    20,
                    A.Whisper,
                    (x(A.Keys, ages), x(A.Values, counts), n("missing"), n("who"), n("copied")),
                ),
                g.if_(
                    g.branch(
                        21, op("in", s("elf"), ages), g(22, A.Update, "increase", x(A.Index, counts, s("a")), i(1))
                    )
                ),
                g(23, A.Answer, x(A.Index, counts, s("a"))),
            ),
        ),
    )


def tally_verbs(g: Gb):
    letters, extra = n("letters"), n("extra")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.TALLY, "letters"),
                g(
                    5,
                    A.ForEach,
                    ("row",),
                    n("rows"),
                    (g(6, A.ForEach, ("c",), sop("characters", n("row")), (g(7, A.Count, n("c"), "letters"),)),),
                ),
                g(8, A.Create, Kind.TALLY, "extra", items=(s("x"), s("x"), s("y"))),
                g(9, A.AddTo, i(3), s("y"), "extra"),
                g(10, A.Remove, s("x"), "extra"),
                g(11, A.IndexAssign, extra, s("z"), i(2)),
                g(12, A.Let, "fresh", x(A.AsKind, n("rows"), Kind.TALLY)),
                g(13, A.Assign, i(0), "doubles"),
                g(
                    14,
                    A.ForEach,
                    ("c", "n"),
                    letters,
                    (g.if_(g.branch(15, op("gt", n("n"), i(1)), g(16, A.Update, "increase", n("doubles")))),),
                ),
                g(17, A.Whisper, (x(A.MostCommon, i(2), letters), n("doubles"), x(A.Index, n("fresh"), s("ab")))),
                g(18, A.Whisper, (x(A.Keys, extra), x(A.Values, extra), x(A.Index, extra, s("y")))),
                g(19, A.Answer, op("add", x(A.Total, letters), x(A.HowMany, s("y"), extra))),
            ),
        ),
    )


BUILDERS = {
    f.__name__: f
    for f in (
        unwrap_text,
        unwrap_numbers,
        unwrap_number_lines,
        unwrap_floorplan,
        unwrap_blocks,
        variables,
        operators,
        control,
        values,
        strings,
        output,
        list_verbs,
        stocking_verbs,
        ledger_verbs,
        tally_verbs,
    )
}

# What each expected file prints on NAME.input.
EXPECTED_STDOUT = {
    "example1_2025_day07": "part1: 21\npart2: 40\n",
    "unwrap_text": "part1: 21\npart2: ['hello', 'brave', 'new', 'world']\n",
    "unwrap_numbers": "part1: 16\npart2: None\n",
    "unwrap_number_lines": "part1: 11\npart2: 3\n",
    "unwrap_floorplan": "part1: 2\npart2: S\n",
    "unwrap_blocks": (
        "part1: 100\n"
        "['75,47,61', '97,61,53'] [['#', '.', '#'], ['.', '#', '.']]\n"
        "#.#\n"
        ".#.\n"
        "part2: 403\n"
    ),
    "variables": "part1: 50\npart2: None\n",
    "operators": (
        "15 1 -5 -4 3.5 2 512 64 24\n"
        "7 True True True True True\n"
        "part1: True\n"
        "part2: None\n"
    ),
    "control": "part1: 216\npart2: None\n",
    "values": (
        "14 60 1 5\n"
        "4 [9, 2, 6] 50 [4, 2, 5, 2, 6] {0, 1} 60 1 5\n"
        "1 [1, 4] [3, 1] 5 [1, 5] [1, 4, 1, 5]\n"
        "5 2 3 True True\n"
        "[(3, 9), (1, 2), (4, 6)] [1, 4, 1, 5] [(3, 1), (1, 4), (4, 1), (1, 5)]\n"
        "[1, 1, 3, 4, 5] [5, 4, 3, 1, 1] [5, 4, 3, 1, 1] [5, 1, 4, 1, 3]\n"
        "[5, 1, 4, 1, 3]\n"
        "[3, 1, 4, 1, 5] [[3, 1, 4, 1, 5], [9, 2, 6]]\n"
        "5 -1 6 60\n"
        "4 7\n"
        "part1: 15\n"
        "part2: None\n"
    ),
    "strings": (
        "['to', 'be', 'or'] ['a', ',', 'b', ',', 'c', 'z'] ['a', 'b', 'cz'] 1-2-3 a;b;cz pad\n"
        "[True, True, True] 1 -12 [-12, 7] [4, 0, 9, 6] 7 42\n"
        "part1: -5\n"
        "part2: None\n"
    ),
    "output": (
        "rows: 2\n"
        "['ab', 'cd']\n"
        "part1: 2\n"
        "ab\n"
        "cd\n"
        "part2: None\n"
    ),
    "list_verbs": (
        "[9, 3, 2, 4, 2, 12] [4] ['ab', 'cd']\n"
        "part1: 32\n"
        "part2: None\n"
    ),
    "stocking_verbs": (
        "[1, 3] [1, 2, 3, 5] [5]\n"
        "three is in [3]\n"
        "part1: 2\n"
        "part2: None\n"
    ),
    "ledger_verbs": (
        "elf 300\n"
        "a\n"
        "['elf'] [5] [] ? {1: 'one'}\n"
        "part1: 6\n"
        "part2: None\n"
    ),
    "tally_verbs": (
        "[('a', 3), ('b', 3)] 2 2\n"
        "['y', 'z'] [4, 2] 4\n"
        "part1: 11\n"
        "part2: None\n"
    ),
}


def checked_case(name: str) -> A.CheckedProgram:
    if name == "example1_2025_day07":
        return EXAMPLE1_CHECKED
    return bind(BUILDERS[name](Gb(name)))


ALL_CASES = ["example1_2025_day07", *BUILDERS]


def without_line1(text: str) -> str:
    return text.split("\n", 1)[1]


def run_file(path: pathlib.Path, input_path: pathlib.Path, tmp_path: pathlib.Path) -> str:
    target = tmp_path / path.name.replace(".expected", "")
    shutil.copy(path, target)
    shutil.copy(input_path, tmp_path / "input")
    result = subprocess.run([sys.executable, str(target)], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    return result.stdout


# --- tests ----------------------------------------------------------------------------------------------


def test_example1_ast_is_the_shared_example():
    assert EXAMPLE1_CHECKED.program == EXAMPLE1
    assert (CASES / "example1_2025_day07.gb").read_text() == __import__("ast_examples").EXAMPLE1_SOURCE


@pytest.mark.parametrize("name", ALL_CASES)
def test_golden(name):
    expected = (CASES / f"{name}.expected.py").read_text(encoding="utf-8")
    assert without_line1(emit(checked_case(name), f"{name}.gb")) == without_line1(expected)


@pytest.mark.parametrize("name", ALL_CASES)
def test_golden_runs_on_input(name, tmp_path):
    stdout = run_file(CASES / f"{name}.expected.py", CASES / f"{name}.input", tmp_path)
    assert stdout == EXPECTED_STDOUT[name]


@pytest.mark.parametrize("name", list(BUILDERS))
def test_ast_covers_every_sentence(name):
    """The hand-built AST has one node per sentence of NAME.gb, with the lexer's line and text."""
    g = Gb(name)
    program = BUILDERS[name](g)
    in_ast = {(node.line, node.sentence) for node in A.walk(program) if not isinstance(node, A.Program)}
    in_source = {(sentence.line, sentence.text) for sentence in g.sentences.values()}
    assert in_ast == in_source


def test_emit_is_deterministic():
    for name in ALL_CASES:
        checked = checked_case(name)
        assert emit(checked, "x.gb") == emit(checked, "x.gb")


def test_golden_files_compile_on_python_311():
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not installed")
    files = [str(CASES / f"{name}.expected.py") for name in ALL_CASES]
    result = subprocess.run(
        [uv, "run", "--no-project", "--python", "3.11", "python", "-c",
         "import sys\nfor f in sys.argv[1:]: compile(open(f, encoding='utf-8').read(), f, 'exec')\n"
         "print(sys.version_info[:2])", *files],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "(3, 11)"
