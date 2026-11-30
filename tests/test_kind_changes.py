"""Kind changes partway through a scope, and `Add ... to ... in` on a ledger without a default.

The emitter reads one kind per (scope, name), the kind at the end of the scope. A kind-dependent verb
(`Put`, `Take`, `Remove`, `Count`, `Add … to … in`, two-name `For each`, the fixpoint snapshot) on a name
whose kind differs there is a checker error that names both lines.

The other bullets of sections 6 and 7 already have tests:

* search-internal names: tests/test_search_checker.py (`test_a_name_inside_the_search_may_not_take_an_internal_name`, …)
* recipe vs. variable names: tests/test_recipes.py (`test_name_that_collides_with_a_recipe_is_an_error`, …)
* `Report` outside a recipe: tests/test_recipes.py (`test_report_outside_a_recipe_is_an_error`)
* `Go to` outside a next-states block: tests/test_parser_search.py (the misplaced-sentence table)
* `read as` on a string name is not supported yet; the manual documents the workaround.
"""

import subprocess
import sys

import pytest

from gingerbread import cli
from gingerbread.errors import GingerbreadError

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def program(body: str) -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return HEADER + "\nPart one:\n" + indented  # the body starts on line 4


def transpile(body: str) -> str:
    return cli.transpile(program(body), "day01.gb")


def error_of(body: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        transpile(body)
    return info.value


def run(python: str, tmp_path, stdin: str = "") -> str:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


# --- kind changes partway through a scope ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "line", "other", "words"),
    [
        # a list rebound as a stocking: `Put` was written as `append` for the list
        ("A list called xs.\nPut 1 into xs.\nA stocking called xs.\nPut 2 into xs.", 5, 6, "xs is a list here"),
        ("A sack called s.\nPut 1 into s.\nTake x from s.\nA chimney called s.", 5, 7, "s is a sack here"),
        ("A stocking called s.\nRemove 1 from s.\nA list called s.", 5, 6, "s is a stocking here"),
        ("A tally called t.\nCount 1 in t.\nA ledger called t with default 0.", 5, 6, "t is a tally here"),
        ("A tally called t.\nAdd 2 to 1 in t.\nLet t be [1].", 5, 6, "t is a tally here"),
        (
            "A ledger called l.\nFor each k and v in l:\n    Skip.\nLet l be [1, 2].",
            5,
            7,
            "l is a ledger here",
        ),
        ("A list called s.\nRepeat until s stops changing:\n    Skip.\nLet s be grid flipped.", 5, 7, "s is a list"),
    ],
)
def test_a_kind_dependent_verb_on_a_name_whose_kind_changes_later(body, line, other, words):
    header = "The elves unwrapped the gifts as a floorplan called grid.\n"
    source = header + "\nPart one:\n" + "".join(f"    {s}\n" for s in body.split("\n"))
    with pytest.raises(GingerbreadError) as info:
        cli.transpile(source, "day01.gb")
    error = info.value
    assert error.line == line
    assert words in error.message and f"line {other}" in error.message
    assert "its own name" in error.message


def test_a_kind_that_only_some_paths_change_is_an_error():
    error = error_of(
        """
A list called xs.
Put 1 into xs.
If xs is empty:
    Let xs be the first of rows.
Santa receives a star for xs.
"""
    )
    assert error.line == 5
    assert "line 7" in error.message and "a value whose kind Gingerbread cannot tell" in error.message


def test_the_change_in_a_part_of_a_shared_name_is_found():
    source = HEADER + "A list called xs.\n\nPart one:\n    Put 1 into xs.\n    A stocking called xs.\n"
    with pytest.raises(GingerbreadError) as info:
        cli.transpile(source, "day01.gb")
    assert info.value.line == 5 and "line 6" in info.value.message


def test_rebinding_with_the_same_kind_is_fine(tmp_path):
    python = transpile(
        """
A list called xs.
Put 1 into xs.
A list called xs holds 5.
Put 2 into xs.
Santa receives a star for xs.
"""
    )
    assert run(python, tmp_path) == "part1: [5, 2]\npart2: None\n"


def test_a_new_kind_without_a_kind_dependent_verb_before_it_is_fine(tmp_path):
    python = transpile(
        """
Let xs be [3, 1].
Let n be the size of xs.
A stocking called xs holds n.
Put 7 into xs.
Santa receives a star for (xs as a list) sorted.
"""
    )
    assert run(python, tmp_path) == "part1: [2, 7]\npart2: None\n"


def test_the_same_name_with_other_kinds_in_other_parts_is_fine(tmp_path):
    source = HEADER + (
        "\nPart one:\n    A list called xs.\n    Put 1 into xs.\n    Santa receives a star for xs.\n"
        "\nPart two:\n    A stocking called xs.\n    Put 1 into xs.\n    Santa receives a star for xs.\n"
    )
    assert run(cli.transpile(source, "day01.gb"), tmp_path) == "part1: [1]\npart2: {1}\n"


def test_a_fixpoint_whose_name_becomes_unknown_keeps_the_safe_deep_copy(tmp_path):
    python = transpile(
        """
A list called xs holds 3, 1, 2.
Repeat until xs stops changing:
    Let xs be the rest of xs.
Santa receives a star for xs.
"""
    )
    assert "xs_before = copy.deepcopy(xs)" in python
    assert run(python, tmp_path) == "part1: []\npart2: None\n"


# --- Add … to … in on a ledger without a default -----------------------------------------------------------


def test_add_to_a_ledger_without_a_default_is_an_error_with_the_line():
    error = error_of("A ledger called l.\nAdd 1 to \"a\" in l.")
    assert error.line == 5
    assert "without a default" in error.message and "with default 0" in error.message


def test_add_to_a_ledger_made_with_as_a_ledger_is_an_error():
    error = error_of("Let l be [] as a ledger.\nAdd 1 to \"a\" in l.")
    assert error.line == 5 and "without a default" in error.message


def test_add_to_a_ledger_without_a_default_on_some_path_is_an_error():
    error = error_of(
        """
A ledger called l with default 0.
If the size of rows is 0:
    A ledger called l.
Add 1 to "a" in l.
"""
    )
    assert error.line == 7 and "without a default" in error.message


def test_add_to_a_shared_ledger_without_a_default_is_an_error():
    source = HEADER + "A ledger called l.\n\nPart one:\n    Add 1 to 2 in l.\n"
    with pytest.raises(GingerbreadError) as info:
        cli.transpile(source, "day01.gb")
    assert info.value.line == 5 and "without a default" in info.value.message


def test_add_to_a_ledger_with_a_default_or_a_tally_works(tmp_path):
    python = transpile(
        """
A ledger called l with default 0.
A tally called t.
A ledger called m.
Let m be l.
Add 2 to "a" in l.
Add 3 to "b" in t.
Add 4 to "a" in m.
Santa receives a star for [l at "a", t at "b"].
"""
    )
    assert run(python, tmp_path) == "part1: [6, 3]\npart2: None\n"


def test_rebinding_with_a_sorted_list_keeps_the_kind():
    from gingerbread import cli
    src = (
        "The elves unwrapped the gifts as lines called rows.\n\n"
        "Part one:\n"
        "    A list called xs.\n"
        "    Put 2 into xs.\n"
        "    Put 1 into xs.\n"
        "    Let xs be xs sorted.\n"
        "    Put 3 into xs.\n"
        "    Let xs be xs reversed.\n"
        "    Santa receives a star for xs.\n"
    )
    assert "xs = sorted(xs)" in cli.transpile(src, "day01.gb")
