"""Parser: the Search block, its sub-sentences and the shortest-way short form.

Spec: Built-in algorithms -> Search, Grammar reference (`search`, `goalkind`, `searchbody`, `fields`),
Complete examples -> Example 2. The semantic rules (arity, outer assignment, `Avoiding` only on a
floorplan, ...) belong to the checker and are not tested here.
"""

import pytest
import gingerbread.ast as A
from ast_examples import EXAMPLE2, EXAMPLE2_SOURCE
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import lex
from gingerbread.parser import parse
from test_parser_prose import variants

Z = {"line": 0, "sentence": ""}


def parse_src(source: str) -> A.Program:
    return parse(lex(source), check_unique=True)


def first(source: str) -> A.Node:
    """The first top-level statement, positions stripped."""
    return A.without_positions(parse_src(source).shared[0])


def error(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        parse_src(source)
    return info.value


def n(name):
    return A.Name(name, **Z)


def i(value):
    return A.Int(value, **Z)


# --- Example 2 ---------------------------------------------------------------------------------------


def test_example2_parses_exactly():
    assert parse(lex(EXAMPLE2_SOURCE)) == EXAMPLE2


def test_example2_every_sentence_matches_exactly_one_form():
    assert parse_src(EXAMPLE2_SOURCE) == EXAMPLE2


# --- the full body -----------------------------------------------------------------------------------

FULL = """\
Search g for the cheapest way, called best:
    Note: a note before the state.
    A state is a place and the steps.
    Starting from s, 0.
    Starting from t, 1.
    The next states are:
        For each p in the neighbors of place in g:
            Go to p, steps plus 1.
    Every step costs 2.
    Only where steps is less than 10.
    Note: a note in the middle.
    Avoiding "#".
    Stop when place is goal.
    Guessing by the distance from place to goal.
    Remembering the path.
Whisper the path of best.
"""


def test_every_sub_sentence_goes_into_its_field():
    program = parse_src(FULL)
    search, whisper = program.shared
    assert A.without_positions(search) == A.Search(
        n("g"),
        A.GoalKind.CHEAPEST,
        "best",
        state=A.SearchState(("place", "steps"), **Z),
        starts=(A.SearchStart((n("s"), i(0)), **Z), A.SearchStart((n("t"), i(1)), **Z)),
        next_states=A.SearchNextStates(
            (
                A.ForEach(
                    ("p",),
                    A.Neighbors(n("place"), n("g"), **Z),
                    (A.GoTo((n("p"), A.BinOp("add", n("steps"), i(1), **Z)), **Z),),
                    **Z,
                ),
            ),
            **Z,
        ),
        cost=A.SearchCost(i(2), **Z),
        only_where=A.SearchOnlyWhere(A.BinOp("lt", n("steps"), i(10), **Z), **Z),
        avoiding=A.SearchAvoiding("#", **Z),
        stop_when=A.SearchStopWhen(A.BinOp("eq", n("place"), n("goal"), **Z), **Z),
        guess=A.SearchGuess(A.MathFunc("distance", (n("place"), n("goal")), **Z), **Z),
        remember_path=A.SearchRememberPath(**Z),
        notes=(A.Note("a note before the state.", **Z), A.Note("a note in the middle.", **Z)),
        **Z,
    )
    assert A.without_positions(whisper) == A.Whisper((A.PathOf("best", **Z),), **Z)


def test_sub_sentences_keep_their_own_line_and_sentence():
    search = parse_src(FULL).shared[0]
    assert (search.line, search.sentence) == (1, "Search g for the cheapest way, called best:")
    assert (search.notes[0].line, search.notes[1].line) == (2, 11)
    assert (search.state.line, search.state.sentence) == (3, "A state is a place and the steps.")
    assert [s.line for s in search.starts] == [4, 5]
    assert search.next_states.line == 6
    assert search.next_states.body[0].body[0].line == 8
    assert [search.cost.line, search.only_where.line, search.avoiding.line] == [9, 10, 12]
    assert [search.stop_when.line, search.guess.line, search.remember_path.line] == [13, 14, 15]
    assert search.remember_path.sentence == "Remembering the path."


def test_minimal_search_has_defaults():
    assert first("Search g for every way, called w:\n    Starting from s.\n") == A.Search(
        n("g"), A.GoalKind.EVERY_WAY, "w", starts=(A.SearchStart((n("s"),), **Z),), **Z
    )


@pytest.mark.parametrize(
    ("goal", "kind"),
    [
        ("the shortest way", A.GoalKind.SHORTEST),
        ("shortest way", A.GoalKind.SHORTEST),
        ("the cheapest way", A.GoalKind.CHEAPEST),
        ("a cheapest way", A.GoalKind.CHEAPEST),
        ("every reachable state", A.GoalKind.EVERY_REACHABLE),
        ("every way", A.GoalKind.EVERY_WAY),
    ],
)
def test_goal_kinds(goal, kind):
    search = first(f"Search g for {goal}, called r:\n    Starting from s.\n")
    assert search.goal == kind


def test_comma_before_called_is_optional():
    with_comma = first("Search g for every way, called w:\n    Starting from s.\n")
    assert first("Search g for every way called w:\n    Starting from s.\n") == with_comma


def test_space_is_a_postfix_expression():
    search = first("Search lines read as a floorplan for every way, called w:\n    Starting from s.\n")
    assert search.space == A.ReadAsFormat(n("lines"), A.Format.FLOORPLAN, **Z)


def test_single_field_and_article_free_fields():
    src = "Search g for every way, called w:\n    A state is pos.\n    Starting from s.\n"
    assert first(src).state == A.SearchState(("pos",), **Z)
    src = "Search g for every way, called w:\n    A state is a, b and an.\n    Starting from 1, 2, 3.\n"
    assert first(src).state == A.SearchState(("a", "b", "an"), **Z)


def test_go_to_may_be_nested_anywhere_in_the_next_states_block():
    src = (
        "Search g for every reachable state, called r:\n"
        "    Starting from s.\n"
        "    The next states are:\n"
        "        If state is 1:\n"
        "            For every k from 1 to 3:\n"
        "                Go to state plus k.\n"
        "        Otherwise:\n"
        "            Go to state minus 1.\n"
    )
    (if_stmt,) = first(src).next_states.body
    assert if_stmt.otherwise.body == (A.GoTo((A.BinOp("sub", n("state"), i(1), **Z),), **Z),)


def test_search_inside_a_part_and_a_recipe():
    src = (
        "To count from g:\n"
        "    Search g for every way, called w:\n"
        "        Starting from 0.\n"
        "    Report w.\n"
        "Part one:\n"
        "    Search g for the shortest way, called s:\n"
        "        Starting from 0.\n"
        "        Stop when state is 9.\n"
        "    Santa receives a star for s.\n"
    )
    program = parse_src(src)
    assert isinstance(program.recipes[0].body[0], A.Search)
    assert program.parts[0].body[0].stop_when.line == 8


def test_go_to_permission_ends_with_the_next_states_block():
    src = (
        "Search g for every way, called w:\n"
        "    Starting from 0.\n"
        "    The next states are:\n"
        "        Go to state plus 1.\n"
        "For each x in xs:\n"
        "    Go to x.\n"
    )
    err = error(src)
    assert err.line == 6
    assert "next states" in err.message


# --- prose variants: narrators, `then`, articles -----------------------------------------------------

SEARCH_BODY = "\n    Starting from s.\n"
OPENERS = variants("Search g for the shortest way, called r:")


@pytest.mark.parametrize("opener", OPENERS)
def test_search_opener_variants(opener):
    assert first(opener + SEARCH_BODY) == first("Search g for the shortest way, called r:" + SEARCH_BODY)


def _go_to_node(sentence: str) -> A.Node:
    src = f"Search g for every way, called w:\n    Starting from s.\n    The next states are:\n        {sentence}\n"
    return first(src).next_states.body[0]


@pytest.mark.parametrize("sentence", variants("Go to state plus 1, 2."))
def test_go_to_variants(sentence):
    assert _go_to_node(sentence) == A.GoTo((A.BinOp("add", n("state"), i(1), **Z), i(2)), **Z)


def test_variants_cover_narrators_and_past_tense():
    assert "The elves searched g for the shortest way, called r:" in OPENERS
    assert "We went to state plus 1, 2." in variants("Go to state plus 1, 2.")


@pytest.mark.parametrize(
    "sentence",
    ["Remembering path.", "Remembering a path.", "The state is a place and a run.", "State is place and run."],
)
def test_article_variants_in_sub_sentences(sentence):
    src = "Search g for every way, called w:\n    {}\n    Starting from s.\n"
    if sentence.startswith("Remembering"):
        src = "Search g for every way, called w:\n    Starting from s.\n    {}\n"
    search = first(src.format(sentence))
    if sentence.startswith("Remembering"):
        assert search.remember_path == A.SearchRememberPath(**Z)
    else:
        assert search.state == A.SearchState(("place", "run"), **Z)


def test_next_states_without_article():
    src = "Search g for every way, called w:\n    Starting from s.\n    Next states are:\n        Go to s.\n"
    assert first(src).next_states is not None


# --- short form --------------------------------------------------------------------------------------


def test_short_form():
    assert first("The shortest way through maze from start to goal, is called steps.\n") == A.ShortestWay(
        n("maze"), n("start"), n("goal"), "steps", **Z
    )


def test_short_form_with_avoiding():
    src = 'The shortest way through maze from the top-left of maze to goal, avoiding "#", is called steps.\n'
    assert first(src) == A.ShortestWay(
        n("maze"), A.Corner("top-left", n("maze"), **Z), n("goal"), "steps", "#", **Z
    )


@pytest.mark.parametrize(
    "variant",
    [
        "The shortest way through maze from start to goal is called steps.",
        "Shortest way through maze from start to goal, is called steps.",
        "Then the shortest way through maze from start to goal, is called steps.",
    ],
)
def test_short_form_variants(variant):
    assert first(variant) == first("The shortest way through maze from start to goal, is called steps.")


def test_short_form_keeps_line_and_sentence():
    src = "Let x be 1.\nThe shortest way through maze from s to q, is called n.\n"
    node = parse_src(src).shared[1]
    assert (node.line, node.sentence) == (2, "The shortest way through maze from s to q, is called n.")


def test_short_form_matches_the_long_form_with_grid_defaults():
    """The AST keeps the short form as its own node (ast.ShortestWay; the emitter expands it). Its
    parts are exactly what the long form with grid defaults spells out."""
    short = first('The shortest way through maze from s to q, avoiding "#", is called steps.\n')
    long = first(
        "Search maze for the shortest way, called steps:\n"
        "    Starting from s.\n"
        '    Avoiding "#".\n'
        "    Stop when place is q.\n"
    )
    assert long.goal == A.GoalKind.SHORTEST
    assert long.state is None and long.next_states is None  # grid default: one field `place`
    assert (short.grid, short.name) == (long.space, long.name)
    assert long.starts == (A.SearchStart((short.start,), **Z),)
    assert long.stop_when.cond == A.BinOp("eq", n("place"), short.goal, **Z)
    assert long.avoiding.text == short.avoiding


def test_ordinary_assign_still_works():
    assert first("the size of xs is called k.\n") == A.Assign(A.Size(n("xs"), **Z), "k", **Z)


# --- parse errors (purely syntactic rules) -----------------------------------------------------------

SEARCH = "Search g for every way, called w:\n"

ERRORS = [
    # `Go to` outside `The next states are:`
    ("Go to 1.\n", 1, "'Go to …' only belongs inside a 'The next states are:'"),
    ("For each x in xs:\n    Go to x.\n", 2, "'Go to …' only belongs inside"),
    (SEARCH + "    Starting from 0.\n    Go to 1.\n", 3, "'Go to …' only belongs inside the 'The next states are:'"),
    # `A state is` only as the first line of a search body
    ("A state is a place.\n", 1, "only valid as the first line of a Search block"),
    (SEARCH + "    Starting from 0.\n    A state is a place.\n", 3, "must be the first line"),
    ("Part one:\n    A state is a place.\n", 2, "only valid as the first line"),
    # sub-sentences outside a Search block
    ("Starting from 0.\n", 1, "'Starting from …' only belongs directly inside a 'Search"),
    ("The next states are:\n    Go to 1.\n", 1, "'The next states are:' only belongs directly inside"),
    ("Every step costs 1.\n", 1, "'Every step costs …' only belongs directly inside"),
    ("Only where x.\n", 1, "'Only where …' only belongs directly inside"),
    ('Avoiding "#".\n', 1, "'Avoiding …' only belongs directly inside"),
    ("If x:\n    Stop when x.\n", 2, "'Stop when …' only belongs directly inside"),
    ("Guessing by 1.\n", 1, "'Guessing by …' only belongs directly inside"),
    ("Remembering the path.\n", 1, "'Remembering the path.' only belongs directly inside"),
    # sub-sentences nested inside the next-states block are misplaced too
    (SEARCH + "    Starting from 0.\n    The next states are:\n        Stop when yes.\n", 4,
     "'Stop when …' only belongs directly inside"),
    # fixed order
    (SEARCH + "    Starting from 0.\n    Stop when yes.\n    Every step costs 1.\n", 4,
     "'Every step costs …' is out of order"),
    (SEARCH + "    Starting from 0.\n    Every step costs 1.\n    Starting from 1.\n", 4,
     "'Starting from …' is out of order"),
    (SEARCH + "    Starting from 0.\n    Remembering the path.\n    Guessing by 1.\n", 4,
     "'Guessing by …' is out of order"),
    (SEARCH + "    Starting from 0.\n    Only where yes.\n    The next states are:\n        Go to 1.\n", 4,
     "'The next states are:' is out of order"),
    # at most once (except Starting from)
    (SEARCH + "    Starting from 0.\n    Stop when yes.\n    Stop when no.\n", 4, "only one 'Stop when …'"),
    (SEARCH + "    A state is a.\n    A state is b.\n    Starting from 0.\n", 3, "must be the first line"),
    # Starting from is required in the long form
    ("Let x be 1.\n" + SEARCH + "    Stop when yes.\n", 2, "at least one 'Starting from …'"),
    # only search sentences directly inside the block
    (SEARCH + "    Starting from 0.\n    Let x be 1.\n", 3, "only the search sentences"),
    (SEARCH + "    Starting from 0.\n    If x:\n        Stop.\n", 3, "only the search sentences"),
    # block structure
    (SEARCH, 1, "indented 4 more spaces"),
    (SEARCH + "    Starting from 0.\n        Stop when yes.\n", 3, "indented further"),
    (SEARCH + "    Starting from 0.\n    The next states are:\n    Stop when yes.\n", 3, "indented 4 more spaces"),
    # sentence-level errors
    ("Search g for the longest way, called w:\n    Starting from 0.\n", 1, "expected the goal of the search"),
    ("Search g for every way:\n    Starting from 0.\n", 1, "expected 'called'"),
    ("Search g for every way, called w.\n", 1, "end it with ':'"),
    (SEARCH + "    Starting from 0.\n    Avoiding hash.\n", 3, "in double quotes"),
    (SEARCH + "    Starting from 0.\n    Stop when yes:\n        Stop.\n", 3, "end it with '.'"),
    ("The shortest way through g from s, is called n.\n", 1, "expected 'to'"),
    ("The shortest way through g from s to q, avoiding x, is called n.\n", 1, "in double quotes"),
]  # fmt: skip


@pytest.mark.parametrize(("source", "line", "fragment"), ERRORS, ids=[f"{e[1]}:{e[2]}" for e in ERRORS])
def test_search_parse_errors_have_the_right_line(source, line, fragment):
    err = error(source)
    assert err.line == line
    assert fragment in err.message


def test_misspelled_sub_sentence_suggests_its_template():
    err = error(SEARCH + "    Starting at 0.\n")
    assert err.line == 2
    assert "Starting from X, X." in err.suggestions
