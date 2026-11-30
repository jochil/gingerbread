"""`plus`/`minus` with a span operand is a checker error with a hint.

`the span from a to a plus n minus 1` parses as `(the span from a to a) plus n minus 1`, which the
emitter turns into `((a, a) + n - 1)`: a TypeError at runtime. The checker reports it with the line
and suggests parentheses around the end, like the existing `P plus D` (direction) error.
"""

import pytest

from gingerbread import cli
from gingerbread.errors import GingerbreadError

HEADER = "The elves unwrapped the gifts as lines called rows.\nPart one:\n    Let a be 3.\n    Let n be 2.\n"


def body(*lines: str) -> str:
    return HEADER + "".join(f"    {line}\n" for line in lines) + "    Santa receives a star for 1.\n"


def error_of(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        cli.check_only(source, "day01.gb")
    return info.value


@pytest.mark.parametrize("word", ["plus", "minus"])
def test_span_end_without_parentheses_is_an_error_with_the_line(word):
    err = error_of(body(f"Let s be the span from a to a {word} n."))
    assert err.line == 5
    assert f"'{word}' does not work on a span" in err.message
    assert f"the span from A to (B {word} N)" in err.message
    assert "parentheses" in err.message


def test_the_spec_example_reports_the_inner_plus():
    err = error_of(body("Let s be the span from a to a plus n minus 1."))
    assert err.line == 5
    assert "'plus' does not work on a span" in err.message
    assert "Put the end in parentheses" in err.message


@pytest.mark.parametrize("word", ["plus", "minus"])
def test_span_on_the_right_is_an_error(word):
    err = error_of(body(f"Let s be n {word} the span from a to a."))
    assert err.line == 5
    assert f"'{word}' does not work on a span" in err.message


@pytest.mark.parametrize("word", ["plus", "minus"])
def test_a_name_holding_a_span_is_an_error(word):
    err = error_of(body("Let s be the span from a to n.", f"Let t be s {word} 1."))
    assert err.line == 6
    assert f"'{word}' does not work on a span" in err.message
    assert "Build a new span" in err.message


@pytest.mark.parametrize("end", ["(a plus n minus 1)", "(a plus n)", "(a minus 1)", "n"])
def test_parenthesized_end_is_fine(end):
    assert cli.check_only(body(f"Let s be the span from a to {end}."), "day01.gb") == []


def test_parenthesized_end_runs_as_intended():
    python = cli.transpile(body("Let s be the span from a to (a plus n minus 1)."), "day01.gb")
    assert "(a, a + n - 1)" in python


def test_the_direction_error_is_unchanged():
    err = error_of(body("Let p be (0, 0).", "Let q be p plus north."))
    assert err.line == 6
    assert err.message == "Use 'P moved D' to move a place; 'plus' would join the tuples"
