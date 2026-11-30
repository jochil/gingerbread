"""The article before a value form is optional only when the head word is reserved
(spec: Decisions -> "Article before a value form").

`the height of G` used to match without `the` too, so a name followed by `of` was taken as the form:
`Let height be 2.` then `the first height of rows` failed with "expected 'of' in 'the first N of
VALUES'". Now a head whose first word is an ordinary name needs `the` (or `a`/`an`).
"""

import re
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
    FORM_TEMPLATES,
    RESERVED,
    STATEMENT_FORMS,
    VALUE_HEADS,
    parse,
)

Z = {"line": 0, "sentence": ""}
HEADER = "The elves unwrapped the gifts as lines called rows.\n"

#: The first words of every head that now needs an article: all of them are ordinary names.
NEEDS_ARTICLE = sorted({words[0] for words, _ in VALUE_HEADS if words not in ARTICLE_OPTIONAL_HEADS})

EXPECTED_NEEDS_ARTICLE = [
    "absolute",
    "area",
    "bottom-left",
    "bottom-right",
    "characters",
    "columns",
    "copy",
    "deep",
    "digit",
    "digits",
    "direction",
    "distance",
    "gcd",
    "greatest",
    "groups",
    "height",
    "inner",
    "keys",
    "lcm",
    "least",
    "neighbors",
    "number",
    "numbers",
    "order",
    "overlap",
    "path",
    "place",
    "places",
    "position",
    "product",
    "set",
    "sign",
    "smallest",
    "square",
    "text",
    "top-left",
    "top-right",
    "values",
    "whole",
    "width",
    "windows",
    "words",
]


def n(name):
    return A.Name(name, **Z)


def i(value):
    return A.Int(value, **Z)


def expr(text: str) -> A.Expr:
    """The value of `Let x be TEXT.`, positions stripped (parsed in check_unique mode)."""
    program = parse(lex(f"Let x be {text}."), check_unique=True)
    (stmt,) = program.shared
    return A.without_positions(stmt.value)


def error(text: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        parse(lex(f"Let x be {text}."), check_unique=True)
    return info.value


def run(source: str, tmp_path, stdin: str) -> str:
    python = cli.transpile(source, "day01.gb")
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


# --- which heads need the article -------------------------------------------------------------------


def test_the_heads_that_need_an_article():
    assert NEEDS_ARTICLE == EXPECTED_NEEDS_ARTICLE


def test_no_head_that_needs_an_article_starts_with_a_reserved_word():
    assert [w for w in NEEDS_ARTICLE if w in RESERVED] == []


def test_article_optional_heads_are_reserved_or_listed_exceptions():
    exceptions = {words for words in ARTICLE_OPTIONAL_HEADS if words[0] not in RESERVED}
    assert exceptions == {("how", "many"), ("any",), ("sum", "of")}
    assert all(words in [w for w, _ in VALUE_HEADS] for words in ARTICLE_OPTIONAL_HEADS)


# --- an ordinary head word is a name without the article ----------------------------------------------


@pytest.mark.parametrize("word", NEEDS_ARTICLE)
def test_first_n_of_reads_the_head_word_as_a_name(word):
    assert expr(f"the first {word} of rows") == A.First(n("rows"), n(word), **Z)


@pytest.mark.parametrize("word", NEEDS_ARTICLE)
def test_items_to_reads_the_head_word_as_a_name(word):
    assert expr(f"items 0 to {word} of rows") == A.Items(n("rows"), i(0), n(word), **Z)


def test_the_issue_program_runs(tmp_path):
    source = HEADER + "Let height be 2.\nPart one:\n    Santa receives a star for the first height of rows.\n"
    assert run(source, tmp_path, "a\nb\nc\n") == "part1: ['a', 'b']\npart2: None\n"


def test_items_to_a_name_runs(tmp_path):
    source = HEADER + "Let height be 1.\nPart one:\n    Santa receives a star for items 0 to height of rows.\n"
    assert run(source, tmp_path, "a\nb\nc\n") == "part1: ['a', 'b']\npart2: None\n"


def test_values_as_a_name(tmp_path):
    """The manual's own `numbers called values`, used where a value form could start."""
    source = (
        "The elves unwrapped the gifts as numbers called values.\nPart one:\n"
        "    Santa receives a star for the sum of the first 2 of values.\n"
        "Part two:\n    Santa receives a star for items 1 to 2 of values.\n"
    )
    assert run(source, tmp_path, "3 4\n5 6\n") == "part1: 7\npart2: [4, 5]\n"


# --- the value forms still work with the article ------------------------------------------------------


def test_the_height_of_grid():
    assert expr("the height of grid") == A.Height(n("grid"), **Z)


def test_the_first_height_of_grid_is_still_the_form_with_the():
    assert expr("the first the height of grid of rows") == A.First(n("rows"), A.Height(n("grid"), **Z), **Z)


@pytest.mark.parametrize("article", sorted(ARTICLES))
def test_any_article_introduces_the_form(article):
    assert expr(f"{article} values of grid") == A.Values(n("grid"), **Z)


def test_a_copy_of():
    assert expr("a copy of xs") == A.Copy(n("xs"), **Z)


@pytest.mark.parametrize(
    "text",
    ["the height of grid", "the width of grid", "the keys of d", "the digits of 12", "the position of 1 in xs"],
)
def test_ordinary_heads_with_the(text):
    expr(text)  # parses


# --- reserved heads keep the optional article ---------------------------------------------------------


@pytest.mark.parametrize(
    ("bare", "with_the"),
    [
        ("sum of xs", "the sum of xs"),
        ("size of xs", "the size of xs"),
        ("first of xs", "the first of xs"),
        ("last 2 of xs", "the last 2 of xs"),
        ("rest of xs", "the rest of xs"),
        ("total of t", "the total of t"),
        ("length of xs", "the length of xs"),
        ("count of x in xs where x is 1", "the count of x in xs where x is 1"),
        ("sum of y for each y in ys", "the sum of y for each y in ys"),
    ],
)
def test_reserved_heads_work_without_the(bare, with_the):
    assert expr(bare) == expr(with_the)


def test_how_many_and_any_need_no_article():
    assert isinstance(expr("how many 1 in xs"), A.Expr)
    assert isinstance(expr("any y in ys where y is 1"), A.AnyAll)


# --- the article-less form is an error with a hint ----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "head"),
    [
        ("height of grid", "height of"),
        ("values of d", "values of"),
        ("copy of xs", "copy of"),
        ("square root of 4", "square root of"),
        ("distance from p to q", "distance from"),
    ],
)
def test_article_less_ordinary_head_says_to_write_the(text, head):
    err = error(text)
    assert "is read as a name" in err.message
    assert f"'the {head} …'" in err.message


# --- suggestions stay consistent ----------------------------------------------------------------------


def test_no_template_uses_an_article_less_ordinary_head():
    """`FORM_TEMPLATES` must not teach a form that no longer parses."""
    needs = [words for words, _ in VALUE_HEADS if words not in ARTICLE_OPTIONAL_HEADS]
    bad = []
    for name in STATEMENT_FORMS:
        for template in FORM_TEMPLATES[name]:
            words = re.findall(r"[A-Za-z][\w-]*", template)
            for k in range(len(words)):
                if k and words[k - 1].lower() in ARTICLES:
                    continue
                if any(tuple(w.lower() for w in words[k : k + len(h)]) == h for h in needs):
                    bad.append(template)
    assert bad == []
