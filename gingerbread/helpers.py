"""Helper registry: the few helpers generated day files need (see docs/SPEC.md, Code generation rules).

Each helper is the exact source text the emitter copies into a day file, its dependencies on other
helpers, and the imports it needs (written like the import lines themselves, e.g. `"import re"` or
`"from collections import deque"`). The emitter copies only the helpers a program uses, plus their
dependencies, in the order of `REGISTRY` below.

Layout rule (so the file shape of the spec's Example 2 comes out right): constants are one-line
helpers and are written first, as one block without blank lines; functions follow, each separated
by two blank lines. Keep constants before functions in `REGISTRY`, and keep every constant's
dependencies above it.

The checker reads the keys of `REGISTRY` for name hygiene (a user name that equals a helper name gets
a trailing underscore).
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Helper:
    """One helper: its source (no trailing newline), other helpers it uses, and its import lines."""

    source: str
    deps: list[str] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)

    @property
    def is_constant(self) -> bool:
        """Constants (`TIE = ...`) are grouped in one block; everything else is a `def`/`class`."""
        return not self.source.startswith(("def ", "class ", "@"))


def _direction(name: str, vector: tuple[int, int]) -> Helper:
    return Helper(f"{name} = {vector!r}")


# --- the registry, in emission order: constants first, then functions --------------------------------

REGISTRY: dict[str, Helper] = {
    # constants
    "TIE": Helper("TIE = itertools.count()", imports=["import itertools"]),
    "NORTH": _direction("NORTH", (-1, 0)),
    "NORTH_EAST": _direction("NORTH_EAST", (-1, 1)),
    "EAST": _direction("EAST", (0, 1)),
    "SOUTH_EAST": _direction("SOUTH_EAST", (1, 1)),
    "SOUTH": _direction("SOUTH", (1, 0)),
    "SOUTH_WEST": _direction("SOUTH_WEST", (1, -1)),
    "WEST": _direction("WEST", (0, -1)),
    "NORTH_WEST": _direction("NORTH_WEST", (-1, -1)),
    "ARROWS": Helper(
        'ARROWS = {"^": NORTH, ">": EAST, "v": SOUTH, "<": WEST, "U": NORTH, "R": EAST, "D": SOUTH, "L": WEST}',
        deps=["NORTH", "EAST", "SOUTH", "WEST"],
    ),
    # grid functions (M3)
    "move": Helper(
        "def move(p, d, n=1):\n"
        "    return (p[0] + d[0] * n, p[1] + d[1] * n)"
    ),
    "turn_left": Helper(
        "def turn_left(d):\n"
        "    return (-d[1], d[0])"
    ),
    "turn_right": Helper(
        "def turn_right(d):\n"
        "    return (d[1], -d[0])"
    ),
    "find": Helper(
        "def find(grid, ch):\n"
        "    for r, row in enumerate(grid):\n"
        "        for c, x in enumerate(row):\n"
        "            if x == ch:\n"
        "                return (r, c)\n"
        "    return None"
    ),
    "places": Helper(
        "def places(grid, ch=None):\n"
        "    result = []\n"
        "    for r, row in enumerate(grid):\n"
        "        for c, x in enumerate(row):\n"
        "            if ch is None or x == ch:\n"
        "                result.append((r, c))\n"
        "    return result"
    ),
    "neighbors4": Helper(
        "def neighbors4(grid, p):\n"
        "    result = []\n"
        "    for d in (NORTH, EAST, SOUTH, WEST):\n"
        "        q = move(p, d)\n"
        "        if 0 <= q[0] < len(grid) and 0 <= q[1] < len(grid[0]):\n"
        "            result.append(q)\n"
        "    return result",
        deps=["NORTH", "EAST", "SOUTH", "WEST", "move"],
    ),
    "neighbors8": Helper(
        "def neighbors8(grid, p):\n"
        "    result = []\n"
        "    for d in (NORTH, NORTH_EAST, EAST, SOUTH_EAST, SOUTH, SOUTH_WEST, WEST, NORTH_WEST):\n"
        "        q = move(p, d)\n"
        "        if 0 <= q[0] < len(grid) and 0 <= q[1] < len(grid[0]):\n"
        "            result.append(q)\n"
        "    return result",
        deps=["NORTH", "NORTH_EAST", "EAST", "SOUTH_EAST", "SOUTH", "SOUTH_WEST", "WEST", "NORTH_WEST", "move"],
    ),
    # spans (M2): inclusive (lo, hi) tuples
    "overlap": Helper(
        "def overlap(a, b):\n"
        '    """The span that the inclusive spans a and b share, or None if they share no number."""\n'
        "    lo, hi = max(a[0], b[0]), min(a[1], b[1])\n"
        "    return (lo, hi) if lo <= hi else None"
    ),
    "merge_spans": Helper(
        "def merge_spans(spans):\n"
        '    """Inclusive spans sorted by start, with overlapping spans merged into one.\n'
        "\n"
        "    Spans merge only if they share a number. Adjacent spans such as (1, 3) and (4, 6) stay separate.\n"
        '    """\n'
        "    merged = []\n"
        "    for lo, hi in sorted(spans):\n"
        "        if merged and lo <= merged[-1][1]:\n"
        "            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))\n"
        "        else:\n"
        "            merged.append((lo, hi))\n"
        "    return merged"
    ),
    # recipes (M2): the arguments of a `remembering` recipe must be hashable for functools.cache
    "freeze": Helper(
        "def freeze(x):\n"
        '    """x as a hashable value: lists and chimneys become tuples (a grid a tuple of tuples),\n'
        '    sets become frozensets and dicts frozensets of their (key, value) items."""\n'
        "    if isinstance(x, dict):\n"
        "        return frozenset((freeze(k), freeze(v)) for k, v in x.items())\n"
        "    if isinstance(x, (set, frozenset)):\n"
        "        return frozenset(freeze(v) for v in x)\n"
        "    if isinstance(x, (list, tuple, deque)):\n"
        "        return tuple(freeze(v) for v in x)\n"
        "    return x",
        imports=["from collections import deque"],
    ),
    # family and map of roads (M4)
    "Family": Helper(
        "class Family:\n"
        '    """Union-find: groups of items that were joined (path compression, union by size)."""\n'
        "\n"
        "    def __init__(self, items=()):\n"
        "        self.parent = {}\n"
        "        self.size = {}\n"
        "        for x in items:\n"
        "            self.find(x)\n"
        "\n"
        "    def find(self, x):\n"
        "        if x not in self.parent:\n"
        "            self.parent[x] = x\n"
        "            self.size[x] = 1\n"
        "        root = x\n"
        "        while self.parent[root] != root:\n"
        "            root = self.parent[root]\n"
        "        while self.parent[x] != root:\n"
        "            self.parent[x], x = root, self.parent[x]\n"
        "        return root\n"
        "\n"
        "    def join(self, a, b):\n"
        "        a, b = self.find(a), self.find(b)\n"
        "        if a != b:\n"
        "            if self.size[a] < self.size[b]:\n"
        "                a, b = b, a\n"
        "            self.parent[b] = a\n"
        "            self.size[a] += self.size[b]\n"
        "\n"
        "    def groups(self):\n"
        "        result = {}\n"
        "        for x in self.parent:\n"
        "            result.setdefault(self.find(x), set()).add(x)\n"
        "        return list(result.values())"
    ),
    "topo_order": Helper(
        "def topo_order(roads):\n"
        '    """The places so that every road leads forward (Kahn\'s algorithm); ties keep insertion order."""\n'
        "    incoming = {place: 0 for place in roads}\n"
        "    for place in roads:\n"
        "        for target in roads[place]:\n"
        "            incoming[target] = incoming.get(target, 0) + 1\n"
        "    ready = deque(place for place, count in incoming.items() if count == 0)\n"
        "    order = []\n"
        "    while ready:\n"
        "        place = ready.popleft()\n"
        "        order.append(place)\n"
        "        for target in roads.get(place, ()):\n"
        "            incoming[target] -= 1\n"
        "            if incoming[target] == 0:\n"
        "                ready.append(target)\n"
        "    if len(order) < len(incoming):\n"
        '        raise ValueError("the roads go in a circle, so there is no order by dependencies")\n'
        "    return order",
        imports=["from collections import deque"],
    ),
    # other algorithms (M4)
    "smallest_where": Helper(
        "def smallest_where(lo, hi, test):\n"
        '    """The smallest n from lo to hi with test(n) true, or None (binary search: test must be\n'
        '    false up to some n and true from there on)."""\n'
        "    while lo < hi:\n"
        "        mid = (lo + hi) // 2\n"
        "        if test(mid):\n"
        "            hi = mid\n"
        "        else:\n"
        "            lo = mid + 1\n"
        "    return lo if lo == hi and test(lo) else None"
    ),
    "polygon_area": Helper(
        "def polygon_area(points):\n"
        '    """The area inside a polygon given by its corners in order (shoelace formula)."""\n'
        "    points = list(points)\n"
        "    twice = 0\n"
        "    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):\n"
        "        twice += x1 * y2 - x2 * y1\n"
        "    return abs(twice) // 2"
    ),
    "inner_points": Helper(
        "def inner_points(points):\n"
        '    """The whole-number points strictly inside a polygon with whole-number corners\n'
        '    (Pick\'s theorem: area = inner + boundary / 2 - 1)."""\n'
        "    points = list(points)\n"
        "    twice = boundary = 0\n"
        "    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):\n"
        "        twice += x1 * y2 - x2 * y1\n"
        "        boundary += math.gcd(x2 - x1, y2 - y1)\n"
        "    return (abs(twice) - boundary) // 2 + 1",
        imports=["import math"],
    ),
    # input and output (M1)
    "split_blocks": Helper(
        "def split_blocks(lines):\n"
        "    blocks = [[]]\n"
        "    for line in lines:\n"
        "        line = line.strip()\n"
        "        if line:\n"
        "            blocks[-1].append(line)\n"
        "        elif blocks[-1]:\n"
        "            blocks.append([])\n"
        "    if not blocks[-1]:\n"
        "        blocks.pop()\n"
        "    return blocks"
    ),
    "ints": Helper(
        "def ints(s):\n"
        '    return [int(x) for x in re.findall(r"-?\\d+", s)]',
        imports=["import re"],
    ),
    # string patterns (M2): a captured piece that is a whole number becomes an int
    "cap": Helper(
        "def cap(text):\n"
        '    return int(text) if re.fullmatch(r"-?\\d+", text) else text',
        imports=["import re"],
    ),
    "show": Helper(
        "def show(x):\n"
        "    if isinstance(x, list) and x and all(isinstance(row, list) for row in x):\n"
        '        print("\\n".join("".join(str(c) for c in row) for row in x))\n'
        "    else:\n"
        "        print(x)"
    ),
}


def closure(names, registry: dict[str, Helper] | None = None) -> list[str]:
    """`names` plus every helper they depend on (transitively), in registry order.

    Raises KeyError for a name that is not in the registry.
    """
    registry = REGISTRY if registry is None else registry
    needed: set[str] = set()
    todo = list(names)
    while todo:
        name = todo.pop()
        if name in needed:
            continue
        needed.add(name)
        todo.extend(registry[name].deps)
    return [name for name in registry if name in needed]
