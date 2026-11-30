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
    lines = python.splitlines()
    opener = next(k for k, line in enumerate(lines) if line.strip().startswith("# [") and "] If " in line)
    return lines[opener + 1].strip()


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


# --- `not` around `==` / `!=` flips the operator --------------------------------------------


def test_not_around_is_emits_not_equal():
    assert condition("not a is b") == "if a != b:"
    assert condition("not a == b") == "if a != b:"


def test_not_around_is_not_emits_equal():
    assert condition("not a is not b") == "if a == b:"
    assert condition("not a != b") == "if a == b:"


def test_not_around_related_in_a_family():
    setup = "A family called f.\nJoin 1 and 2 in f."
    assert condition("not 1 and 3 are related in f", setup) == "if f.find(1) != f.find(3):"
    assert condition("1 and 3 are related in f", setup) == "if f.find(1) == f.find(3):"


def test_not_around_nothing_comparisons():
    assert condition("not x is nothing") == "if x is not None:"
    assert condition("not x is not nothing") == "if x is None:"


def test_double_not_gives_the_comparison_back():
    assert condition("not not a is b") == "if a == b:"


def test_parenthesized_single_comparison_is_still_one_comparison():
    assert condition("not (a is b)") == "if a != b:"


def test_not_around_and_or_is_not_rewritten():
    assert condition("not (a is b and c)") == "if not (a == b and c):"
    assert condition("not (a is b or a is 3)") == "if not (a == b or a == 3):"


def test_not_binds_tighter_than_and_or():
    # `not` takes only the comparison next to it, so only that one flips
    assert condition("not a is b and c") == "if a != b and c:"
    assert condition("c or not a is b") == "if c or a != b:"
    assert condition("not a is b or not a is 3") == "if a != b or a != 3:"


def test_not_around_other_comparisons_is_unchanged():
    assert condition("not a is less than b") == "if not a < b:"
    assert condition("not a is at least b") == "if not a >= b:"
    assert condition("not a is in [1, 2]") == "if not a in [1, 2]:"
    assert condition("not a is between 1 and 3") == "if not 1 <= a <= 3:"
    assert condition("not c") == "if not c:"


def test_flipped_comparison_keeps_operand_parentheses():
    assert condition("not a plus 1 is b times 2") == "if a + 1 != b * 2:"
    assert condition("not (a is b) is c") == "if (a == b) != c:"


def test_not_comparison_as_a_value_and_in_a_conditional():
    python = transpile("Let a be 1.\nLet b be 2.\nLet y be not a is b.\nLet z be 5 if not a is b, otherwise 6.")
    assert "    y = a != b\n" in python
    assert "    z = 5 if a != b else 6\n" in python


def test_until_with_a_single_equality_reads_not_equal():
    python = transpile("Let n be 3.\nUntil n is 0:\n    Decrease n.\nSanta receives a star for n.")
    assert "    while n != 0:\n" in python


def test_until_with_a_compound_condition_keeps_not():
    python = transpile("Let n be 3.\nUntil n is 0 or n is less than 0:\n    Decrease n.")
    assert "    while not (n == 0 or n < 0):\n" in python


def test_flipped_comparisons_run_like_the_original(tmp_path):
    python = transpile(
        "A family called f.\nJoin 1 and 2 in f.\nJoin 3 and 3 in f.\nLet n be 0.\n"
        "If not 1 and 3 are related in f:\n    Increase n.\n"
        "If not 1 and 2 are related in f:\n    Increase n by 10.\n"
        "If not n is 1:\n    Increase n by 100.\n"
        "Until n is 0:\n    Decrease n.\n"
        "Santa receives a star for n."
    )
    assert run(python, tmp_path) == "part1: 0\npart2: None\n"
