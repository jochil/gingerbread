"""M4: combinatoric loops, fixpoint, cycle skip, binary search, polygon area.

Spec: Built-in algorithms -> Loops over states (the fixpoint and cycle-skip code MUST match) and Other
algorithms. tests/cases/m4_loops_algorithms.gb is also checked by test_golden.py (exact text, same
output, compiles on Python 3.11).
"""

import itertools
import math
import pathlib
import re
import subprocess
import sys
import time

import pytest

from gingerbread import cli
from gingerbread.errors import GingerbreadError
from gingerbread.helpers import REGISTRY

ROOT = pathlib.Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "cases"
SPEC = ROOT / "docs" / "SPEC.md"
HEADER = "The elves unwrapped the gifts as lines called rows.\n"
FLOORPLAN = "The elves unwrapped the gifts as a floorplan called grid.\n"


def program(body: str, header: str = HEADER) -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return header + "\nPart one:\n" + indented


def transpile(body: str, header: str = HEADER) -> str:
    return cli.transpile(program(body, header), "day01.gb")


def error_of(body: str, header: str = HEADER) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        transpile(body, header)
    return info.value


def run(python: str, tmp_path, stdin: str = "") -> str:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=20)
    assert result.returncode == 0, result.stderr
    return result.stdout


def helper(name: str):
    namespace: dict = {}
    for line in REGISTRY[name].imports:
        exec(line, namespace)
    exec(REGISTRY[name].source, namespace)
    return namespace[name]


def spec_block(intro: str) -> str:
    """The ```python block that follows the paragraph starting with `intro` in docs/SPEC.md."""
    text = SPEC.read_text(encoding="utf-8")
    start = text.index(intro)
    return re.search(r"```python\n(.*?)```", text[start:], re.S).group(1)


def function_body(python: str, name: str = "part1") -> str:
    """The lines of `def name(lines):`, dedented by 4, without `# [Ln]` comments."""
    body = python.split(f"def {name}(lines):\n", 1)[1].split("\n\n\n", 1)[0]
    return "".join(line[4:] + "\n" for line in body.split("\n") if not line.strip().startswith("# [L"))


# --- golden case ----------------------------------------------------------------------------------------


def test_golden_case_output(tmp_path):
    python = cli.transpile((CASES / "m4_loops_algorithms.gb").read_text(encoding="utf-8"), "m4_loops_algorithms.gb")
    expected = (CASES / "m4_loops_algorithms.expected.py").read_text(encoding="utf-8")
    assert python.split("\n", 1)[1] == expected.split("\n", 1)[1]
    out = run(python, tmp_path, (CASES / "m4_loops_algorithms.input").read_text(encoding="utf-8"))
    assert out.endswith("35 6\n6\n[1, 1, 2, 3]\n12 5\npart1: 45\npart2: 5\n")


# --- combinatoric loops -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "python"),
    [
        ("For every pair a and b in xs:", "for a, b in itertools.combinations(xs, 2):"),
        ("For every group g of 3 in xs:", "for g in itertools.combinations(xs, 3):"),
        ("For every order o of xs:", "for o in itertools.permutations(xs):"),
        ("For every choice c of 3 from xs:", "for c in itertools.product(xs, repeat=3):"),
        ("For every choice a from xs and b from ys:", "for a, b in itertools.product(xs, ys):"),
        ("For every window w of 3 in xs:", "for w in zip(*(xs[k:] for k in range(3))):"),
    ],
)
def test_combinatoric_loop_forms(sentence, python):
    source = f"Let xs be [1, 2, 3].\nLet ys be [4].\n{sentence}\n    The elves whisper 1.\nSanta receives a star for 0."
    text = transpile(source)
    assert f"    {python}\n" in text
    assert ("import itertools\n" in text) == ("itertools" in python)


def test_combinatoric_loops_match_itertools(tmp_path):
    out = run(
        transpile(
            """
Let xs be [3, 1, 4, 1, 5].
Let seen be [].
For every pair a and b in xs:
    Put a times b into seen.
For every group g of 4 in xs:
    Put the sum of g into seen.
For every order o of [1, 2, 3]:
    Put o into seen.
For every choice c of 2 from [0, 1]:
    Put c into seen.
For every choice a from [1, 2] and b from [3] and d from [4, 5]:
    Put a plus b plus d into seen.
Santa receives a star for seen.
"""
        ),
        tmp_path,
    )
    xs = [3, 1, 4, 1, 5]
    seen = [a * b for a, b in itertools.combinations(xs, 2)] + [sum(g) for g in itertools.combinations(xs, 4)]
    seen += list(itertools.permutations([1, 2, 3])) + list(itertools.product([0, 1], repeat=2))
    seen += [a + b + d for a, b, d in itertools.product([1, 2], [3], [4, 5])]
    assert out == f"part1: {seen}\npart2: None\n"


def test_window_loop_uses_a_fresh_name_when_k_is_taken(tmp_path):
    source = "Let k be [1, 2, 3, 4].\nFor every window w of 2 in k:\n    The elves whisper w.\nSanta receives a star for 0."
    text = transpile(source)
    assert "for w in zip(*(k[k_:] for k_ in range(2))):" in text
    assert run(text, tmp_path) == "(1, 2)\n(2, 3)\n(3, 4)\npart1: 0\npart2: None\n"


# --- fixpoint -------------------------------------------------------------------------------------------------


def test_fixpoint_code_matches_the_spec():
    expected = spec_block("Fixpoint, `Repeat until grid stops changing:`").replace("    ...body...\n", "")
    source = "Repeat until grid stops changing:\n    Show grid.\nSanta receives a star for 0."
    body = function_body(transpile(source, FLOORPLAN))
    assert body.startswith("grid = parse(lines)\n" + expected)


@pytest.mark.parametrize(
    ("setup", "snapshot"),
    [
        ("A list called s.", "s.copy()"),
        ("A stocking called s.", "s.copy()"),
        ("A ledger called s.", "s.copy()"),
        ("A tally called s.", "s.copy()"),
        ("A chimney called s.", "s.copy()"),
        ("Let s be 5.", "s"),
        ('Let s be "abc".', "s"),
        ("Let s be the span from 1 to 2.", "s"),
        ("Let s be the first of grid.", "copy.deepcopy(s)"),
        ("A map of roads called s.", "copy.deepcopy(s)"),
        ("Let s be grid flipped.", "[row[:] for row in s]"),
    ],
)
def test_fixpoint_snapshot_by_kind(setup, snapshot):
    text = transpile(f"{setup}\nRepeat until s stops changing:\n    Skip.\nSanta receives a star for 0.", FLOORPLAN)
    assert f"\n        s_before = {snapshot}\n" in text
    assert ("import copy\n" in text) == snapshot.startswith("copy.")


def test_fixpoint_terminates_and_supports_skip(tmp_path):
    out = run(
        transpile(
            """
A stocking called s holds 1.
Let rounds be 0.
Repeat until s stops changing:
    Increase rounds.
    If the size of s is at least 5:
        Skip.
    Put the size of s plus 10 into s.
Santa receives a star for [rounds, the size of s].
"""
        ),
        tmp_path,
    )
    assert out == "part1: [5, 5]\npart2: None\n"


def test_fixpoint_on_a_floorplan_runs_until_nothing_moves(tmp_path):
    text = transpile(
        """
Repeat until grid stops changing:
    For every r below the height of grid minus 1:
        For every c below the width of grid:
            If grid shows "o" at (r, c) and grid shows "." at (r plus 1, c):
                grid at (r, c) is now ".".
                grid at (r plus 1, c) is now "o".
Show grid.
Santa receives a star for 0.
""",
        FLOORPLAN,
    )
    assert run(text, tmp_path, "o.o\n..o\n.#.\n") == "...\n..o\no#o\npart1: 0\npart2: None\n"


# --- cycle skip -------------------------------------------------------------------------------------------------


def test_cycle_skip_code_matches_the_spec():
    expected = spec_block("Cycle skip, `Repeat N times, skipping cycles in grid:`").replace("    ...body...\n", "")
    source = "Let n be 3.\nRepeat n times, skipping cycles in grid:\n    Show grid.\nSanta receives a star for 0."
    body = function_body(transpile(source, FLOORPLAN))
    assert body.startswith("grid = parse(lines)\nn = 3\n" + re.sub(r"\bN\b", "n", expected))


CYCLE_PROGRAM = """
Let state be [1, 0, 0].
Repeat {n} times, skipping cycles in state:
    Let state be [(the sum of state) modulo 5, the first of state, state at 1].
Santa receives a star for state.
"""


def brute_force(n: int) -> list[int]:
    state = [1, 0, 0]
    for _ in range(n):
        state = [sum(state) % 5, state[0], state[1]]
    return state


def test_cycle_skip_equals_brute_force_for_small_counts(tmp_path):
    for n in [0, 1, 2, 7, 31, 32, 100, 257]:
        out = run(transpile(CYCLE_PROGRAM.format(n=n)), tmp_path)
        assert out == f"part1: {brute_force(n)}\npart2: None\n", n


def test_cycle_skip_over_a_billion_iterations_takes_under_a_second(tmp_path):
    python = transpile(CYCLE_PROGRAM.format(n=1000000000))
    cycle = next(k for k in range(1, 1000) if brute_force(100 + k) == brute_force(100))
    expected = brute_force(100 + (1000000000 - 100) % cycle)
    started = time.perf_counter()
    out = run(python, tmp_path)
    assert time.perf_counter() - started < 1
    assert out == f"part1: {expected}\npart2: None\n"


def test_cycle_skip_supports_skip_and_floorplans(tmp_path):
    text = transpile(
        """
Let turns be 0.
Repeat 1000000 times, skipping cycles in grid:
    Increase turns.
    If grid shows "#" at (0, 0):
        grid at (0, 0) is now ".".
        Skip.
    grid at (0, 0) is now "#".
Show grid.
Santa receives a star for 0.
""",
        FLOORPLAN,
    )
    assert "grid_key = freeze(grid)" in text
    assert run(text, tmp_path, ".#\n") == ".#\npart1: 0\npart2: None\n"


# --- internal names ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "line", "words"),
    [
        ("Let s-before be 1.\nLet s be 2.\nRepeat until s stops changing:\n    Skip.", 4, "s_before"),
        ("Let s be 2.\nRepeat 5 times, skipping cycles in s:\n    Let s-key be 1.", 6, "s_key"),
        ("Let s be 2.\nRepeat 5 times, skipping cycles in s:\n    Let s-i be 1.", 6, "s_i"),
        ("Let s be 2.\nLet s-cycle be 1.\nRepeat 5 times, skipping cycles in s:\n    Skip.", 5, "s_cycle"),
    ],
)
def test_a_user_name_may_not_take_a_state_loop_internal(body, line, words):
    error = error_of(body + "\nSanta receives a star for 0.")
    assert error.line == line
    assert words in error.message and "pick another name" in error.message


def test_a_search_and_a_cycle_skip_may_not_share_internals():
    error = error_of(
        """
Search grid for the shortest way, called trip:
    Starting from (0, 0).
    Stop when place is (0, 1).
Repeat 3 times, skipping cycles in trip:
    Skip.
Santa receives a star for 0.
""",
        FLOORPLAN,
    )
    assert error.line == 7 and "trip_seen" in error.message


def test_nested_state_loops_over_one_name_are_an_error():
    error = error_of("Let s be 1.\nRepeat until s stops changing:\n    Repeat until s stops changing:\n        Skip.")
    assert error.line == 6 and "already inside" in error.message


def test_a_state_loop_needs_a_known_name():
    error = error_of("Repeat until nobody stops changing:\n    Skip.")
    assert error.line == 4 and "I don't know nobody yet" in error.message


def test_a_family_cannot_be_a_fixpoint_state():
    error = error_of("A family called f.\nRepeat until f stops changing:\n    Skip.")
    assert error.line == 5 and "family" in error.message


# --- binary search ----------------------------------------------------------------------------------------------


def test_smallest_where_helper_edges():
    smallest_where = helper("smallest_where")
    assert smallest_where(1, 10, lambda n: n > 100) is None  # no answer
    assert smallest_where(1, 10, lambda n: True) == 1  # the first
    assert smallest_where(1, 10, lambda n: n >= 10) == 10  # the last
    assert smallest_where(5, 4, lambda n: True) is None  # empty range
    assert smallest_where(7, 7, lambda n: n == 7) == 7
    for lo, hi, k in itertools.product(range(-3, 4), range(-3, 4), range(-4, 6)):
        expected = next((n for n in range(lo, hi + 1) if n >= k), None)
        assert smallest_where(lo, hi, lambda n: n >= k) == expected


def test_smallest_where_through_the_language(tmp_path):
    text = transpile(
        """
Let none be the smallest n from 1 to 10 where n is more than 100.
Let low be the smallest n from 1 to 10 where n is at least 0.
Let high be the smallest n from 1 to 10 where n times n is at least 100.
Santa receives a star for [none, low, high].
"""
    )
    assert "none = smallest_where(1, 10, lambda n: n > 100)" in text
    assert run(text, tmp_path) == "part1: [None, 1, 10]\npart2: None\n"


def test_the_binary_search_name_is_only_known_in_its_condition():
    error = error_of("Let x be the smallest n from 1 to 10 where n is 3.\nSanta receives a star for n.")
    assert error.line == 5 and "I don't know n yet" in error.message


# --- polygon ------------------------------------------------------------------------------------------------------


def lattice_inside(points) -> int:
    """Brute force: lattice points strictly inside (ray casting on half-offset rays, never on corners)."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    edges = list(zip(points, points[1:] + points[:1]))

    def on_boundary(x, y):
        return any(
            min(a[0], b[0]) <= x <= max(a[0], b[0]) and min(a[1], b[1]) <= y <= max(a[1], b[1])
            and (b[0] - a[0]) * (y - a[1]) == (b[1] - a[1]) * (x - a[0])
            for a, b in edges
        )

    def inside(x, y):
        crossings = 0
        for a, b in edges:
            if (a[1] > y + 0.5) != (b[1] > y + 0.5):
                crossings += a[0] + (y + 0.5 - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) > x
        return crossings % 2 == 1

    return sum(
        1
        for x in range(min(xs), max(xs) + 1)
        for y in range(min(ys), max(ys) + 1)
        if not on_boundary(x, y) and inside(x, y)
    )


SQUARE = [(0, 0), (0, 4), (4, 4), (4, 0)]
L_SHAPE = [(0, 0), (0, 4), (2, 4), (2, 2), (4, 2), (4, 0)]


@pytest.mark.parametrize(("points", "area", "inner"), [(SQUARE, 16, 9), (L_SHAPE, 12, 5)])
def test_polygon_area_and_inner_points(points, area, inner):
    assert helper("polygon_area")(points) == area
    assert helper("polygon_area")(points[::-1]) == area  # either direction
    assert helper("inner_points")(points) == inner == lattice_inside(points)
    assert helper("inner_points")(tuple(points)) == inner


def test_polygon_through_the_language(tmp_path):
    text = transpile(
        """
Let square be [(0, 0), (0, 4), (4, 4), (4, 0)].
Santa receives a star for [the area of polygon square, the inner points of polygon square].
"""
    )
    assert "polygon_area(square)" in text and "inner_points(square)" in text
    assert "import math\n" in text
    assert run(text, tmp_path) == "part1: [16, 9]\npart2: None\n"


def test_pick_theorem_holds_on_a_diagonal_polygon():
    points = [(0, 0), (6, 2), (3, 7)]
    twice = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])))
    boundary = sum(math.gcd(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:] + points[:1]))
    assert helper("inner_points")(points) == lattice_inside(points) == (twice - boundary) // 2 + 1
