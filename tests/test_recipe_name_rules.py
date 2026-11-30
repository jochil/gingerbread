"""Recipe names may not clash with keywords and value forms (spec: Usage manual -> Recipes).

`recipe_header` used to accept any words before the preposition, so `To size of xs:` made `size of
rows` a call while `the size of rows` stayed `len(rows)`, and `To the best of p:` could never be
called. Two rules now hold, checked in parser pass 1 and reported at the header line with a
suggested name:

1. No word of the name is an article, a kind word, a direction, a corner or a reserved word
   (`count` and `holds` excepted, see RECIPE_NAME_RESERVED_OK).
2. The name plus its preposition and a value-form head (VALUE_HEADS) may not start the same way.
"""

import subprocess
import sys

import pytest

import gingerbread.ast as A
from gingerbread import cli
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import lex
from gingerbread.parser import (
    ARTICLE_OPTIONAL_HEADS,
    ARTICLES,
    RECIPE_NAME_RESERVED_OK,
    RESERVED,
    VALUE_HEADS,
    parse,
    recipe_name_problem,
    suggest_recipe_name,
)

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def header_error(header: str, before: str = "") -> GingerbreadError:
    """The error for a program whose recipe header is `header` (on line 2, or later with `before`)."""
    source = HEADER + before + f"{header}\n    Report 1.\n"
    with pytest.raises(GingerbreadError) as info:
        parse(lex(source))
    return info.value


def run(source: str, tmp_path, stdin: str) -> str:
    python = cli.transpile(source, "day01.gb")
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


# --- rule 1: words of the name -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "header, word, why, suggestion",
    [
        ("To north of p:", "north", "a direction", "To my-north of p:"),
        ("To top-left of g:", "top-left", "a corner", "To my-top-left of g:"),
        ("To the best of p:", "the", "an article", "To best of p:"),
        ("To a best of p:", "a", "an article", "To best of p:"),
        ("To fresh span of entry:", "span", "a kind word", "To fresh range of entry:"),
        ("To shortest list with xs:", "list", "a kind word", "To shortest row with xs:"),
        ("To walk roads from p:", "roads", "a kind word", "To walk from p:"),
        ("To add up of xs:", "add", "a reserved word", "To up of xs:"),
        ("To rudolph count from n:", "rudolph", "a reserved word", "To count from n:"),
        ("To tidy and sort of xs:", "and", "a reserved word", "To tidy sort of xs:"),
    ],
)
def test_rule_1_rejects_the_word(header, word, why, suggestion):
    err = header_error(header)
    assert err.line == 2
    assert f"uses '{word}', which is {why}" in err.message
    assert err.suggestions == [suggestion]


def test_rule_1_checks_every_word_not_only_the_first():
    assert "'span', which is a kind word" in header_error("To fresh span of entry:").message
    assert recipe_name_problem(("fresh", "range"), "of") is None


def test_rule_1_suggestion_keeps_the_parameters_as_written():
    err = header_error("To fresh span of Entry as a list, remembering:")
    assert err.suggestions == ["To fresh range of Entry as a list, remembering:"]


def test_count_and_holds_stay_usable():
    """The spec's and manual's own recipe names use them (`count paths from`, `winning holds for`)."""
    assert RECIPE_NAME_RESERVED_OK == {"count", "holds"} and RECIPE_NAME_RESERVED_OK <= RESERVED
    assert recipe_name_problem(("count", "paths"), "from") is None
    assert recipe_name_problem(("winning", "holds"), "for") is None


def test_every_other_reserved_word_and_every_article_is_rejected():
    for word in sorted((RESERVED - RECIPE_NAME_RESERVED_OK) | ARTICLES | A.CORNERS):
        assert recipe_name_problem(("my", word), "with") is not None, word


# --- rule 2: the name plus its preposition against the value-form heads --------------------------------


@pytest.mark.parametrize(
    "header, clash, hides, suggestion",
    [
        ("To sum of max:", "sum of", True, "To find sum of max:"),
        ("To height of xs:", "height of", False, "To find height of xs:"),
        ("To keys of xs:", "keys of", False, "To find keys of xs:"),
        ("To number of x:", "number of", False, "To find number of x:"),
        ("To area of p:", "area of polygon", False, "To find area of p:"),
        ("To smallest even of xs:", "smallest", False, "To find smallest even of xs:"),
        ("To distance from a and b:", "distance from", False, "To find distance from a and b:"),
        ("To map of xs:", "map of roads", True, "To find map of xs:"),
    ],
)
def test_rule_2_rejects_a_value_form_start(header, clash, hides, suggestion):
    err = header_error(header)
    assert err.line == 2
    assert f"clashes with the value form '{clash}'" in err.message
    assert ("would hide the value form" in err.message) is hides
    assert ("would differ only by 'the'" in err.message) is (not hides)
    assert err.suggestions == [suggestion]


def test_rule_1_wins_for_reserved_heads():
    """`size of`, `span from`, `count of`: the first word is reserved (count only by rule 2)."""
    assert "'size', which is a reserved word" in header_error("To size of xs:").message
    assert "'span', which is a kind word" in header_error("To span from a and b:").message
    err = header_error("To count of xs:")
    assert "clashes with the value form 'count of'" in err.message and "would hide" in err.message


def test_rule_2_uses_the_value_heads_table():
    """Every head's own words, as a name before its last word, are rejected (no separate list)."""
    for words, _ in VALUE_HEADS:
        if words[-1] in A.PREPOSITIONS and len(words) > 1:
            assert recipe_name_problem(words[:-1], words[-1]) is not None, words
    for words in ARTICLE_OPTIONAL_HEADS:
        if words[-1] in A.PREPOSITIONS and len(words) > 1:
            assert "would hide" in (recipe_name_problem(words[:-1], words[-1]) or "") or words[0] in RESERVED


def test_sum_with_is_fine_and_sum_of_stays_the_aggregate(tmp_path):
    """`sum of xs` without `the` is the aggregate today, so a recipe `sum of` would hide it."""
    out = run(
        HEADER + "Part one:\n    Santa receives a star for sum of [1, 2, 3] plus sum with 4.\n"
        "To sum with n:\n    Report n times 10.\n",
        tmp_path,
        "a\n",
    )
    assert out == "part1: 46\npart2: None\n"


def test_the_error_comes_at_the_header_even_after_a_call():
    err = header_error("To height of xs:", before="Let h be height of rows.\n")
    assert err.line == 3 and "height of" in err.message


def test_a_nested_header_only_reports_the_placement():
    """Only top-level headers are checked; a nested one is the 'belongs at the top level' error."""
    with pytest.raises(GingerbreadError) as info:
        parse(lex(HEADER + "Part one:\n    To fresh of x:\n        Report 1.\n"))
    assert "top level" in info.value.message


def test_every_rejected_word_gets_a_suggestion_that_parses():
    """(A name that is only an article, `To the of p:`, has nothing to build on and gets none.)"""
    for word in sorted((RESERVED - RECIPE_NAME_RESERVED_OK - ARTICLES) | A.CORNERS):
        new = suggest_recipe_name((word,), "with")
        assert new is not None and recipe_name_problem(new, "with") is None, word
        parse(lex(HEADER + f"To {' '.join(new)} with x:\n    Report x.\n"))
    assert suggest_recipe_name(("size",), "of") == ("my-size",)


# --- ordinary names still work -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words, prep",
    [
        (("count", "paths"), "from"),
        (("count", "stones"), "from"),
        (("fresh", "range"), "of"),
        (("find", "free", "rolls"), "on"),
        (("dampened", "safe"), "of"),
        (("winning", "holds"), "for"),
        (("heat", "loss"), "on"),
        (("next", "value"), "of"),
        (("sum",), "with"),
        (("number",), "with"),
        (("place",), "of"),
        (("direction",), "of"),
        (("inner",), "of"),
    ],
)
def test_ordinary_names_are_accepted(words, prep):
    assert recipe_name_problem(words, prep) is None


def test_count_paths_runs(tmp_path):
    out = run(
        HEADER + "Part one:\n    Santa receives a star for count paths from 0 and 3.\n"
        "To count paths from place and goal, remembering:\n"
        "    If place is goal:\n        Report 1.\n"
        "    If place is more than goal:\n        Report 0.\n"
        "    Report (count paths from place plus 1 and goal) plus (count paths from place plus 2 and goal).\n",
        tmp_path,
        "a\n",
    )
    assert out == "part1: 3\npart2: None\n"
