"""Back end: Sack, Chimney, Workshop and Span in checker, emitter and helpers.

Golden cases tests/cases/m2_NAME.gb -> m2_NAME.expected.py. Each AST is built by hand below, exactly as
the parser produces it from the .gb file (line numbers and sentences come from the real lexer), and goes
through the real checker and the emitter. The same files are also checked end to end through
`cli.transpile`, and the hand-built AST must equal the parser's.

Error cells of the issue's table are small inline programs: the checker (or, for `the top of`, the
emitter) must raise an error that names the line and the kind.
"""

import pathlib
import shutil
import subprocess
import sys

import pytest

from gingerbread import ast as A
from gingerbread import checker, cli, lexer, parser
from gingerbread.ast import Format, Kind
from gingerbread.emit import emit, expression
from gingerbread.errors import GingerbreadError
from gingerbread.helpers import REGISTRY
from test_emit_golden import Gb, agg, i, lst, n, op, s, sop, un, x

CASES = pathlib.Path(__file__).resolve().parent / "cases"


class Src(Gb):
    """A `Gb` statement builder for inline source text instead of a case file."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.sentences = {sentence.line: sentence for sentence in lexer.lex(source)}


# --- the golden cases ---------------------------------------------------------------------------------


def m2_sack(g: Gb):
    sk = n("s")
    return g.program(
        g(1, A.Unwrap, Format.NUMBERS, "values"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.SACK, "empty-sack"),
                g(5, A.Create, Kind.SACK, "s", items=(i(1), i(2))),
                g(6, A.Put, i(3), "s"),
                g(7, A.Put, x(A.First, n("values")), "empty-sack"),
                g(8, A.Take, "a", "s"),
                g(9, A.Take, "b", "s", "back"),
                g(10, A.Take, "c", "s", "front"),
                g(11, A.Put, op("add", n("a"), n("b")), "s"),
                g(12, A.Whisper, (n("a"), n("b"), n("c"), sk, n("empty-sack"))),
                g(13, A.Answer, x(A.Top, sk)),
            ),
            g.part(
                15,
                2,
                g(16, A.Let, "pile", x(A.AsKind, n("values"), Kind.SACK)),
                g(17, A.Take, "newest", "pile"),
                g(18, A.Answer, op("add", n("newest"), x(A.Top, n("pile")))),
            ),
        ),
    )


def m2_chimney(g: Gb):
    belt = n("belt")
    return g.program(
        g(1, A.Unwrap, Format.NUMBERS, "values"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.CHIMNEY, "q"),
                g(5, A.Create, Kind.CHIMNEY, "belt", items=(i(1), i(2))),
                g(6, A.Put, i(3), "belt"),
                g(7, A.Put, i(0), "belt", "front"),
                g(8, A.Take, "a", "belt"),
                g(9, A.Take, "b", "belt", "back"),
                g(10, A.Take, "c", "belt", "front"),
                g(11, A.Put, n("c"), "q"),
                g(12, A.Whisper, (n("a"), n("b"), n("c"), belt, n("q"))),
                g(13, A.Answer, x(A.Size, belt)),
            ),
            g.part(
                15,
                2,
                g(16, A.Let, "waiting", x(A.AsKind, n("values"), Kind.CHIMNEY)),
                g(17, A.Take, "head", "waiting"),
                g(18, A.Answer, op("mul", n("head"), x(A.Size, n("waiting")))),
            ),
        ),
    )


def m2_workshop(g: Gb):
    w = n("w")
    return g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.WORKSHOP, "empty-shop"),
                g(5, A.Create, Kind.WORKSHOP, "single", items=(s("solo"),), priority=i(5)),
                g(6, A.Create, Kind.WORKSHOP, "w", items=(s("c"), s("d")), priority=i(3)),
                g(7, A.Put, s("a"), "w", priority=i(1)),
                g(8, A.Put, s("b"), "w", priority=i(2)),
                g(9, A.Put, s("e"), "empty-shop", priority=i(0)),
                g(10, A.Take, "early", "w"),
                g(11, A.Take, "job", "w", priority_name="urgency"),
                g(12, A.Take, "later", "w"),
                g(13, A.Take, "alone", "single"),
                g(
                    14,
                    A.Whisper,
                    (
                        n("early"), n("job"), n("urgency"), n("later"), n("alone"),
                        x(A.Size, w), x(A.Size, n("empty-shop")),
                    ),
                ),  # fmt: skip
                g(15, A.Answer, op("add", n("urgency"), x(A.Size, w))),
            ),
        ),
    )


def m2_span(g: Gb):
    def span(lo, hi):
        return x(A.SpanRange, i(lo), i(hi))

    a = n("a")
    spans = n("spans")
    return g.program(
        g(1, A.Unwrap, Format.NUMBER_LINES, "pairs"),
        g(2, A.Let, "spans", x(A.Generator, "list", x(A.AsKind, n("p"), Kind.SPAN), ("p",), n("pairs"))),
        parts=(
            g.part(
                4,
                1,
                g(5, A.Let, "a", span(1, 5)),
                g(6, A.Let, "b", span(4, 9)),
                g(7, A.Let, "common", x(A.Overlap, a, n("b"))),
                g(8, A.Let, "apart", x(A.Overlap, a, span(6, 7))),
                g(9, A.Whisper, (n("common"), n("apart"), op("within", i(5), a), op("within", i(6), a))),
                g(10, A.Whisper, (x(A.SpanLength, a), x(A.SpanLength, span(3, 3)), op("within", i(7), span(6, 9)))),
                g(11, A.Answer, x(A.Merged, spans)),
            ),
            g.part(
                13,
                2,
                g(14, A.Create, Kind.SPAN, "whole", items=(i(2), i(8))),
                g(15, A.Let, "covered", x(A.Generator, "sum", x(A.SpanLength, n("s")), ("s",), x(A.Merged, spans))),
                g(16, A.Answer, op("add", n("covered"), x(A.SpanLength, n("whole")))),
            ),
        ),
    )


def m2_dijkstra(g: Gb):
    best, place, there = n("best"), n("place"), n("there")
    relax = g.if_(
        g.branch(
            15,
            op("or", op("not_in", there, best), op("lt", n("next-cost"), x(A.Index, best, there))),
            g(16, A.IndexAssign, best, there, n("next-cost")),
            g(17, A.Put, there, "queue", priority=n("next-cost")),
        )
    )
    edge_loop = g(
        11,
        A.ForEach,
        ("edge",),
        n("edges"),
        (
            g(12, A.Unpack, sop("words", n("edge")), ("here", "there", "weight")),
            g.if_(
                g.branch(
                    13,
                    op("eq", n("here"), place),
                    g(14, A.Let, "next-cost", op("add", n("cost"), x(A.Conversion, "number_in", n("weight")))),
                    relax,
                )
            ),
        ),
    )
    loop = g(
        7,
        A.While,
        un("not_empty", n("queue")),
        (
            g(8, A.Take, "place", "queue", priority_name="cost"),
            g.if_(g.branch(9, op("gt", n("cost"), x(A.Index, best, place)), g(10, A.Skip))),
            edge_loop,
        ),
    )
    return g.program(
        g(1, A.Unwrap, Format.LINES, "edges"),
        parts=(
            g.part(
                3,
                1,
                g(4, A.Create, Kind.LEDGER, "best"),
                g(5, A.Create, Kind.WORKSHOP, "queue", items=(s("A"),), priority=i(0)),
                g(6, A.IndexAssign, best, s("A"), i(0)),
                loop,
                g(18, A.Answer, x(A.Index, best, s("E"))),
            ),
        ),
    )


BUILDERS = {f.__name__: f for f in (m2_sack, m2_chimney, m2_workshop, m2_span, m2_dijkstra)}

EXPECTED_STDOUT = {
    "m2_sack": "3 2 1 [5] [4]\npart1: 5\npart2: 11\n",
    "m2_chimney": "0 3 1 deque([2]) deque([1])\npart1: 1\npart2: 8\n",
    "m2_workshop": "a b 2 c solo 1 1\npart1: 3\npart2: None\n",
    "m2_span": "(4, 5) None True False\n5 1 True\npart1: [(1, 3), (4, 8), (10, 12)]\npart2: 18\n",
    "m2_dijkstra": "part1: 7\npart2: None\n",  # A-B-C-D-E: 1 + 2 + 1 + 3
}


def without_line1(text: str) -> str:
    return text.split("\n", 1)[1]


def expected(name: str) -> str:
    return (CASES / f"{name}.expected.py").read_text(encoding="utf-8")


def source(name: str) -> str:
    return (CASES / f"{name}.gb").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", list(BUILDERS))
def test_golden_through_checker_and_emitter(name):
    checked = checker.check(BUILDERS[name](Gb(name)))
    assert without_line1(emit(checked, f"{name}.gb")) == without_line1(expected(name))


@pytest.mark.parametrize("name", list(BUILDERS))
def test_golden_end_to_end_through_the_parser(name):
    assert without_line1(cli.transpile(source(name), f"{name}.gb")) == without_line1(expected(name))


@pytest.mark.parametrize("name", list(BUILDERS))
def test_hand_built_ast_equals_the_parser_ast(name):
    assert parser.parse(lexer.lex(source(name))) == BUILDERS[name](Gb(name))


@pytest.mark.parametrize("name", list(BUILDERS))
def test_ast_covers_every_sentence(name):
    g = Gb(name)
    in_ast = {(node.line, node.sentence) for node in A.walk(BUILDERS[name](g)) if not isinstance(node, A.Program)}
    assert in_ast == {(sentence.line, sentence.text) for sentence in g.sentences.values()}


@pytest.mark.parametrize("name", list(BUILDERS))
def test_golden_runs_on_input(name, tmp_path):
    target = tmp_path / f"{name}.py"
    shutil.copy(CASES / f"{name}.expected.py", target)
    shutil.copy(CASES / f"{name}.input", tmp_path / "input")
    result = subprocess.run([sys.executable, str(target)], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout == EXPECTED_STDOUT[name]


def test_golden_files_compile_on_python_311():
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not installed")
    files = [str(CASES / f"{name}.expected.py") for name in BUILDERS]
    result = subprocess.run(
        [uv, "run", "--no-project", "--python", "3.11", "python", "-c",
         "import sys\nfor f in sys.argv[1:]: compile(open(f, encoding='utf-8').read(), f, 'exec')\n"
         "print(sys.version_info[:2])", *files],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "(3, 11)"


def test_dijkstra_uses_the_workshop_with_tie():
    text = expected("m2_dijkstra")
    assert "TIE = itertools.count()" in text
    assert "heapq.heappush(queue, (next_cost, next(TIE), there))" in text
    assert "cost, _, place = heapq.heappop(queue)" in text


# --- error cells: checker (or emitter) errors naming the line and the kind ----------------------------

HEAD = "The elves unwrapped the gifts as lines called rows.\n\nPart one:\n"


def error_program(create: str, bad: str, create_node, bad_node):
    """Program: rows unwrapped (line 1), `create` on line 4 and `bad` on line 5 inside part one."""
    g = Src(f"{HEAD}    {create}\n    {bad}\n")
    part = g.part(3, 1, g(4, *create_node), g(5, *bad_node))
    return g, g.program(g(1, A.Unwrap, Format.LINES, "rows"), parts=(part,))


CHECKER_ERRORS = {
    # id: (create sentence, create node args, bad sentence, bad node args, words the error must contain)
    "sack-put-front": (
        "A sack called s.", (A.Create, Kind.SACK, "s"),
        "Put 1 at the front of s.", (A.Put, i(1), "s", "front"), ["sack", "front"],
    ),
    "workshop-put-front": (
        "A workshop called w.", (A.Create, Kind.WORKSHOP, "w"),
        "Put 1 at the front of w.", (A.Put, i(1), "w", "front"), ["workshop", "front"],
    ),
    "workshop-put-without-priority": (
        "A workshop called w.", (A.Create, Kind.WORKSHOP, "w"),
        "Put 1 into w.", (A.Put, i(1), "w"), ["workshop", "priority"],
    ),
    "workshop-take-back": (
        "A workshop called w.", (A.Create, Kind.WORKSHOP, "w"),
        "Take v from the back of w.", (A.Take, "v", "w", "back"), ["workshop", "back"],
    ),
    "workshop-take-front": (
        "A workshop called w.", (A.Create, Kind.WORKSHOP, "w"),
        "Take v from the front of w.", (A.Take, "v", "w", "front"), ["workshop", "front"],
    ),
    "sack-take-with-priority": (
        "A sack called s.", (A.Create, Kind.SACK, "s"),
        "Take v and p from s.", (A.Take, "v", "s", "natural", "p"), ["sack", "priorit"],
    ),
    "chimney-take-with-priority": (
        "A chimney called q.", (A.Create, Kind.CHIMNEY, "q"),
        "Take v and p from q.", (A.Take, "v", "q", "natural", "p"), ["chimney", "priorit"],
    ),
    "sack-put-with-priority": (
        "A sack called s.", (A.Create, Kind.SACK, "s"),
        "Put 1 into s with priority 2.", (A.Put, i(1), "s", "back", i(2)), ["sack", "priority"],
    ),
    "take-from-a-list": (
        "A list called xs.", (A.Create, Kind.LIST, "xs"),
        "Take v from xs.", (A.Take, "v", "xs"), ["list", "Take"],
    ),
}  # fmt: skip


def _bad(spec):
    create, create_node, bad, bad_node, _ = spec
    return error_program(create, bad, create_node, bad_node)


@pytest.mark.parametrize("case", list(CHECKER_ERRORS))
def test_error_cell_is_a_checker_error(case):
    g, program = _bad(CHECKER_ERRORS[case])
    with pytest.raises(GingerbreadError) as info:
        checker.check(program)
    assert info.value.line == 5
    for word in CHECKER_ERRORS[case][4]:
        assert word in info.value.message


@pytest.mark.parametrize("case", list(CHECKER_ERRORS))
def test_error_cell_end_to_end(case):
    g, program = _bad(CHECKER_ERRORS[case])
    assert parser.parse(lexer.lex(g.source)) == program
    with pytest.raises(GingerbreadError) as info:
        cli.transpile(g.source, "day01.gb")
    assert info.value.line == 5


def unchecked(program: A.Program) -> A.CheckedProgram:
    """A CheckedProgram without the checker's verb rules, to test the emitter's own guards."""
    kinds, names = {}, {}
    for scope, body in [(A.SHARED_SCOPE, program.shared), *((A.part_scope(p.number), p.body) for p in program.parts)]:
        for stmt in body:
            for node in A.walk(stmt):
                bound = []
                if isinstance(node, A.Unwrap):
                    bound = [(node.name, Kind.LIST)]
                elif isinstance(node, A.Create):
                    bound = [(node.name, node.kind)]
                elif isinstance(node, A.Let):
                    bound = [(node.name, Kind.UNKNOWN)]
                elif isinstance(node, A.Take):
                    bound = [(name, Kind.UNKNOWN) for name in (node.name, node.priority_name) if name]
                for name, kind in bound:
                    kinds.setdefault((scope, name), kind)
                    names.setdefault((scope, name), checker.python_name(name))
    return A.CheckedProgram(program, kinds, names, recipe_calls={}, shared_names=["rows"])


@pytest.mark.parametrize("case", list(CHECKER_ERRORS))
def test_emitter_guards_the_same_cells(case):
    _, program = _bad(CHECKER_ERRORS[case])
    with pytest.raises(GingerbreadError) as info:
        emit(unchecked(program), "day01.gb")
    assert info.value.line == 5
    assert CHECKER_ERRORS[case][4][0] in info.value.message


@pytest.mark.parametrize(
    ("create", "create_node", "kind"),
    [
        ("A chimney called q.", (A.Create, Kind.CHIMNEY, "q"), "chimney"),
        ("A workshop called q.", (A.Create, Kind.WORKSHOP, "q"), "workshop"),
    ],
)
def test_top_of_a_chimney_or_workshop_is_an_emitter_error(create, create_node, kind):
    g, program = error_program(create, "Let t be the top of q.", create_node, (A.Let, "t", x(A.Top, n("q"))))
    assert parser.parse(lexer.lex(g.source)) == program
    checked = checker.check(program)
    with pytest.raises(GingerbreadError) as info:
        emit(checked, "day01.gb")
    assert info.value.line == 5 and kind in info.value.message


@pytest.mark.parametrize(
    ("sentence", "node", "words"),
    [
        ("A workshop called w holds 1, 2.", (A.Create, Kind.WORKSHOP, "w", None, (i(1), i(2))), ["priority"]),
        ("A sack called w holds 1 with priority 2.", (A.Create, Kind.SACK, "w", None, (i(1),), i(2)), ["sack"]),
        ("A span called w holds 1, 2, 3.", (A.Create, Kind.SPAN, "w", None, (i(1), i(2), i(3))), ["two"]),
    ],
)
def test_bad_creation_is_a_checker_error(sentence, node, words):
    g = Src(f"{HEAD}    {sentence}\n")
    program = g.program(g(1, A.Unwrap, Format.LINES, "rows"), parts=(g.part(3, 1, g(4, *node)),))
    assert parser.parse(lexer.lex(g.source)) == program
    with pytest.raises(GingerbreadError) as info:
        checker.check(program)
    assert info.value.line == 4
    for word in words:
        assert word in info.value.message


def test_put_on_unknown_kind_asks_what_it_is():
    g = Src(f"{HEAD}    Let q be the first of rows.\n    Put 1 into q with priority 2.\n")
    program = g.program(
        g(1, A.Unwrap, Format.LINES, "rows"),
        parts=(g.part(3, 1, g(4, A.Let, "q", x(A.First, n("rows"))), g(5, A.Put, i(1), "q", priority=i(2))),),
    )
    assert parser.parse(lexer.lex(g.source)) == program
    with pytest.raises(GingerbreadError) as info:
        checker.check(program)
    assert info.value.line == 5 and "Tell me what q is" in info.value.message


def test_recipe_parameter_kind_annotation_is_the_hook():
    """`from s as a sack` (parsed in the recipes issue) gives the parameter its kind in the checker."""
    pos = {"line": 3, "sentence": "To empty from s as a sack:"}
    body = (A.Take("v", "s", line=4, sentence="Take v from s."),)
    recipe = A.Recipe(("empty",), "from", (A.Param("s", Kind.SACK, **pos),), False, body, **pos)
    shared = (A.Unwrap(Format.LINES, "rows", line=1, sentence="x"),)
    program = A.Program(None, shared, (recipe,), (), line=1, sentence="")
    checked = checker.check(program)
    assert checked.kind(A.recipe_scope("empty"), "s") is Kind.SACK


# --- expressions -----------------------------------------------------------------------------------------


def checked_with(*stmts) -> A.CheckedProgram:
    pos = {"line": 2, "sentence": "S."}
    shared = [A.Unwrap(Format.LINES, "rows", line=1, sentence="U.")]
    shared += [A.Let(name, value, **pos) for name, value in stmts]
    return checker.check(A.Program(None, tuple(shared), line=1, sentence=""))


def text(checked, expr) -> str:
    return expression(checked, A.SHARED_SCOPE, expr)


def test_span_forms():
    c = checked_with(("r", x(A.SpanRange, i(1), i(5))), ("xs", lst(i(1))))
    assert checked_with(("r", x(A.SpanRange, i(1), i(5)))).kind(A.SHARED_SCOPE, "r") is Kind.SPAN
    assert text(c, x(A.SpanRange, op("add", n("xs"), i(1)), i(5))) == "(xs + 1, 5)"
    assert text(c, op("within", op("add", i(1), i(2)), n("r"))) == "r[0] <= 1 + 2 <= r[1]"
    assert text(c, un("not", op("within", i(3), n("r")))) == "not r[0] <= 3 <= r[1]"
    assert text(c, op("within", i(3), x(A.SpanRange, i(1), op("sub", i(9), i(1))))) == "1 <= 3 <= 9 - 1"
    assert text(c, x(A.SpanLength, n("r"))) == "r[1] - r[0] + 1"
    assert text(c, op("mul", x(A.SpanLength, n("r")), i(2))) == "(r[1] - r[0] + 1) * 2"
    assert text(c, x(A.SpanLength, x(A.SpanRange, i(2), op("add", i(4), i(1))))) == "4 + 1 - 2 + 1"
    assert text(c, x(A.Overlap, n("r"), n("r"))) == "overlap(r, r)"
    assert text(c, x(A.Merged, lst(n("r")))) == "merge_spans([r])"
    assert text(c, x(A.AsKind, n("xs"), Kind.SPAN)) == "tuple(xs)"
    assert text(c, x(A.Copy, n("r"))) == "copy.copy(r)"


def test_span_forms_on_another_kind_are_errors():
    c = checked_with(("xs", lst(i(1))))
    for expr in (x(A.SpanLength, n("xs")), op("within", i(1), n("xs")), x(A.Overlap, n("xs"), n("xs"))):
        with pytest.raises(GingerbreadError) as info:
            text(c, expr)
        assert "list" in info.value.message and "span" in info.value.message


def test_sack_and_chimney_expressions():
    c = checked_with(("xs", lst(i(1))))
    assert text(c, x(A.Top, n("xs"))) == "xs[-1]"
    assert text(c, x(A.Top, op("add", n("xs"), n("xs")))) == "(xs + xs)[-1]"
    assert text(c, x(A.AsKind, n("xs"), Kind.SACK)) == "list(xs)"
    assert text(c, x(A.AsKind, n("xs"), Kind.CHIMNEY)) == "deque(xs)"
    with pytest.raises(GingerbreadError):
        text(c, x(A.AsKind, n("xs"), Kind.WORKSHOP))


def test_remove_from_sack_and_chimney_but_not_workshop():
    def emitted(kind):
        g = Src(f"{HEAD}    A {kind} called q.\n    Remove 1 from q.\n")
        program = g.program(
            g(1, A.Unwrap, Format.LINES, "rows"),
            parts=(g.part(3, 1, g(4, A.Create, Kind(kind), "q"), g(5, A.Remove, i(1), "q")),),
        )
        return emit(checker.check(program), "day01.gb")

    assert "    q.remove(1)\n" in emitted("sack")
    assert "    q.remove(1)\n" in emitted("chimney")
    with pytest.raises(GingerbreadError) as info:
        emitted("workshop")
    assert info.value.line == 5 and "workshop" in info.value.message


# --- span helpers: unit tests on the registry source ----------------------------------------------------


def helper(name):
    namespace = {}
    exec(REGISTRY[name].source, namespace)
    return namespace[name]


def test_overlap_is_inclusive():
    overlap = helper("overlap")
    assert overlap((1, 5), (4, 9)) == (4, 5)
    assert overlap((4, 9), (1, 5)) == (4, 5)
    assert overlap((1, 5), (5, 9)) == (5, 5)  # one shared number
    assert overlap((1, 4), (5, 9)) is None  # adjacent, nothing shared
    assert overlap((1, 9), (3, 4)) == (3, 4)
    assert overlap((3, 3), (3, 3)) == (3, 3)
    assert overlap((1, 2), (7, 8)) is None


def test_merge_spans_is_inclusive_and_keeps_adjacent_spans_apart():
    merge_spans = helper("merge_spans")
    assert merge_spans([]) == []
    assert merge_spans([(5, 8), (1, 3), (4, 6)]) == [(1, 3), (4, 8)]
    assert merge_spans([(1, 3), (4, 6)]) == [(1, 3), (4, 6)]  # adjacent: separate
    assert merge_spans([(1, 3), (3, 6)]) == [(1, 6)]  # share 3: merged
    assert merge_spans([(1, 10), (2, 3), (4, 5)]) == [(1, 10)]  # contained
    assert merge_spans([(7, 7), (7, 7)]) == [(7, 7)]
    assert merge_spans(iter([(2, 4), (1, 1)])) == [(1, 1), (2, 4)]
    assert "(1, 3) and (4, 6) stay separate" in REGISTRY["merge_spans"].source


def test_span_helpers_need_no_imports_and_reserve_their_names():
    assert REGISTRY["overlap"].imports == [] and REGISTRY["merge_spans"].imports == []
    assert checker.python_name("overlap") == "overlap_"
    assert checker.python_name("merge-spans") == "merge_spans_"
