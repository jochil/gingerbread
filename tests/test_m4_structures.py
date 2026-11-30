"""M4: Garland, Family, Map of roads and topological order.

Spec: Built-in data structures (rows Garland, Family, Map of roads), Built-in algorithms -> Other
algorithms (Topological order) and Search (a map of roads as SPACE). The golden cases
tests/cases/m4_garland_family_roads.gb and m4_roads_dijkstra.gb are also checked by test_golden.py
(exact text, same output, compiles on Python 3.11).
"""

import heapq
import itertools
import pathlib
import random
import subprocess
import sys

import pytest

from gingerbread import cli
from gingerbread.errors import GingerbreadError
from gingerbread.helpers import REGISTRY

CASES = pathlib.Path(__file__).resolve().parent / "cases"
HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def transpile(source: str) -> str:
    return cli.transpile(source, "day01.gb")


def part1_program(body: str) -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return HEADER + "\nPart one:\n" + indented


def error_of(body: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        transpile(part1_program(body))
    return info.value


def execute(python: str, tmp_path, stdin: str = "") -> subprocess.CompletedProcess:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    return subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=20)


def run(python: str, tmp_path, stdin: str = "") -> str:
    result = execute(python, tmp_path, stdin)
    assert result.returncode == 0, result.stderr
    return result.stdout


def run_part1(body: str, tmp_path, stdin: str = "") -> str:
    return run(transpile(part1_program(body)), tmp_path, stdin)


def helper(name: str) -> dict:
    namespace: dict = {}
    for dep in REGISTRY[name].imports:
        exec(dep, namespace)
    exec(REGISTRY[name].source, namespace)
    return namespace


# --- golden cases -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "output"),
    [
        (
            "m4_garland_family_roads",
            "[4, 5, 1, 2, 3] 0 6\n1 and 3 share a circuit\n7 is elsewhere\n[{1, 2, 3}, {8, 7}, {4}]\npart1: 3\n"
            "['C', 'A', 'F', 'B', 'D', 'E'] ['B', 'D']\n2\npart2: CAFBDE\n",
        ),
        ("m4_roads_dijkstra", "['London', 'Paris', 'Dublin', 'Belfast']\npart1: 491\npart2: 1\n"),
    ],
)
def test_golden_case_output(name, output, tmp_path):
    python = transpile((CASES / f"{name}.gb").read_text(encoding="utf-8"))
    expected = (CASES / f"{name}.expected.py").read_text(encoding="utf-8")
    assert python.split("\n", 1)[1] == expected.split("\n", 1)[1]
    assert run(python, tmp_path, (CASES / f"{name}.input").read_text(encoding="utf-8")) == output


# --- garland --------------------------------------------------------------------------------------------


def test_garland_verbs(tmp_path):
    python = transpile(
        part1_program(
            """
A garland called g.
Put 1 into g.
Put 2 into g.
Put 3 into g.
Rotate g by -1.
Take x from g.
Take y from the front of g.
Remove 1 from g.
Let h be [7, 8] as a garland.
Let c be a copy of h.
Rotate c by 1.
Santa receives a star for [x, y, g as a list, h as a list, c as a list].
"""
        )
    )
    assert "g = deque()" in python and "g.rotate(-1)" in python and "x = g.popleft()" in python
    assert "h = deque([7, 8])" in python and "c = h.copy()" in python
    assert run(python, tmp_path) == "part1: [2, 3, [], [7, 8], [8, 7]]\npart2: None\n"


def test_rotate_needs_a_garland():
    error = error_of("A list called xs.\nRotate xs by 1.")
    assert error.line == 5
    assert "only works on a garland" in error.message and "xs is a list" in error.message
    error = error_of("Let xs be rows.\nLet ys be the rest of xs.\nRotate ys by 1.")
    assert error.line == 6 and "unknown kind" in error.message
    error = error_of("Let xs be rows.\nLet ys be xs sorted.\nRotate ys by 1.")
    assert error.line == 6 and "ys is a list" in error.message


# --- family -------------------------------------------------------------------------------------------------


def test_family_helper_groups_with_union_by_size_and_path_compression():
    Family = helper("Family")["Family"]
    f = Family([9])
    for a, b in [(1, 2), (3, 4), (2, 4), (5, 6)]:
        f.join(a, b)
    assert f.groups() == [{9}, {1, 2, 3, 4}, {5, 6}]
    assert f.find(3) == f.find(1) and f.find(5) != f.find(1)
    assert f.size[f.find(1)] == 4
    chain = Family()
    for k in range(1, 50):  # union by size keeps every new item under the one big root
        chain.join(k, k - 1)
    assert len({chain.parent[k] for k in range(50)}) == 1
    deep = Family()
    deep.parent.update({k: k + 1 for k in range(10)})  # a long chain, made by hand
    deep.parent[10] = 10
    deep.size[10] = 11
    assert deep.find(0) == 10
    assert all(deep.parent[k] == 10 for k in range(10)), "find compresses the path"


def test_family_through_the_language(tmp_path):
    out = run_part1(
        """
A family called f holds "z".
For each row in rows:
    Unpack the words of row into a and b.
    Join a and b in f.
Let together be "a" and "c" are related in f.
Let apart be "a" and "e" are related in f.
The elves whisper together, apart, the number of groups in f.
Santa receives a star for (the size of g for each g in the groups of f) sorted.
""",
        tmp_path,
        "a b\nc b\nd e\n",
    )
    assert out == "True False 3\npart1: [1, 2, 3]\npart2: None\n"


def test_related_keeps_boolean_and_working(tmp_path):
    out = run_part1(
        """
A family called f.
Join 1 and 2 in f.
Let x be 1.
If x is 1 and 1 and 2 are related in f:
    The elves whisper "both".
If x is 1 and x is not 2:
    The elves whisper "plain and".
Santa receives a star for 0.
""",
        tmp_path,
    )
    assert out == "both\nplain and\npart1: 0\npart2: None\n"


def test_join_needs_a_family():
    error = error_of("A stocking called s.\nJoin 1 and 2 in s.")
    assert error.line == 5 and "only works on a family" in error.message


def test_family_verbs_on_the_wrong_kind():
    error = error_of("A list called xs.\nLet g be the groups of xs.")
    assert error.line == 5 and "does not work on a list" in error.message


# --- map of roads ---------------------------------------------------------------------------------------------


def test_roads_verbs(tmp_path):
    python = transpile(
        part1_program(
            """
A map of roads called r.
Add a road from "a" to "b" to r.
Add a road from "b" to "c" of length 5 both ways to r.
Let places be the places of r.
Let out be the roads from "b" in r.
Let return-trip be the length of road from "c" to "b" in r.
Santa receives a star for [places, out, return-trip, the length of road from "a" to "b" in r].
"""
        )
    )
    assert "r = defaultdict(dict)" in python
    assert 'r["a"]["b"] = 1\n    r.setdefault("b", {})\n' in python
    assert 'r["b"]["c"] = 5\n    r["c"]["b"] = 5\n' in python
    assert run(python, tmp_path) == "part1: [['a', 'b', 'c'], ['c'], 5, 1]\npart2: None\n"


def test_for_each_place_and_its_roads(tmp_path):
    out = run_part1(
        """
A map of roads called r.
Add a road from 1 to 2 of length 4 to r.
For each place and exits in r:
    The elves whisper place, exits.
Santa receives a star for 0.
""",
        tmp_path,
    )
    assert out == "1 {2: 4}\n2 {}\npart1: 0\npart2: None\n"


def test_add_road_needs_a_map_of_roads():
    error = error_of('A ledger called l.\nAdd a road from 1 to 2 to l.')
    assert error.line == 5 and "only works on a map of roads" in error.message


def test_a_map_of_roads_holds_no_items():
    error = error_of("A map of roads called r holds 1.")
    assert error.line == 4 and "cannot hold items" in error.message


# --- topological order ----------------------------------------------------------------------------------------


def test_topo_order_helper_on_a_small_dag_and_a_cycle():
    topo_order = helper("topo_order")["topo_order"]
    dag = {"shirt": {"tie": 1}, "socks": {"shoes": 1}, "pants": {"shoes": 1, "belt": 1}, "tie": {}, "shoes": {},
           "belt": {}}  # fmt: skip
    assert topo_order(dag) == ["shirt", "socks", "pants", "tie", "shoes", "belt"]
    with pytest.raises(ValueError, match="circle"):
        topo_order({1: {2: 1}, 2: {3: 1}, 3: {1: 1}, 4: {}})


def test_topo_order_ties_keep_insertion_order():
    topo_order = helper("topo_order")["topo_order"]
    assert topo_order({"b": {}, "a": {}, "c": {}}) == ["b", "a", "c"]
    assert topo_order({"x": {"b": 1, "a": 1}, "b": {}, "a": {}}) == ["x", "b", "a"]


def test_topo_order_cycle_is_a_runtime_error(tmp_path):
    python = transpile(
        part1_program(
            """
A map of roads called r.
Add a road from 1 to 2 to r.
Add a road from 2 to 1 to r.
Santa receives a star for the order of r by dependencies.
"""
        )
    )
    result = execute(python, tmp_path)
    assert result.returncode != 0
    assert "ValueError: the roads go in a circle" in result.stderr


# --- a map of roads as a search space ---------------------------------------------------------------------------


def dijkstra(edges, start, goal):
    best, heap = {start: 0}, [(0, start)]
    while heap:
        cost, place = heapq.heappop(heap)
        if place == goal:
            return cost
        if cost > best[place]:
            continue
        for (a, b), length in edges.items():
            if a == place and (b not in best or cost + length < best[b]):
                best[b] = cost + length
                heapq.heappush(heap, (cost + length, b))
    return None


def test_dijkstra_over_random_maps_of_roads_matches_a_reference(tmp_path):
    source = HEADER + """A map of roads called r.
For each row in rows:
    Unpack the numbers in row into a, b and n.
    Add a road from a to b of length n to r.

Part one:
    Search r for the cheapest way, called trip:
        Starting from 0.
        Stop when place is 7.
    Santa receives a star for trip.
"""
    python = transpile(source)
    rng = random.Random(4)
    for _ in range(5):
        edges = {(a, b): rng.randint(1, 9) for a, b in itertools.permutations(range(8), 2) if rng.random() < 0.3}
        stdin = "".join(f"{a} {b} {n}\n" for (a, b), n in edges.items()) or "0 1 1\n"
        if not edges:
            edges = {(0, 1): 1}
        assert run(python, tmp_path, stdin).split("\n")[0] == f"part1: {dijkstra(edges, 0, 7)}"


def test_explicit_costs_override_the_road_length(tmp_path):
    out = run_part1(
        """
A map of roads called r.
Add a road from 1 to 2 of length 10 to r.
Add a road from 2 to 3 of length 10 to r.
Search r for the cheapest way, called trip:
    Starting from 1.
    Every step costs place.
    Stop when place is 3.
Santa receives a star for trip.
""",
        tmp_path,
    )
    assert out == "part1: 5\npart2: None\n"


def test_flood_fill_over_a_map_of_roads(tmp_path):
    out = run_part1(
        """
A map of roads called r.
Add a road from "a" to "b" to r.
Add a road from "b" to "c" to r.
Add a road from "x" to "a" to r.
Search r for every reachable state, called seen:
    Starting from "a".
Santa receives a star for seen.
""",
        tmp_path,
    )
    assert out == "part1: {'a': 0, 'b': 1, 'c': 2}\npart2: None\n"


def test_default_moves_of_a_map_of_roads_know_one_place():
    error = error_of(
        """
A map of roads called r.
Search r for the shortest way, called trip:
    A state is place and steps.
    Starting from 1, 0.
    Stop when place is 2.
Santa receives a star for trip.
"""
    )
    assert error.line == 6 and "default moves of a map of roads only know one place" in error.message


def test_search_over_anything_else_still_needs_next_states():
    error = error_of("Search rows for the shortest way, called trip:\n    Starting from 1.\n    Stop when place is 2.")
    assert error.line == 4 and "floorplan or a map of roads" in error.message
