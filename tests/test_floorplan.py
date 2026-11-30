"""Floorplans (grids) and directions: every row of the spec's Floorplan table, end to end.

The spec (docs/SPEC.md, Built-in data structures -> Floorplan (grids)) is the source of truth. Golden
cases live in tests/cases/m3_grid_*.gb and are checked by tests/test_golden.py (exact text, same
output, compiles on Python 3.11); this file checks each form's Python, the helpers' behaviour, and
the answer of the 2024 day 6 style walk.
"""

import pathlib
import subprocess
import sys

import pytest

from gingerbread import cli, emit, helpers
from gingerbread.errors import GingerbreadError

CASES = pathlib.Path(__file__).resolve().parent / "cases"

HEAD = "This is the tale of day 1, 2024.\nThe elves unwrapped the gifts as a floorplan called grid.\n\nPart one:\n"


def transpile(*body: str) -> str:
    return cli.transpile(HEAD + "".join(f"    {line}\n" for line in body), "day01.gb")


def helper_namespace(*names: str) -> dict:
    """Run the sources of `names` (and their dependencies) and return the resulting namespace."""
    namespace: dict = {}
    for name in helpers.closure(names):
        exec(helpers.REGISTRY[name].source, namespace)
    return namespace


# --- every row of the spec table emits exactly the spec's Python ---------------------------------------


@pytest.mark.parametrize(
    ("sentence", "python"),
    [
        ('Let c be grid at p.', "c = grid[p[0]][p[1]]"),
        ('grid at p is now "#".', 'grid[p[0]][p[1]] = "#"'),
        ('Let c be grid shows "#" at p.', 'c = grid[p[0]][p[1]] == "#"'),
        ("Let c be p is inside grid.", "c = 0 <= p[0] < len(grid) and 0 <= p[1] < len(grid[0])"),
        ('Let c be the place where grid shows "S".', 'c = find(grid, "S")'),
        ("Let c be the places in grid.", "c = places(grid)"),
        ('Let c be the places in grid showing "#".', 'c = places(grid, "#")'),
        ("Let c be the neighbors of p in grid.", "c = neighbors4(grid, p)"),
        ("Let c be the eight neighbors of p in grid.", "c = neighbors8(grid, p)"),
        ("Let c be p moved east.", "c = move(p, EAST)"),
        ("Let c be p moved east by 3.", "c = move(p, EAST, 3)"),
        ("Let c be east turned left.", "c = turn_left(EAST)"),
        ("Let c be east turned right.", "c = turn_right(EAST)"),
        ("Let c be east turned around.", "c = (-EAST[0], -EAST[1])"),
        ("Let c be the four directions.", "c = [NORTH, EAST, SOUTH, WEST]"),
        ("Let c be every direction.", "c = [NORTH, NORTH_EAST, EAST, SOUTH_EAST, SOUTH, SOUTH_WEST, WEST, NORTH_WEST]"),
        ("Let c be the height of grid.", "c = len(grid)"),
        ("Let c be the width of grid.", "c = len(grid[0])"),
        ("Let c be the top-left of grid.", "c = (0, 0)"),
        ("Let c be the top-right of grid.", "c = (0, len(grid[0]) - 1)"),
        ("Let c be the bottom-left of grid.", "c = (len(grid) - 1, 0)"),
        ("Let c be the bottom-right of grid.", "c = (len(grid) - 1, len(grid[0]) - 1)"),
        ("Let c be grid turned right.", "c = [list(r) for r in zip(*grid[::-1])]"),
        ("Let c be grid flipped.", "c = [row[:] for row in grid[::-1]]"),
        ("Let c be the columns of grid.", "c = [list(c) for c in zip(*grid)]"),
        ('Let c be the direction called "^".', 'c = ARROWS["^"]'),
    ],
)
def test_spec_row_emits_the_spec_python(sentence, python):
    out = transpile("Let p be (1, 1).", sentence)
    assert f"    {python}\n" in out


def test_newly_built_forms_no_longer_wait_for_a_milestone():
    for name in ("DirectionCalled", "Flipped", "Columns", "PlaceWhere", "GridPlaces"):
        assert name not in emit.MILESTONE
    assert "comes in" not in transpile("Let c be grid turned right.")


# --- turned: rotation on a known floorplan, a direction turn on anything else ----------------------------


def test_turned_on_a_known_floorplan_rotates_it():
    out = transpile("Let other be grid.", "Let c be other turned right.")
    assert "c = [list(r) for r in zip(*other[::-1])]" in out
    assert "turn_right" not in out


def test_new_grids_stay_floorplans():
    """`flipped`, `the columns of` and `turned right` on a floorplan give floorplans, so they turn again."""
    out = transpile(
        "Let a be grid flipped.",
        "Let b be a turned right.",
        "Let c be the columns of grid.",
        "Let d be c turned right.",
        "Let e be (grid turned right) turned right.",
    )
    assert "b = [list(r) for r in zip(*a[::-1])]" in out
    assert "d = [list(r) for r in zip(*c[::-1])]" in out
    assert "e = [list(r) for r in zip(*[list(r) for r in zip(*grid[::-1])][::-1])]" in out


def test_turned_on_an_unknown_kind_turns_a_direction():
    out = transpile('Let heading be the direction called "v".', "Let c be heading turned right.")
    assert "c = turn_right(heading)" in out


@pytest.mark.parametrize("way", ["left", "around"])
def test_a_floorplan_turns_only_right(way):
    with pytest.raises(GingerbreadError) as info:
        transpile(f"Let c be grid turned {way}.")
    assert info.value.line == 5
    assert "turned right" in info.value.message


def test_flipped_copies_rows(tmp_path):
    out = transpile("Let c be grid flipped.", 'c at (0, 0) is now "X".', "Santa receives a star for grid at (2, 0).")
    assert run(out, ".#.\n#S#\n..#\n", tmp_path) == "part1: .\npart2: None\n"


# --- helpers ---------------------------------------------------------------------------------------------


def test_turning_east():
    ns = helper_namespace("turn_left", "turn_right", "EAST", "NORTH", "SOUTH")
    assert ns["turn_left"](ns["EAST"]) == ns["NORTH"]
    assert ns["turn_right"](ns["EAST"]) == ns["SOUTH"]


def test_example2_helpers_are_unchanged():
    """Example 2 in the spec depends on these sources byte for byte."""
    spec = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "SPEC.md").read_text(encoding="utf-8")
    for name in ("move", "turn_left", "turn_right"):
        assert helpers.REGISTRY[name].source + "\n" in spec


def test_find_and_places():
    ns = helper_namespace("find", "places")
    grid = [list(".#."), list("#S#"), list("..#")]
    assert ns["find"](grid, "S") == (1, 1)
    assert ns["find"](grid, "#") == (0, 1)  # first in row-major order
    assert ns["find"](grid, "X") is None
    assert ns["places"](grid, "#") == [(0, 1), (1, 0), (1, 2), (2, 2)]
    assert len(ns["places"](grid)) == 9


def test_arrows_map_both_spellings():
    ns = helper_namespace("ARROWS")
    for arrow, letter, d in (("^", "U", "NORTH"), (">", "R", "EAST"), ("v", "D", "SOUTH"), ("<", "L", "WEST")):
        assert ns["ARROWS"][arrow] == ns["ARROWS"][letter] == ns[d]


def test_arrows_is_a_constant_after_the_directions():
    assert helpers.REGISTRY["ARROWS"].is_constant
    assert set(helpers.REGISTRY["ARROWS"].deps) == {"NORTH", "EAST", "SOUTH", "WEST"}
    out = transpile('Let c be the direction called "^".')
    head = out.split("\n\n\n")[0].split("\n")
    assert head[-5:] == [
        "NORTH = (-1, 0)",
        "EAST = (0, 1)",
        "SOUTH = (1, 0)",
        "WEST = (0, -1)",
        'ARROWS = {"^": NORTH, ">": EAST, "v": SOUTH, "<": WEST, "U": NORTH, "R": EAST, "D": SOUTH, "L": WEST}',
    ]


# --- 2024 day 6 style: walk until you leave the grid -----------------------------------------------------


def run(python: str, input_text: str, tmp_path: pathlib.Path) -> str:
    (tmp_path / "day01.py").write_text(python, encoding="utf-8", newline="\n")
    (tmp_path / "input").write_text(input_text, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "day01.py", "input"], capture_output=True, text=True, cwd=tmp_path, timeout=60
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_guard_walk_gives_the_official_answer(tmp_path):
    source = CASES / "m3_grid_guard_walk.gb"
    python = cli.transpile(source.read_text(encoding="utf-8"), source.name)
    out = run(python, (CASES / "m3_grid_guard_walk.input").read_text(encoding="utf-8"), tmp_path)
    assert out.splitlines()[0] == "part1: 41"
