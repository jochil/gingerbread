"""Comparisons read the way a Python user writes them.

* 11: a comparison with `nothing` uses identity (PEP 8): `x is nothing` -> `x is None`,
  `x is not nothing` -> `x is not None`.
* 13: `not` applied directly to a single `==` / `!=` comparison flips the operator: `not a is b` ->
  `a != b`, `not A and B are related in f` -> `f.find(a) != f.find(b)`. Any other `not` (around `and`,
  `or`, `<`, `in`, …) stays `not …` with the usual parentheses.
"""

import subprocess
import sys

from gingerbread import cli

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def transpile(body: str, shared: str = "") -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return cli.transpile(HEADER + shared + "\nPart one:\n" + indented, "day01.gb")


def condition(cond: str, setup: str = "Let a be 1.\nLet b be 2.\nLet c be yes.\nLet x be nothing.") -> str:
    """The Python `if` line that `If COND:` becomes."""
    python = transpile(f"{setup}\nIf {cond}:\n    Santa receives a star for 1.")
    return next(line.strip() for line in python.splitlines() if line.strip().startswith("if "))


def run(python: str, tmp_path, input_text: str = "") -> str:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(input_text, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


# --- `is nothing` -> `is None` ------------------------------------------------------------


def test_is_nothing_emits_is_none():
    assert condition("x is nothing") == "if x is None:"


def test_is_not_nothing_emits_is_not_none():
    assert condition("x is not nothing") == "if x is not None:"


def test_symbol_forms_with_nothing_use_identity_too():
    assert condition("x == nothing") == "if x is None:"
    assert condition("x != nothing") == "if x is not None:"


def test_nothing_on_the_left_keeps_its_place():
    assert condition("nothing is x") == "if None is x:"


def test_nothing_inside_a_larger_condition():
    assert condition("x is nothing and a is 1") == "if x is None and a == 1:"
    assert condition("x is not nothing or c") == "if x is not None or c:"


def test_comparison_of_a_value_with_nothing_keeps_its_parentheses():
    assert condition("a plus 1 is nothing") == "if a + 1 is None:"
    assert "    y = x is None\n" in transpile("Let x be nothing.\nLet y be x is nothing.")


def test_other_comparisons_are_unchanged():
    assert condition("a is b") == "if a == b:"
    assert condition("a is not b") == "if a != b:"
    assert condition('a is "nothing"') == 'if a == "nothing":'


def test_is_none_runs(tmp_path):
    python = transpile(
        "Let x be nothing.\nLet n be 0.\nIf x is nothing:\n    Increase n.\n"
        "If x is not nothing:\n    Increase n by 10.\nSanta receives a star for n."
    )
    assert run(python, tmp_path) == "part1: 1\npart2: None\n"
