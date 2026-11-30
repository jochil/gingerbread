"""Checker: the rules of the Search block.

Spec: Built-in algorithms -> Search (Rules), Code generation rules (Name hygiene). Every rule has a
failing program and the line the error must point at. Programs are written as .gb source; the
parser is merged and stable, so these tests read like the language.
"""

import pytest

from ast_examples import EXAMPLE2, EXAMPLE2_CHECKED
from gingerbread import ast
from gingerbread.ast import Kind
from gingerbread.checker import check, expand_shortest_way, search_fields
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import lex
from gingerbread.parser import parse

HEAD = "The elves unwrapped the gifts as a floorplan called grid.\nPart one:\n"  # body starts on line 3


def checked(body: str) -> ast.CheckedProgram:
    return check(parse(lex(HEAD + body)))


def error(body: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        checked(body)
    return info.value


def test_example2_checks_to_the_shared_checked_program():
    assert check(EXAMPLE2) == EXAMPLE2_CHECKED


# --- fields -------------------------------------------------------------------------------------------


def test_fields_default_to_state_and_place_on_a_floorplan():
    prog = checked(
        "    Search grid for the shortest way, called a:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Search 5 for the shortest way, called b:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        "            Go to state plus 1.\n"
        "        Stop when state is 5.\n"
        "    Santa receives a star for a plus b.\n"
    )
    assert prog.kinds[("part1/search:a", "place")] is Kind.UNKNOWN
    assert prog.kinds[("part1/search:b", "state")] is Kind.UNKNOWN
    assert ("part1/search:a", "state") not in prog.kinds


def test_search_fields_helper():
    search = parse(lex(HEAD + "    Search grid for every way, called w:\n        Starting from 0.\n"
                       "        Stop when place is 1.\n")).parts[0].body[0]  # fmt: skip
    assert search_fields(search) == ("place",)
    assert search_fields(EXAMPLE2.parts[0].body[0]) == ("place", "heading", "run")


def test_names_inside_next_states_live_in_the_search_scope():
    prog = checked(
        "    Search 0 for every reachable state, called r:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        "            Let up be state plus 1.\n"
        "            If up is less than 5:\n"
        "                Go to up.\n"
        "    Santa receives a star for the size of r.\n"
    )
    assert ("part1/search:r", "up") in prog.kinds
    assert ("part1", "up") not in prog.kinds


def test_field_names_are_not_visible_after_the_search():
    err = error(
        "    Search grid for every reachable state, called r:\n"
        "        Starting from (0, 0).\n"
        "    Santa receives a star for place.\n"
    )
    assert err.line == 5


def test_a_search_reads_enclosing_names():
    prog = checked(
        "    Let goal be (2, 2).\n"
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is goal.\n"
        "    Santa receives a star for r.\n"
    )
    assert prog.kinds[("part1", "r")] is Kind.UNKNOWN


def test_two_fields_with_the_same_name():
    err = error(
        "    Search 0 for every reachable state, called r:\n"
        "        A state is a place and a place.\n"
        "        Starting from 0, 0.\n"
        "        The next states are:\n"
        "            Go to place, place.\n"
    )
    assert err.line == 4
    assert "two fields" in err.message


def test_no_next_states_needs_a_floorplan():
    err = error("    Let xs be [1, 2].\n    Search xs for every reachable state, called r:\n        Starting from 0.\n")
    assert err.line == 4
    assert "The next states are" in err.message


def test_several_fields_need_next_states():
    err = error(
        "    Search grid for every reachable state, called r:\n"
        "        A state is a place and a heading.\n"
        "        Starting from (0, 0), east.\n"
    )
    assert err.line == 4
    assert "several fields" in err.message


def test_one_named_field_takes_the_grid_default():
    prog = checked(
        "    Search grid for every reachable state, called r:\n"
        "        A state is a spot.\n"
        "        Starting from (0, 0).\n"
        "    Santa receives a star for the size of r.\n"
    )
    assert ("part1/search:r", "spot") in prog.kinds


# --- arity of Starting from / Go to ---------------------------------------------------------------------


def test_starting_from_needs_one_value_per_field():
    err = error(
        "    Search grid for the cheapest way, called heat:\n"
        "        A state is a place, a heading and a run.\n"
        "        Starting from (0, 0), east, 0.\n"
        "        Starting from (0, 0), south.\n"
        "        The next states are:\n"
        "            Go to place, heading, run.\n"
    )
    assert err.line == 6
    assert "3 fields (place, heading and run)" in err.message
    assert "gives 2 values" in err.message


def test_starting_from_with_one_field():
    err = error(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0), 1.\n"
        "        Stop when place is (1, 1).\n"
    )
    assert err.line == 4
    assert "1 field (place)" in err.message


def test_go_to_needs_one_value_per_field():
    err = error(
        "    Search grid for the cheapest way, called heat:\n"
        "        A state is a place and a run.\n"
        "        Starting from (0, 0), 0.\n"
        "        The next states are:\n"
        "            For each next in the neighbors of place in grid:\n"
        "                Go to next.\n"
    )
    assert err.line == 8
    assert "'Go to' gives 1 value" in err.message


def test_go_to_outside_a_search_is_an_error():
    stmt = ast.GoTo((ast.Int(1, line=3, sentence="Go to 1."),), line=3, sentence="Go to 1.")
    prog = ast.Program(None, (), (), (ast.Part(1, (stmt,), line=2, sentence="Part one:"),), line=1, sentence="")
    with pytest.raises(GingerbreadError) as info:
        check(prog)
    assert info.value.line == 3


def test_a_search_needs_a_start():
    search = ast.Search(ast.Int(0, line=3, sentence="s"), ast.GoalKind.SHORTEST, "r", line=3, sentence="s")
    prog = ast.Program(None, (), (), (ast.Part(1, (search,), line=2, sentence="Part one:"),), line=1, sentence="")
    with pytest.raises(GingerbreadError) as info:
        check(prog)
    assert info.value.line == 3
    assert "Starting from" in info.value.message


# --- no outer assignment ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sentence",
    [
        "Let sum-so-far be 1.",
        "sum-so-far is now 2.",
        "Increase sum-so-far.",
        "Multiply sum-so-far by 2.",
        "3 is called sum-so-far.",
    ],
)
def test_no_outer_assignment_from_the_next_states_block(sentence):
    err = error(
        "    Let sum-so-far be 0.\n"
        "    Search 0 for every reachable state, called r:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        f"            {sentence}\n"
        "            Go to state plus 1.\n"
    )
    assert err.line == 7
    assert "read the result after the search" in err.message


def test_no_outer_assignment_through_a_loop_variable():
    err = error(
        "    Let k be 0.\n"
        "    Search 0 for every reachable state, called r:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        "            For every k from 1 to 2:\n"
        "                Go to state plus k.\n"
    )
    assert err.line == 7


def test_report_and_answer_inside_a_search():
    body = (
        "    Search 0 for every reachable state, called r:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        "            {}\n"
    )
    assert error(body.format("Santa receives a star for 1.")).line == 6


# --- Avoiding ----------------------------------------------------------------------------------------------


def test_avoiding_only_on_a_floorplan():
    err = error(
        "    Let rows be [1].\n"
        "    Search rows for the shortest way, called r:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        "            Go to state plus 1.\n"
        '        Avoiding "#".\n'
        "        Stop when state is 3.\n"
    )
    assert err.line == 8
    assert "floorplan" in err.message


def test_avoiding_needs_a_place_field():
    err = error(
        "    Search grid for the shortest way, called r:\n"
        "        A state is a spot and a run.\n"
        "        Starting from (0, 0), 0.\n"
        "        The next states are:\n"
        "            Go to spot, run.\n"
        '        Avoiding "#".\n'
        "        Stop when run is 3.\n"
    )
    assert err.line == 8
    assert "place" in err.message


def test_avoiding_with_a_place_field_and_next_states():
    checked(
        "    Search grid for the shortest way, called r:\n"
        "        A state is a place and a run.\n"
        "        Starting from (0, 0), 0.\n"
        "        The next states are:\n"
        "            Go to place, run plus 1.\n"
        '        Avoiding "#".\n'
        "        Stop when run is 3.\n"
        "    Santa receives a star for r.\n"
    )


def test_a_field_may_not_hide_the_searched_floorplan():
    err = error(
        "    Search grid for every reachable state, called r:\n"
        "        A state is grid.\n"
        "        Starting from (0, 0).\n"
    )
    assert err.line == 3
    assert "hides" in err.message


# --- Guessing by ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("goal", "cost", "ok"),
    [
        ("the cheapest way", "", True),
        ("the shortest way", "        Every step costs 2.\n", True),
        ("the shortest way", "", False),
    ],
)
def test_guessing_only_with_the_cheapest_way_or_costs(goal, cost, ok):
    body = (
        f"    Search grid for {goal}, called r:\n"
        "        Starting from (0, 0).\n"
        f"{cost}"
        "        Stop when place is (2, 2).\n"
        "        Guessing by the distance from place to (2, 2).\n"
        "    Santa receives a star for r.\n"
    )
    if ok:
        checked(body)
    else:
        err = error(body)
        assert err.line == 6
        assert "cheapest way" in err.message


@pytest.mark.parametrize("goal", ["every reachable state", "every way"])
def test_guessing_never_with_flood_fill_or_counting(goal):
    stop = "        Stop when place is (2, 2).\n" if goal == "every way" else ""
    err = error(
        f"    Search grid for {goal}, called r:\n"
        "        Starting from (0, 0).\n"
        f"{stop}"
        "        Guessing by 1.\n"
    )
    assert "Guessing by" in err.message


# --- goal kinds ----------------------------------------------------------------------------------------------


def test_every_reachable_state_is_a_ledger_and_the_ways_are_unknown():
    prog = checked(
        "    Search grid for every reachable state, called seen:\n"
        "        Starting from (0, 0).\n"
        "    Search grid for every way, called ways:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for the size of seen plus ways.\n"
    )
    assert prog.kinds[("part1", "seen")] is Kind.LEDGER
    assert prog.kinds[("part1", "ways")] is Kind.UNKNOWN


def test_the_flood_fill_ledger_works_with_ledger_verbs():
    checked(
        "    Search grid for every reachable state, called seen:\n"
        "        Starting from (0, 0).\n"
        "    For each place and distance in seen:\n"
        "        Whisper place, distance.\n"
    )


def test_flood_fill_has_no_goal():
    err = error(
        "    Search grid for every reachable state, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
    )
    assert err.line == 5


def test_every_way_needs_a_goal():
    err = error("    Search grid for every way, called r:\n        Starting from (0, 0).\n")
    assert err.line == 3
    assert "Stop when" in err.message


@pytest.mark.parametrize(
    ("goal", "sentence", "line"),
    [
        ("every reachable state", "Every step costs 2.", 5),
        ("every way", "Every step costs 2.", 5),
        ("every way", "Remembering the path.", 6),
    ],
)
def test_costs_and_paths_only_for_ways(goal, sentence, line):
    stop = "        Stop when place is (1, 1).\n" if goal == "every way" else ""
    if sentence.startswith("Every"):
        body = f"        {sentence}\n{stop}"
    else:
        body = f"{stop}        {sentence}\n"
    err = error(f"    Search grid for {goal}, called r:\n        Starting from (0, 0).\n{body}")
    assert err.line == line


def test_remembering_the_path_needs_a_goal():
    err = error(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Remembering the path.\n"
    )
    assert err.line == 5


# --- the path of NAME ----------------------------------------------------------------------------------------


def test_the_path_of_a_remembering_search():
    checked(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "        Remembering the path.\n"
        "    Santa receives a star for the size of the path of r.\n"
    )


def test_the_path_of_needs_remembering_the_path():
    err = error(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for the size of the path of r.\n"
    )
    assert err.line == 6
    assert "Remembering the path" in err.message


def test_the_path_of_a_name_that_is_not_a_search():
    err = error("    Let r be 1.\n    Santa receives a star for the path of r.\n")
    assert err.line == 4


def test_the_path_is_gone_once_the_name_is_rebound():
    err = error(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "        Remembering the path.\n"
        "    r is now 3.\n"
        "    Santa receives a star for the path of r.\n"
    )
    assert err.line == 8


def test_the_path_of_a_shared_search_is_not_kept_in_a_part():
    source = (
        "The elves unwrapped the gifts as a floorplan called grid.\n"
        "Search grid for the shortest way, called r:\n"
        "    Starting from (0, 0).\n"
        "    Stop when place is (1, 1).\n"
        "    Remembering the path.\n"
        "Part one:\n"
        "    Santa receives a star for the path of r.\n"
    )
    with pytest.raises(GingerbreadError) as info:
        check(parse(lex(source)))
    assert info.value.line == 7


# --- hygiene: user names vs. the search's internal names --------------------------------------------------


def test_a_user_name_may_not_take_a_search_internal_name():
    err = error(
        "    Let heat-best be 1.\n"
        "    Search grid for the cheapest way, called heat:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for heat plus heat-best.\n"
    )
    assert err.line == 3
    assert "heat_best" in err.message


def test_a_name_inside_the_search_may_not_take_an_internal_name():
    err = error(
        "    Search 0 for every reachable state, called r:\n"
        "        Starting from 0.\n"
        "        The next states are:\n"
        "            Let r-queue be state plus 1.\n"
        "            Go to r-queue.\n"
    )
    assert err.line == 6


def test_a_shared_name_may_not_take_an_internal_name_of_a_part_search():
    source = (
        "The elves unwrapped the gifts as a floorplan called grid.\n"
        "Let way-seen be 1.\n"
        "Part one:\n"
        "    Search grid for the shortest way, called way:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for way.\n"
    )
    with pytest.raises(GingerbreadError) as info:
        check(parse(lex(source)))
    assert info.value.line == 2


def test_two_searches_whose_names_clash():
    err = error(
        "    Search grid for the shortest way, called a:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Search grid for the shortest way, called a-best:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
    )
    assert err.line == 6
    assert "a_best" in err.message


def test_the_same_internal_name_in_another_part_is_fine():
    source = (
        "The elves unwrapped the gifts as a floorplan called grid.\n"
        "Part one:\n"
        "    Let heat-best be 1.\n"
        "    Santa receives a star for heat-best.\n"
        "Part two:\n"
        "    Search grid for the shortest way, called heat:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for heat.\n"
    )
    check(parse(lex(source)))


def test_two_searches_with_the_same_name_in_one_part():
    err = error(
        "    Search grid for the shortest way, called a:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Search grid for the shortest way, called a:\n"
        "        Starting from (1, 1).\n"
        "        Stop when place is (0, 0).\n"
    )
    assert err.line == 6
    assert "already a search called a" in err.message


def test_two_differently_named_searches_in_one_part():
    prog = checked(
        "    Search grid for the shortest way, called there:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Search grid for the shortest way, called home:\n"
        "        Starting from (1, 1).\n"
        "        Stop when place is (0, 0).\n"
        "    Santa receives a star for there plus home.\n"
    )
    assert ("part1/search:there", "place") in prog.kinds
    assert ("part1/search:home", "place") in prog.kinds


# --- the short form ----------------------------------------------------------------------------------------


def test_short_form_is_checked_as_its_long_form():
    prog = checked('    The shortest way through grid from (0, 0) to (1, 1), avoiding "#", is called r.\n'
                   "    Santa receives a star for r.\n")  # fmt: skip
    assert prog.kinds[("part1/search:r", "place")] is Kind.UNKNOWN
    assert prog.kinds[("part1", "r")] is Kind.UNKNOWN


def test_expand_shortest_way():
    source = HEAD + '    The shortest way through grid from s to e, avoiding "#", is called r.\n'
    short = parse(lex(source)).parts[0].body[0]
    long = expand_shortest_way(short)
    assert long.goal is ast.GoalKind.SHORTEST
    assert long.name == "r" and long.space == short.grid
    assert long.state is None and long.next_states is None
    assert [start.values for start in long.starts] == [(short.start,)]
    assert long.avoiding.text == "#"
    assert long.stop_when.cond == ast.BinOp("eq", ast.Name("place", line=3, sentence=short.sentence), short.goal,
                                            line=3, sentence=short.sentence)  # fmt: skip
    assert long.starts[0].sentence == long.avoiding.sentence == long.stop_when.sentence == ""


def test_short_form_needs_a_floorplan():
    err = error("    Let xs be [1].\n    The shortest way through xs from 0 to 1, is called r.\n")
    assert err.line == 4
    assert "floorplan" in err.message


def test_short_form_goal_may_not_be_called_place():
    err = error("    Let place be (1, 1).\n    The shortest way through grid from (0, 0) to place, is called r.\n")
    assert err.line == 4
    assert "place" in err.message


def test_short_form_inner_names_are_checked_for_hygiene():
    err = error("    Let r-seen be 1.\n    The shortest way through grid from (0, 0) to (1, 1), is called r.\n")
    assert err.line == 3
