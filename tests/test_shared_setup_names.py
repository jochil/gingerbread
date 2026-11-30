"""Only names that are surely bound when the shared setup ends are shared names.

Spec: Program structure ("Everything before `Part one:` is shared setup"), Code generation rules ->
Shared setup (`parse(lines)` returns the shared names). A name first bound inside a loop body or an
`If` of the setup may never be bound, so `parse()` must not return it (that would raise
UnboundLocalError on an input where the body never runs). Surely bound means: bound at the top level
of the setup, or on every path (each branch of an `If` that has an `Otherwise:`). A part or recipe that
reads a maybe-bound setup name gets an error with the line that suggests binding it before the loop.
"""

import subprocess
import sys

import pytest

from gingerbread import checker, cli, lexer, parser
from gingerbread.errors import GingerbreadError

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def source(shared: str, body: str = "Santa receives a star for 1.", recipes: str = "") -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return HEADER + shared + recipes + "\nPart one:\n" + indented


def shared_names(shared: str, body: str = "Santa receives a star for 1.") -> list[str]:
    program = parser.parse(lexer.lex(source(shared, body)))
    return checker.check(program).shared_names


def error_of(shared: str, body: str = "Santa receives a star for 1.", recipes: str = "") -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        cli.transpile(source(shared, body, recipes), "day01.gb")
    return info.value


def run(python: str, tmp_path, input_text: str) -> str:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(input_text, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


READ_IN_LOOP = 'For each row in rows:\n    Read row as "{low}-{high}".\n'


def test_read_inside_a_setup_loop_and_unused_is_not_returned(tmp_path):
    assert shared_names(READ_IN_LOOP) == ["rows"]
    python = cli.transpile(source(READ_IN_LOOP), "day01.gb")
    assert "    return rows\n" in python
    assert "rows = parse(lines)" in python
    assert run(python, tmp_path, "") == "part1: 1\npart2: None\n"  # the loop never runs: no crash


def test_read_inside_a_setup_loop_used_in_a_part_is_an_error_with_the_line():
    error = error_of(READ_IN_LOOP, "Santa receives a star for low.")
    assert error.line == 6
    assert "low" in error.message and "line 3" in error.message
    assert "before the loop" in error.message


def test_used_in_a_recipe_is_an_error_with_the_line():
    recipes = "To bump of x:\n    Report x plus high.\n"
    error = error_of(READ_IN_LOOP, "Santa receives a star for bump of 1.", recipes)
    assert error.line == 5 and "high" in error.message and "before the loop" in error.message


def test_bound_before_the_loop_and_rebound_inside_is_returned(tmp_path):
    shared = 'Let low be 0.\nFor each row in rows:\n    Read row as "{low}-{high}".\n'
    assert shared_names(shared) == ["rows", "low"]
    python = cli.transpile(source(shared, "Santa receives a star for low."), "day01.gb")
    assert "    return rows, low\n" in python
    assert run(python, tmp_path, "1-2\n7-9\n") == "part1: 7\npart2: None\n"
    assert run(python, tmp_path, "") == "part1: 0\npart2: None\n"


def test_let_inside_a_while_loop_is_not_shared():
    shared = "Let n be 0.\nWhile n is less than 3:\n    Let latest be n.\n    Increase n.\n"
    assert shared_names(shared) == ["rows", "n"]
    assert "before the loop" in error_of(shared, "Santa receives a star for latest.").message


def test_if_without_otherwise_binds_only_maybe():
    shared = "If rows is empty:\n    Let flag be yes.\n"
    assert shared_names(shared) == ["rows"]
    error = error_of(shared, "Santa receives a star for flag.")
    assert error.line == 6 and "flag" in error.message and "line 3" in error.message


def test_if_with_otherwise_binding_on_every_path_is_shared(tmp_path):
    shared = "If rows is empty:\n    Let flag be yes.\nOtherwise:\n    Let flag be no.\n"
    assert shared_names(shared) == ["rows", "flag"]
    python = cli.transpile(source(shared, "Santa receives a star for flag."), "day01.gb")
    assert run(python, tmp_path, "") == "part1: True\npart2: None\n"


def test_otherwise_if_chain_needs_the_name_in_every_branch():
    every = (
        "If rows is empty:\n    Let k be 1.\n"
        "Otherwise if the size of rows is 1:\n    Let k be 2.\n"
        "Otherwise:\n    Let k be 3.\n"
    )
    assert shared_names(every) == ["rows", "k"]
    missing = every.replace("Let k be 2.", "Let j be 2.")
    assert shared_names(missing) == ["rows"]  # k is missing from the middle branch, j from two
    assert "k is only made" in error_of(missing, "Santa receives a star for k.").message
    assert "j is only made" in error_of(missing, "Santa receives a star for j.").message


def test_nested_if_inside_a_loop_is_never_sure():
    shared = (
        "For each row in rows:\n"
        "    If row is empty:\n        Let gap be 1.\n    Otherwise:\n        Let gap be 0.\n"
    )
    assert shared_names(shared) == ["rows"]


def test_bound_inside_a_loop_then_at_the_top_level_is_shared():
    shared = "For each row in rows:\n    Let latest be row.\nLet latest be 5.\n"
    assert shared_names(shared) == ["rows", "latest"]


def test_maybe_bound_name_stays_readable_later_in_the_setup():
    shared = 'Let total-size be 0.\nFor each row in rows:\n    Let width be the size of row.\nLet seen be width.\n'
    assert shared_names(shared) == ["rows", "total-size", "seen"]


def test_shared_loop_variable_keeps_its_own_message():
    error = error_of("For each row in rows:\n    Let width be 1.\n", "Santa receives a star for row.")
    assert "loop variable" in error.message


def test_a_recipe_may_make_its_own_name_with_the_spelling_of_a_maybe_bound_setup_name():
    from gingerbread import cli
    src = (
        "The elves unwrapped the gifts as lines called rows.\n"
        "For each row in rows:\n"
        "    Let mark be row.\n"
        "\n"
        "To shout of text:\n"
        "    Let mark be text plus \"!\".\n"
        "    Report mark.\n"
        "\n"
        "Part one:\n"
        "    Santa receives a star for shout of \"hi\".\n"
    )
    python = cli.transpile(src, "day01.gb")
    assert "mark = text + \"!\"" in python
    ns = {}
    exec(compile(python.split('if __name__')[0], "day01.py", "exec"), ns)
    assert ns["part1"](["a\n"]) == "hi!"
