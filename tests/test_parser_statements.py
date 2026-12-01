"""Program structure and statements (spec: Usage manual, Built-in data structures, EBNF)."""

import os
import pathlib
import pprint

import pytest

import gingerbread.ast as A
from ast_examples import EXAMPLE1, EXAMPLE1_SOURCE
from gingerbread import parser
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import lex
from gingerbread.parser import parse

Z = {"line": 0, "sentence": ""}
SNAPSHOT = pathlib.Path(__file__).parent / "snapshots" / "example1_ast.txt"


def parse_src(source: str) -> A.Program:
    """Parse in check_unique mode: every sentence must match exactly one statement form."""
    return parse(lex(source), check_unique=True)


def stmt(text: str) -> A.Node:
    """One top-level statement, positions stripped; a block opener gets the body `Stop.`."""
    source = text + ("\n    Stop." if text.endswith(":") else "")
    (node,) = parse_src(source).shared
    return A.without_positions(node)


def error(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        parse_src(source)
    return info.value


def n(name):
    return A.Name(name, **Z)


def i(value):
    return A.Int(value, **Z)


def b(op, left, right):
    return A.BinOp(op, left, right, **Z)


STOP = (A.Stop(**Z),)

# --- every M1 statement row plus the cheap later forms --------------------------------------------

STATEMENTS = [
    # variables
    ("Let x be 3.", A.Let("x", i(3), **Z)),
    ("Let s be xs as a stocking.", A.Let("s", A.AsKind(n("xs"), A.Kind.STOCKING, **Z), **Z)),
    ("x plus 1 is called y.", A.Assign(b("add", n("x"), i(1)), "y", **Z)),
    ("x is now x plus 1.", A.Reassign("x", b("add", n("x"), i(1)), **Z)),
    ("xs at i is now 0.", A.IndexAssign(n("xs"), n("i"), i(0), **Z)),
    ("xs at i plus 1 is now 0.", A.IndexAssign(n("xs"), b("add", n("i"), i(1)), i(0), **Z)),
    ("grid at p at q is now \"#\".", A.IndexAssign(A.Index(n("grid"), n("p"), **Z), n("q"), A.Str("#", **Z), **Z)),
    ("Increase x.", A.Update("increase", n("x"), **Z)),
    ("Increase x by 2.", A.Update("increase", n("x"), i(2), **Z)),
    ("Decrease counts at k by 2.", A.Update("decrease", A.Index(n("counts"), n("k"), **Z), i(2), **Z)),
    ("Multiply x by 3.", A.Update("multiply", n("x"), i(3), **Z)),
    ("Unpack pair into a, b and c.", A.Unpack(n("pair"), ("a", "b", "c"), **Z)),
    ("Swap a and b.", A.Swap("a", "b", **Z)),
    # creation
    ("A stocking called seen.", A.Create(A.Kind.STOCKING, "seen", **Z)),
    ("A ledger called l with default 0.", A.Create(A.Kind.LEDGER, "l", i(0), **Z)),
    ("A tally called t holds x, y.", A.Create(A.Kind.TALLY, "t", items=(n("x"), n("y")), **Z)),
    ("A workshop called w holds s with priority 0.",
     A.Create(A.Kind.WORKSHOP, "w", items=(n("s"),), priority=i(0), **Z)),
    ("A list called xs.", A.Create(A.Kind.LIST, "xs", **Z)),
    ("A map of roads called r.", A.Create(A.Kind.ROADS, "r", **Z)),
    ("Into a stocking called s, put 1, 2.", A.Create(A.Kind.STOCKING, "s", items=(i(1), i(2)), **Z)),
    # collection verbs
    ("Put x into s.", A.Put(n("x"), "s", **Z)),
    ("Put x into w with priority p plus 1.", A.Put(n("x"), "w", "back", b("add", n("p"), i(1)), **Z)),
    ("Put x at the front of q.", A.Put(n("x"), "q", "front", **Z)),
    ("Put beam minus 1 into next-beams.", A.Put(b("sub", n("beam"), i(1)), "next-beams", **Z)),
    ("Take x from q.", A.Take("x", "q", **Z)),
    ("Take x and p from w.", A.Take("x", "w", "natural", "p", **Z)),
    ("Take x from the front of q.", A.Take("x", "q", "front", **Z)),
    ("Take x from the back of q.", A.Take("x", "q", "back", **Z)),
    ("Remove x from s.", A.Remove(n("x"), "s", **Z)),
    ("Count x in t.", A.Count(n("x"), "t", **Z)),
    ("Add ways to beam minus 1 in t.", A.AddTo(n("ways"), b("sub", n("beam"), i(1)), "t", **Z)),
    ("Rotate g by 2.", A.Rotate("g", i(2), **Z)),
    ("Join a and b in f.", A.Join(n("a"), n("b"), "f", **Z)),
    ("Add a road from a to b of length 3 both ways to r.", A.AddRoad(n("a"), n("b"), "r", i(3), True, **Z)),
    ("Read s as \"{a}-{b}\".", A.ReadAs(n("s"), "{a}-{b}", ("a", "b"), **Z)),
    # control flow
    ("If x is 1:", A.If((A.IfBranch(b("eq", n("x"), i(1)), STOP, **Z),), **Z)),
    ("While x is less than 3:", A.While(b("lt", n("x"), i(3)), STOP, **Z)),
    ("Until done:", A.While(n("done"), STOP, True, **Z)),
    ("For each x in xs:", A.ForEach(("x",), n("xs"), STOP, **Z)),
    ("For each k and v in l:", A.ForEach(("k", "v"), n("l"), STOP, **Z)),
    ("For each x at i in xs:", A.ForEach(("x",), n("xs"), STOP, "i", **Z)),
    ("For every x from 1 to n:", A.ForFromTo("x", i(1), n("n"), STOP, **Z)),
    ("For every x from n down to 1:", A.ForFromTo("x", n("n"), i(1), STOP, True, **Z)),
    ("For every x below n:", A.ForBelow("x", n("n"), STOP, **Z)),
    ("Repeat 3 times:", A.Repeat(i(3), STOP, **Z)),
    ("Repeat n times 2 times:", A.Repeat(b("mul", n("n"), i(2)), STOP, **Z)),
    ("Repeat forever:", A.Repeat(None, STOP, **Z)),
    ("Repeat until grid stops changing:", A.RepeatUntilStable("grid", STOP, **Z)),
    ("Repeat 1000 times, skipping cycles in grid:", A.RepeatSkippingCycles(i(1000), "grid", STOP, **Z)),
    ("For every pair a and b in xs:", A.ForPairs(("a", "b"), n("xs"), STOP, **Z)),
    ("For every group g of 3 in xs:", A.ForGroups("g", i(3), n("xs"), STOP, **Z)),
    ("For every order o of xs:", A.ForOrders("o", n("xs"), STOP, **Z)),
    ("For every choice c of 3 from ops:", A.ForChoices("c", i(3), n("ops"), STOP, **Z)),
    ("For every choice a from xs and b from ys:", A.ForProduct(("a", "b"), (n("xs"), n("ys")), STOP, **Z)),
    ("For every window w of 3 in xs:", A.ForWindows("w", i(3), n("xs"), STOP, **Z)),
    ("For each match of \"mul({a},{b})\" in s:",
     A.ForEachMatch("mul({a},{b})", n("s"), ("a", "b"), STOP, **Z)),
    ("Stop.", A.Stop(**Z)),
    ("Skip.", A.Skip(**Z)),
    ("Report.", A.Report(**Z)),
    ("Report x plus 1.", A.Report(b("add", n("x"), i(1)), **Z)),
    # output
    ("Santa receives a star for splits.", A.Answer(n("splits"), **Z)),
    ("The elves whisper x.", A.Whisper((n("x"),), **Z)),
    ("Whisper x, y plus 1.", A.Whisper((n("x"), b("add", n("y"), i(1))), **Z)),
    ("Show grid.", A.Show("grid", **Z)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), STATEMENTS, ids=[t for t, _ in STATEMENTS])
def test_statement_forms(text, expected):
    assert stmt(text) == expected


def test_put_takes_a_sum_so_at_the_front_of_is_not_indexing():
    assert stmt("Put xs at 0 at the front of q.") == A.Put(A.Index(n("xs"), i(0), **Z), "q", "front", **Z)


def test_statement_priority_order_is_an_explicit_list():
    assert parser.STATEMENT_FORMS[:4] == ["header", "unwrap", "part", "recipe"]
    assert all(hasattr(parser._Parser, "s_" + name) for name in parser.STATEMENT_FORMS)
    forms = {name[2:] for name in vars(parser._Parser) if name.startswith("s_")}
    assert forms == set(parser.STATEMENT_FORMS)


# --- program structure -----------------------------------------------------------------------------


def test_header_unwrap_shared_setup_and_parts():
    program = parse_src(
        "This is the tale of day 1, 2026.\n"
        "The elves unwrapped the gifts as number lines called rows.\n"
        "Let acc be 0.\n"
        "\n"
        "Part one:\n"
        "    Santa receives a star for 1.\n"
        "Part two:\n"
        "    Santa receives a star for 2.\n"
    )
    assert program.header == A.Header(1, 2026, line=1, sentence="This is the tale of day 1, 2026.")
    assert [type(s) for s in program.shared] == [A.Unwrap, A.Let]
    assert program.unwrap.format == A.Format.NUMBER_LINES
    assert [p.number for p in program.parts] == [1, 2]
    assert program.parts[1].line == 7


@pytest.mark.parametrize("word", ["one", "1", "One"])
def test_part_one_in_words_or_digits(word):
    program = parse_src(f"Part {word}:\n    Santa receives a star for 1.\n")
    assert program.parts[0].number == 1


@pytest.mark.parametrize(
    ("fmt", "expected"),
    [("text", "text"), ("lines", "lines"), ("blocks", "blocks"), ("numbers", "numbers"),
     ("number lines", "number lines"), ("a floorplan", "floorplan"), ("floorplan", "floorplan")],
)  # fmt: skip
def test_unwrap_formats(fmt, expected):
    (unwrap,) = parse_src(f"The elves unwrapped the gifts as {fmt} called g.\n").shared
    assert unwrap == A.Unwrap(A.Format(expected), "g", line=1, sentence=f"The elves unwrapped the gifts as {fmt} called g.")


def test_header_is_optional():
    assert parse_src("Let x be 1.\n").header is None


def test_notes_become_note_nodes_in_place():
    program = parse_src("Note: setup\nLet x be 1.\nPart one:\n    Note: inside\n    Santa receives a star for x.\n")
    assert program.shared[0] == A.Note("setup", line=1, sentence="Note: setup")
    assert program.parts[0].body[0] == A.Note("inside", line=4, sentence="Note: inside")


def test_if_otherwise_if_otherwise_attach_to_the_if():
    source = (
        "If x is 1:\n"
        "    Whisper 1.\n"
        "Otherwise if x is 2:\n"
        "    Whisper 2.\n"
        "Otherwise:\n"
        "    Whisper 3.\n"
        "Whisper 4.\n"
    )
    first, last = parse_src(source).shared
    assert isinstance(first, A.If) and isinstance(last, A.Whisper)
    assert [br.line for br in first.branches] == [1, 3]
    assert first.otherwise.line == 5 and first.otherwise.sentence == "Otherwise:"
    assert (first.line, first.sentence) == (1, "If x is 1:")


def test_otherwise_attaches_to_the_if_at_the_same_indent():
    source = "If a:\n    If b:\n        Stop.\nOtherwise:\n    Skip.\n"
    (outer,) = parse_src(source).shared
    inner = outer.branches[0].body[0]
    assert inner.otherwise is None
    assert outer.otherwise is not None


def test_recipe_header_body_and_call_before_definition():
    source = (
        "Let n be count paths from 1 and 2.\n"
        "To count paths from place and goal, remembering:\n"
        "    If place is goal:\n"
        "        Report 1.\n"
        "    Report 0.\n"
        "Count paths from 3 and 4.\n"
    )
    program = parse_src(source)
    let, call_stmt = program.shared
    assert A.without_positions(let.value) == A.Call("count paths", "from", (i(1), i(2)), **Z)
    assert A.without_positions(call_stmt) == A.ExprStmt(A.Call("count paths", "from", (i(3), i(4)), **Z), **Z)
    (recipe,) = program.recipes
    assert recipe.name == "count paths" and recipe.prep == "from" and recipe.remembering
    assert [p.name for p in recipe.params] == ["place", "goal"]


def test_call_arguments_stop_at_the_recipe_arity():
    source = "To safe of levels:\n    Report yes.\nIf safe of levels and done:\n    Stop.\n"
    (if_stmt,) = parse_src(source).shared
    assert A.without_positions(if_stmt.branches[0].cond) == b(
        "and", A.Call("safe", "of", (n("levels"),), **Z), n("done")
    )


def test_recipe_param_kind():
    (recipe,) = parse_src("To walk from grid as a floorplan and start:\n    Report.\n").recipes
    assert [(p.name, p.kind) for p in recipe.params] == [("grid", A.Kind.FLOORPLAN), ("start", None)]


# --- Example 1 -------------------------------------------------------------------------------------


def test_example1_parses_exactly():
    assert parse_src(EXAMPLE1_SOURCE) == EXAMPLE1


def test_example1_snapshot():
    text = pprint.pformat(parse(lex(EXAMPLE1_SOURCE)), width=110) + "\n"
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.parent.mkdir(exist_ok=True)
        SNAPSHOT.write_text(text)
    assert text == SNAPSHOT.read_text()


# --- errors -----------------------------------------------------------------------------------------

ERRORS = [
    ("Otherwise:\n    Stop.\n", 1, "'Otherwise' must follow an 'If'"),
    ("Let x be 1.\nOtherwise if x:\n    Stop.\n", 2, "'Otherwise' must follow an 'If'"),
    ("If x:\n    Stop.\nWhisper 1.\nOtherwise:\n    Stop.\n", 4, "'Otherwise' must follow an 'If'"),
    ("If x:\nStop.\n", 1, "indented 4 more spaces"),
    ("If x:\n", 1, "indented 4 more spaces"),
    ("Let x be 1.\n    Stop.\n", 2, "indented"),
    ("Let x be 1:\n    Stop.\n", 1, "end it with '.'"),
    ("If x.\n", 1, "end it with ':'"),
    ("Part three:\n    Stop.\n", 1, "only Part one and Part two"),
    ("Part one:\n    Stop.\nPart one:\n    Stop.\n", 3, "already a part 1"),
    ("Part one:\n    Part two:\n        Stop.\n", 2, "top level"),
    ("Part one:\n    The elves unwrapped the gifts as text called t.\n", 2, "top level"),
    ("Let x be 1.\nThis is the tale of day 1, 2026.\n", 2, "first sentence"),
    ("The elves unwrapped the gifts as text called a.\nThe elves unwrapped the gifts as text called b.\n",
     2, "only once"),
    ("Put x in s.\n", 1, "'into NAME' or 'at the front of NAME'"),
    ("Increase 3.\n", 1, "only a name"),
    ("Let let be 1.\n", 1, "reserved"),
    ("Frobnicate the gizmo.\n", 1, 'I don\'t understand "Frobnicate the gizmo."'),
    ("For each x of xs:\n    Stop.\n", 1, "expected 'in'"),
    ("A stocking called beams holds.\n", 1, "expected a value"),
]  # fmt: skip


@pytest.mark.parametrize(("source", "line", "fragment"), ERRORS, ids=[e[2] + str(k) for k, e in enumerate(ERRORS)])
def test_errors_have_line_and_message(source, line, fragment):
    err = error(source)
    assert err.line == line
    assert fragment in err.message
    assert str(err).startswith(f"line {line}: ")  # suggestions: tests/test_errors.py


def test_error_column_points_at_the_problem():
    err = error("Put x in s.\n")
    assert err.column == 7
