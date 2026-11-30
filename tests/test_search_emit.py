"""Search emission (nested functions, BFS, Dijkstra/A*, flood fill, path counting).

Spec: Built-in algorithms -> Search (Rules, Emitted loops (MUST match)), Code generation rules (Search
emission, Comments, Formatting), Complete examples -> Example 2. Programs are .gb source run through
the real pipeline; the generated Python is both read (shape) and run (answers).
"""

import pathlib
import re

import pytest

from ast_examples import EXAMPLE2_CHECKED, EXAMPLE2_SOURCE
from gingerbread import emit as emit_module
from gingerbread.cli import transpile
from gingerbread.emit import emit
from test_golden import compile_on_python_311, run_python, without_line1

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = (ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8")

MAZE = """\
S..#....
.#.#.##.
.#...#..
.####.#.
......#.
"""

HEAD = "The elves unwrapped the gifts as a floorplan called grid.\n\nPart one:\n"


SHORT = "    The shortest way through grid from (0, 0) to (1, 1), is called r.\n    Santa receives a star for r.\n"


def py(body: str, head: str = HEAD) -> str:
    return transpile(head + body, "day01.gb")


def run(python: str, tmp_path, input_text: str = MAZE) -> dict[str, str]:
    stdout = run_python(python, input_text, tmp_path)
    return dict(line.split(": ", 1) for line in stdout.splitlines() if line.startswith(("part1: ", "part2: ")))


def part1(python: str) -> str:
    """The text of `def part1` (up to the next top-level def)."""
    return python.split("def part1(lines):\n", 1)[1].split("\n\n\ndef ", 1)[0]


# --- Example 2: the spec's expected day17.py --------------------------------------------------------------


def spec_example2() -> tuple[str, str, str]:
    section = SPEC[SPEC.index("### Example 2") : SPEC.index("## Decisions")]
    gb, example_input, python = (body for _, body in re.findall(r"```(\w*)\n(.*?)```", section, re.S))
    return gb, example_input, python


def test_example2_source_is_the_spec_source():
    assert spec_example2()[0] == EXAMPLE2_SOURCE


def test_example2_transpiles_to_the_spec_output():
    gb, _, python = spec_example2()
    assert without_line1(transpile(gb, "day17.gb")) == without_line1(python)


def test_example2_emitter_alone_gives_the_spec_output():
    assert without_line1(emit(EXAMPLE2_CHECKED, "day17.gb")) == without_line1(spec_example2()[2])


def test_example2_prints_102(tmp_path):
    gb, example_input, _ = spec_example2()
    assert run(transpile(gb, "day17.gb"), tmp_path, example_input) == {"part1": "102", "part2": "None"}


def test_example2_golden_case_is_the_spec():
    cases = ROOT / "tests" / "cases"
    gb, example_input, python = spec_example2()
    assert (cases / "m3_example2_2023_day17.gb").read_text(encoding="utf-8") == gb
    assert (cases / "m3_example2_2023_day17.input").read_text(encoding="utf-8") == example_input
    expected = (cases / "m3_example2_2023_day17.expected.py").read_text(encoding="utf-8")
    assert without_line1(expected) == without_line1(python)
    body = expected.split("\n", 2)[2]
    assert expected.split("\n", 1)[0].endswith(f"sha256:{emit_module.header_hash(body)}")


# --- the emitted loops, character for character ---------------------------------------------------------


def spec_loop(title: str) -> str:
    """The spec's loop after `title`, for one field (`*` dropped) or as written."""
    start = SPEC.index(title)
    return re.search(r"```python\n(.*?)```", SPEC[start:], re.S).group(1).replace("NAME", "name")


def loop_of(python: str, name: str) -> str:
    """From `NAME = …` / `@functools.cache` (the loop) to the end of the search, dedented once."""
    body = part1(python)
    lines = body.split("\n")
    openers = (f"    {name} = None", f"    {name} = {{s: 0 for s in {name}_starts}}", "    @functools.cache")
    first = next(i for i, line in enumerate(lines) if line in openers)
    last = next(i for i, line in enumerate(lines) if line.startswith("    # [L") and i > first)
    return "\n".join(line[4:] for line in lines[first:last]) + "\n"


FULL_BODY = (
    "    Search grid for {goal}, called name:\n"
    "        A state is a place and a run.\n"
    "        Starting from (0, 0), 0.\n"
    "        The next states are:\n"
    "            For each next in the neighbors of place in grid:\n"
    "                Go to next, run plus 1.\n"
    "{cost}"
    '        Avoiding "#".\n'
    "{stop}"
    "{guess}"
    "    Santa receives a star for 1.\n"
)


def test_bfs_loop_matches_the_spec():
    body = FULL_BODY.format(goal="the shortest way", cost="", stop="        Stop when run is 3.\n", guess="")
    assert loop_of(py(body), "name") == spec_loop("BFS (`the shortest way`, no costs)")


def test_astar_loop_matches_the_spec():
    body = FULL_BODY.format(
        goal="the cheapest way",
        cost="        Every step costs 2.\n",
        stop="        Stop when run is 3.\n",
        guess="        Guessing by 3 minus run.\n",
    )
    assert loop_of(py(body), "name") == spec_loop("Dijkstra / A\\* (`the cheapest way`")


def test_flood_fill_loop_matches_the_spec():
    body = FULL_BODY.format(goal="every reachable state", cost="", stop="", guess="")
    assert loop_of(py(body), "name") == spec_loop("Flood fill (`every reachable state`)")


def test_every_way_loop_matches_the_spec():
    body = FULL_BODY.format(goal="every way", cost="", stop="        Stop when run is 3.\n", guess="")
    assert loop_of(py(body), "name") == spec_loop("Path counting (`every way`)")


def one_field(text: str) -> str:
    return text.replace("(*", "(")


def test_one_field_loops_drop_the_star():
    body = (
        "    Search grid for the shortest way, called name:\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "        Stop when place is (4, 7).\n"
        "    Santa receives a star for name.\n"
    )
    assert loop_of(py(body), "name") == one_field(spec_loop("BFS (`the shortest way`, no costs)"))


# --- nested functions: order, comments, only those used --------------------------------------------------


def test_nested_functions_in_order_with_their_comments():
    python = py(
        "    Search grid for the cheapest way, called r:\n"
        "        A state is a place and a run.\n"
        "        Starting from (0, 0), 0.\n"
        "        The next states are:\n"
        "            Go to place, run plus 1.\n"
        "        Every step costs run.\n"
        "        Only where run is less than 5.\n"
        '        Avoiding "#".\n'
        "        Stop when run is 4.\n"
        "        Guessing by 4 minus run.\n"
        "    Santa receives a star for r.\n"
    )
    assert part1(python).startswith(
        "    grid = parse(lines)\n"
        "    # [L4] Search grid for the cheapest way, called r:\n"
        "    # [L5] A state is a place and a run.\n"
        "    # [L7] The next states are:\n"
        "    def r_next_states(place, run):\n"
        "        # [L8] Go to place, run plus 1.\n"
        "        yield (place, run + 1)\n"
        "\n"
        "    # [L9] Every step costs run.\n"
        "    def r_step_cost(place, run):\n"
        "        return run\n"
        "\n"
        "    # [L10] Only where run is less than 5.\n"
        '    # [L11] Avoiding "#".\n'
        "    def r_allowed(place, run):\n"
        '        return run < 5 and grid[place[0]][place[1]] != "#"\n'
        "\n"
        "    # [L12] Stop when run is 4.\n"
        "    def r_is_goal(place, run):\n"
        "        return run == 4\n"
        "\n"
        "    # [L13] Guessing by 4 minus run.\n"
        "    def r_guess(place, run):\n"
        "        return 4 - run\n"
        "\n"
        "    # [L6] Starting from (0, 0), 0.\n"
        "    r_starts = [((0, 0), 0)]\n"
        "    r = None\n"
    )


def test_only_where_with_or_is_parenthesized_next_to_avoiding():
    python = py(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Only where place is (0, 1) or place is (1, 0).\n"
        '        Avoiding "#".\n'
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for r.\n"
    )
    assert '        return (place == (0, 1) or place == (1, 0)) and grid[place[0]][place[1]] != "#"\n' in python


def test_notes_follow_the_search_comment():
    python = py(
        "    Search grid for every reachable state, called r:\n"
        "        Note: from the corner.\n"
        "        Starting from (0, 0).\n"
        "    Santa receives a star for the size of r.\n"
    )
    assert "    # [L4] Search grid for every reachable state, called r:\n    # from the corner.\n" in python


def test_grid_default_next_states():
    python = py(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (4, 7).\n"
        "    Santa receives a star for r.\n"
    )
    assert "    def r_next_states(place):\n        yield from neighbors4(grid, place)\n\n" in python
    assert "def neighbors4(grid, p):" in python
    assert "r_step_cost" not in python  # every step costs 1: BFS


def test_grid_default_with_one_named_field():
    python = py(
        "    Search grid for every reachable state, called r:\n"
        "        A state is a spot.\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "    Santa receives a star for the size of r.\n"
    )
    expected = (
        "    # [L5] A state is a spot.\n"
        "    def r_next_states(spot):\n"
        "        yield from neighbors4(grid, spot)\n"
    )
    assert expected in python
    assert '        return grid[spot[0]][spot[1]] != "#"\n' in python


# --- the variants without a sub-sentence: no stubs -------------------------------------------------------


def test_no_filter_means_no_allowed_function_and_no_check():
    python = py(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (4, 7).\n"
        "    Search grid for the cheapest way, called c:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (4, 7).\n"
        "    Santa receives a star for r.\n"
    )
    assert "_allowed" not in python
    assert "            if r_next in r_seen:\n                continue\n" in python
    assert "        for c_next in c_next_states(c_state):\n            c_new = c_cost + 1\n" in python
    assert "return True" not in python


def test_no_goal_means_no_goal_check(tmp_path):
    python = py(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "    Search grid for the cheapest way, called c:\n"
        "        Starting from (0, 0).\n"
        "    Whisper r, c.\n"
        "    Santa receives a star for 1.\n"
    )
    assert "is_goal" not in python
    assert "break" not in python
    assert run_python(python, MAZE, tmp_path).startswith("None None\n")


def test_without_a_guess_the_heap_key_is_the_cost():
    python = py(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Every step costs 2.\n"
        "        Stop when place is (4, 7).\n"
        "    Santa receives a star for r.\n"
    )
    assert "    r_heap = [(0, next(TIE), 0, s) for s in r_starts]\n" in python
    assert "heapq.heappush(r_heap, (r_new, next(TIE), r_new, r_next))" in python
    assert "r_guess" not in python


def test_imports_and_helpers_per_algorithm():
    bfs = py(SHORT)
    assert "from collections import deque" in bfs and "heapq" not in bfs and "TIE" not in bfs
    dijkstra = py(
        "    Search grid for the cheapest way, called r:\n        Starting from (0, 0).\n"
        "    Santa receives a star for r.\n"
    )
    assert "import heapq" in dijkstra and "TIE = itertools.count()" in dijkstra and "deque" not in dijkstra
    ways = py(
        "    Search grid for every way, called r:\n        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n    Santa receives a star for r.\n"
    )
    assert "import functools" in ways


# --- answers ----------------------------------------------------------------------------------------------


def test_single_field_bfs_on_a_small_maze(tmp_path):
    """One field, explicit next states: `is_goal(state)` without `*`, the right step count."""
    python = py(
        "    Search grid for the shortest way, called steps:\n"
        "        Starting from (0, 0).\n"
        "        The next states are:\n"
        "            For each next in the neighbors of state in grid:\n"
        '                If grid at next is not "#":\n'
        "                    Go to next.\n"
        "        Stop when state is the bottom-right of grid.\n"
        "    Santa receives a star for steps.\n"
    )
    assert "        if steps_is_goal(steps_state):\n" in python
    assert "for steps_next in steps_next_states(steps_state):" in python
    assert "            yield next_\n" in python
    assert run(python, tmp_path)["part1"] == "15"


def test_astar_with_manhattan_guess_equals_dijkstra(tmp_path):
    weights = "131\n919\n111\n191\n111\n"
    search = (
        "    Search grid for the cheapest way, called {name}:\n"
        "        Starting from (0, 0).\n"
        "        Every step costs the digit of grid at place.\n"
        "        Stop when place is the bottom-right of grid.\n"
        "{guess}"
    )
    python = py(
        search.format(name="plain", guess="")
        + search.format(name="guessed", guess="        Guessing by the distance from place to (4, 2).\n")
        + "    Whisper plain, guessed.\n"
        "    Santa receives a star for guessed.\n"
    )
    assert "guessed_heap = [(guessed_guess(s), next(TIE), 0, s) for s in guessed_starts]" in python
    assert "(guessed_new + guessed_guess(guessed_next), next(TIE), guessed_new, guessed_next)" in python
    stdout = run_python(python, weights, tmp_path)
    assert stdout.startswith("8 8\n")


def test_path_tracking_returns_a_valid_path(tmp_path):
    python = py(
        "    Search grid for the shortest way, called steps:\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "        Stop when place is the bottom-right of grid.\n"
        "        Remembering the path.\n"
        "    Whisper the path of steps.\n"
        "    Santa receives a star for steps.\n"
    )
    stdout = run_python(python, MAZE, tmp_path)
    path = eval(stdout.splitlines()[0])  # noqa: S307 - our own generated output
    grid = MAZE.split()
    assert path[0] == (0, 0) and path[-1] == (4, 7)
    assert len(path) == 16  # 15 steps
    for (r1, c1), (r2, c2) in zip(path, path[1:]):
        assert abs(r1 - r2) + abs(c1 - c2) == 1
        assert grid[r2][c2] != "#"


def test_dijkstra_path_tracking(tmp_path):
    python = py(
        "    Search grid for the cheapest way, called heat:\n"
        "        Starting from (0, 0).\n"
        "        Every step costs the digit of grid at place.\n"
        "        Stop when place is the bottom-right of grid.\n"
        "        Remembering the path.\n"
        "    Whisper the path of heat.\n"
        "    Santa receives a star for heat.\n"
    )
    assert "                heat_parent[heat_next] = heat_state\n" in python
    stdout = run_python(python, "131\n919\n111\n191\n111\n", tmp_path)
    assert stdout.splitlines()[0] == "[(0, 0), (0, 1), (1, 1), (2, 1), (2, 2), (3, 2), (4, 2)]"
    assert "part1: 8" in stdout


def test_two_searches_in_one_part_do_not_collide(tmp_path):
    python = py(
        "    Search grid for the shortest way, called there:\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "        Stop when place is the bottom-right of grid.\n"
        "    Search grid for the shortest way, called home:\n"
        "        Starting from the bottom-right of grid.\n"
        '        Avoiding "#".\n'
        "        Stop when place is (2, 3).\n"
        "    Whisper there, home.\n"
        "    Santa receives a star for there plus home.\n"
    )
    assert "there_seen" in python and "home_seen" in python
    stdout = run_python(python, MAZE, tmp_path)
    assert stdout.startswith("15 10\n")


def test_flood_fill_gives_a_ledger_of_distances(tmp_path):
    python = py(
        "    Search grid for every reachable state, called seen:\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "    Santa receives a star for seen at the bottom-right of grid.\n"
        "Part two:\n"
        "    Search grid for every reachable state, called seen:\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "    Santa receives a star for the size of seen.\n"
    )
    assert run(python, tmp_path) == {"part1": "15", "part2": "27"}


def test_every_way_counts_paths(tmp_path):
    python = py(
        "    Search grid for every way, called ways:\n"
        "        Starting from (0, 0).\n"
        "        The next states are:\n"
        "            For each d in (east, south):\n"
        "                Let next be state moved d.\n"
        "                If next is inside grid:\n"
        "                    Go to next.\n"
        "        Stop when state is the bottom-right of grid.\n"
        "    Santa receives a star for ways.\n"
    )
    assert run(python, tmp_path, "...\n...\n...\n")["part1"] == "6"


def test_a_search_inside_a_recipe(tmp_path):
    source = (
        "The elves unwrapped the gifts as a floorplan called grid.\n"
        "To walk from start:\n"
        "    The shortest way through grid from start to the bottom-right of grid, avoiding \"#\", is called way.\n"
        "    Report way.\n"
        "Part one:\n"
        "    Santa receives a star for walk from (0, 0).\n"
    )
    assert run(transpile(source, "day01.gb"), tmp_path)["part1"] == "15"


# --- the short form ----------------------------------------------------------------------------------------


def without_comments(python: str) -> str:
    return "\n".join(line for line in python.split("\n") if not line.lstrip().startswith("#"))


def test_short_form_gives_the_code_of_the_long_form(tmp_path):
    short = py(
        '    The shortest way through grid from (0, 0) to the bottom-right of grid, avoiding "#", is called steps.\n'
        "    Santa receives a star for steps.\n"
    )
    long = py(
        "    Search grid for the shortest way, called steps:\n"
        "        Starting from (0, 0).\n"
        '        Avoiding "#".\n'
        "        Stop when place is the bottom-right of grid.\n"
        "    Santa receives a star for steps.\n"
    )
    assert without_comments(short) == without_comments(long)
    assert short.count("# [L") == 3  # unwrap, the short form, the answer
    assert run(short, tmp_path)["part1"] == "15"


def test_short_form_without_avoiding():
    short = py(SHORT)
    long = py(
        "    Search grid for the shortest way, called r:\n"
        "        Starting from (0, 0).\n"
        "        Stop when place is (1, 1).\n"
        "    Santa receives a star for r.\n"
    )
    assert without_comments(short) == without_comments(long)
    assert "_allowed" not in short


# --- grid expressions used by searches ---------------------------------------------------------------------


def test_neighbors_expressions():
    python = py(
        "    Let a be the neighbors of (0, 0) in grid.\n"
        "    Let b be the eight neighbors of (1, 1) in grid.\n"
        "    Santa receives a star for the size of a plus the size of b.\n"
    )
    assert "a = neighbors4(grid, (0, 0))" in python
    assert "b = neighbors8(grid, (1, 1))" in python


def test_neighbors_run(tmp_path):
    python = py(
        "    Let a be the neighbors of (0, 0) in grid.\n"
        "    Let b be the eight neighbors of (1, 1) in grid.\n"
        "    Santa receives a star for the size of a plus the size of b.\n"
    )
    assert run(python, tmp_path)["part1"] == "10"


def test_search_outputs_compile_on_python_311(tmp_path):
    files = []
    for i, body in enumerate(
        [
            FULL_BODY.format(goal=goal, cost=cost, stop=stop, guess=guess)
            for goal, cost, stop, guess in [
                ("the shortest way", "", "        Stop when run is 3.\n", ""),
                ("the cheapest way", "        Every step costs 2.\n", "", "        Guessing by 1.\n"),
                ("every reachable state", "", "", ""),
                ("every way", "", "        Stop when run is 3.\n", ""),
            ]
        ]
    ):
        target = tmp_path / f"search{i}.py"
        target.write_text(py(body), encoding="utf-8", newline="\n")
        files.append(target)
    compile_on_python_311(files)


@pytest.mark.parametrize("node", ["Search", "ShortestWay", "PathOf", "Neighbors"])
def test_search_nodes_left_the_milestone_table(node):
    assert node not in emit_module.MILESTONE
