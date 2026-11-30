"""Forms approved by the user (spec: Value forms -> Conversion, Floorplan table, Decisions -> "New forms
approved by the user"): `the whole numbers in s`, `the number of s`, `P is not inside G`.

tests/cases/m4_new_forms.gb uses all three; test_golden.py also checks it (exact text, same output,
compiles on Python 3.11).
"""

import pathlib
import subprocess
import sys

import pytest

from gingerbread import ast as A
from gingerbread import cli
from gingerbread.lexer import lex
from gingerbread.parser import parse

CASES = pathlib.Path(__file__).resolve().parent / "cases"
HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def transpile(body: str) -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return cli.transpile(HEADER + "\nPart one:\n" + indented, "day01.gb")


def run(python: str, tmp_path, stdin: str = "") -> str:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


def value_of(expression: str) -> A.Expr:
    return parse(lex(f"Let x be {expression}.\n")).shared[0].value


def test_golden_case_output(tmp_path):
    python = cli.transpile((CASES / "m4_new_forms.gb").read_text(encoding="utf-8"), "m4_new_forms.gb")
    expected = (CASES / "m4_new_forms.expected.py").read_text(encoding="utf-8")
    assert python.split("\n", 1)[1] == expected.split("\n", 1)[1]
    assert run(python, tmp_path, (CASES / "m4_new_forms.input").read_text(encoding="utf-8")) == "part1: 31\npart2: 2\n"


# --- the whole numbers in s ---------------------------------------------------------------------------------


def test_whole_numbers_in_emits_the_unsigned_regex_and_reads_a_range(tmp_path):
    python = transpile('Let s be "11-22".\nSanta receives a star for [the whole numbers in s, the numbers in s].')
    assert '[int(x) for x in re.findall(r"\\d+", s)]' in python
    assert "import re\n" in python
    assert run(python, tmp_path) == "part1: [[11, 22], [11, -22]]\npart2: None\n"


def test_whole_numbers_in_parses_to_its_conversion():
    assert value_of("the whole numbers in s") == A.Conversion(
        "whole_numbers_in", A.Name("s", line=1, sentence="Let x be the whole numbers in s."),
        line=1, sentence="Let x be the whole numbers in s.",
    )  # fmt: skip


# --- the number of s ----------------------------------------------------------------------------------------


def test_number_of_emits_int(tmp_path):
    python = transpile('Let s be "042".\nSanta receives a star for the number of s plus 1.')
    assert "return int(s) + 1" in python
    assert run(python, tmp_path) == "part1: 43\npart2: None\n"


def test_number_of_groups_in_still_reads_the_family_form():
    assert isinstance(value_of("the number of groups in f"), A.GroupCount)
    assert value_of("the number of g").op == "number_of"
    assert value_of("the number in s").op == "number_in"


def test_number_of_is_hashable_for_a_remembering_recipe():
    source = HEADER + (
        "To twice of n, remembering:\n    Report n times 2.\n\n"
        'Part one:\n    Santa receives a star for twice of the number of "21".\n'
    )
    assert 'return twice(int("21"))' in cli.transpile(source, "day01.gb")


# --- P is not inside G --------------------------------------------------------------------------------------


def test_is_not_inside_emits_the_negated_bounds_check(tmp_path):
    python = transpile(
        """
Let grid be [the characters of "ab", the characters of "cd"].
Let outside be the count of p in [(0, 0), (1, 1), (2, 0), (0, -1)] where p is not inside grid.
Let inside be the count of p in [(0, 0), (1, 1), (2, 0), (0, -1)] where p is inside grid.
Santa receives a star for [outside, inside].
"""
    )
    assert "if not (0 <= p[0] < len(grid) and 0 <= p[1] < len(grid[0]))" in python
    assert run(python, tmp_path) == "part1: [2, 2]\npart2: None\n"


def test_is_not_inside_parses_like_is_not_in():
    node = value_of("p is not inside g")
    assert isinstance(node, A.UnaryOp) and node.op == "not" and isinstance(node.operand, A.Inside)
    assert value_of("p is not in g").op == "not_in"
    node = value_of("p is not inside g and q is inside g")
    assert node.op == "and" and node.left.op == "not" and isinstance(node.right, A.Inside)


@pytest.mark.parametrize(
    ("expression", "python"),
    [
        ("p is not inside g", "not (0 <= p[0] < len(g) and 0 <= p[1] < len(g[0]))"),
        (
            "p is not inside g or p is inside g",
            "not (0 <= p[0] < len(g) and 0 <= p[1] < len(g[0])) or 0 <= p[0] < len(g) and 0 <= p[1] < len(g[0])",
        ),
    ],
)
def test_is_not_inside_text(expression, python):
    text = transpile(f"Let g be [[1]].\nLet p be (0, 0).\nSanta receives a star for {expression}.")
    assert f"return {python}\n" in text
