"""Hand-built ASTs for the spec's complete examples (docs/SPEC.md, Complete examples).

These are exactly what a correct parser produces: `parse(lex(EXAMPLE1_SOURCE)) == EXAMPLE1`.
`EXAMPLE1_CHECKED` / `EXAMPLE2_CHECKED` are what a correct checker produces, so the emitter can
be tested against the golden output without parser or checker.
"""

from gingerbread.ast import (
    AddTo,
    Answer,
    Assign,
    BinOp,
    CheckedProgram,
    Conversion,
    Corner,
    Create,
    Direction,
    First,
    Format,
    ForEach,
    GoalKind,
    GoTo,
    Header,
    If,
    IfBranch,
    Index,
    Inside,
    Int,
    Kind,
    Moved,
    Name,
    Otherwise,
    Part,
    Program,
    Put,
    Reassign,
    Search,
    SearchCost,
    SearchNextStates,
    SearchOnlyWhere,
    SearchStart,
    SearchState,
    SearchStopWhen,
    Str,
    StringOp,
    Total,
    Tuple,
    Turned,
    Unwrap,
    Update,
)


def at(line: int, sentence: str) -> dict:
    """Keyword arguments `line=…, sentence=…` for one sentence."""
    return {"line": line, "sentence": sentence}


# --- Example 1: 2025 day 7 ---------------------------------------------------------------------------

EXAMPLE1_SOURCE = """\
This is the tale of day 7, 2025.
The elves unwrapped the gifts as lines called rows.
The position of "S" in the first of rows is called start.

Part one:
    A stocking called beams holds start.
    0 is called splits.
    For each row in rows:
        A stocking called next-beams.
        For each beam in beams:
            If row at beam is "^":
                Increase splits by 1.
                Put beam minus 1 into next-beams.
                Put beam plus 1 into next-beams.
            Otherwise:
                Put beam into next-beams.
        beams is now next-beams.
    Santa receives a star for splits.

Part two:
    A tally called timelines holds start.
    For each row in rows:
        A tally called next-timelines.
        For each beam and ways in timelines:
            If row at beam is "^":
                Add ways to beam minus 1 in next-timelines.
                Add ways to beam plus 1 in next-timelines.
            Otherwise:
                Add ways to beam in next-timelines.
        timelines is now next-timelines.
    Santa receives a star for the total of timelines.
"""

_1 = at(1, "This is the tale of day 7, 2025.")
_2 = at(2, "The elves unwrapped the gifts as lines called rows.")
_3 = at(3, 'The position of "S" in the first of rows is called start.')
_5 = at(5, "Part one:")
_6 = at(6, "A stocking called beams holds start.")
_7 = at(7, "0 is called splits.")
_8 = at(8, "For each row in rows:")
_9 = at(9, "A stocking called next-beams.")
_10 = at(10, "For each beam in beams:")
_11 = at(11, 'If row at beam is "^":')
_12 = at(12, "Increase splits by 1.")
_13 = at(13, "Put beam minus 1 into next-beams.")
_14 = at(14, "Put beam plus 1 into next-beams.")
_15 = at(15, "Otherwise:")
_16 = at(16, "Put beam into next-beams.")
_17 = at(17, "beams is now next-beams.")
_18 = at(18, "Santa receives a star for splits.")
_20 = at(20, "Part two:")
_21 = at(21, "A tally called timelines holds start.")
_22 = at(22, "For each row in rows:")
_23 = at(23, "A tally called next-timelines.")
_24 = at(24, "For each beam and ways in timelines:")
_25 = at(25, 'If row at beam is "^":')
_26 = at(26, "Add ways to beam minus 1 in next-timelines.")
_27 = at(27, "Add ways to beam plus 1 in next-timelines.")
_28 = at(28, "Otherwise:")
_29 = at(29, "Add ways to beam in next-timelines.")
_30 = at(30, "timelines is now next-timelines.")
_31 = at(31, "Santa receives a star for the total of timelines.")


def _row_at_beam_is_caret(pos: dict) -> BinOp:
    """`row at beam is "^"`"""
    return BinOp("eq", Index(Name("row", **pos), Name("beam", **pos), **pos), Str("^", **pos), **pos)


EXAMPLE1 = Program(
    header=Header(7, 2025, **_1),
    shared=(
        Unwrap(Format.LINES, "rows", **_2),
        Assign(
            StringOp("position", (Str("S", **_3), First(Name("rows", **_3), **_3)), **_3),
            "start",
            **_3,
        ),
    ),
    recipes=(),
    parts=(
        Part(
            1,
            (
                Create(Kind.STOCKING, "beams", items=(Name("start", **_6),), **_6),
                Assign(Int(0, **_7), "splits", **_7),
                ForEach(
                    ("row",),
                    Name("rows", **_8),
                    (
                        Create(Kind.STOCKING, "next-beams", **_9),
                        ForEach(
                            ("beam",),
                            Name("beams", **_10),
                            (
                                If(
                                    (
                                        IfBranch(
                                            _row_at_beam_is_caret(_11),
                                            (
                                                Update("increase", Name("splits", **_12), Int(1, **_12), **_12),
                                                Put(
                                                    BinOp("sub", Name("beam", **_13), Int(1, **_13), **_13),
                                                    "next-beams",
                                                    **_13,
                                                ),
                                                Put(
                                                    BinOp("add", Name("beam", **_14), Int(1, **_14), **_14),
                                                    "next-beams",
                                                    **_14,
                                                ),
                                            ),
                                            **_11,
                                        ),
                                    ),
                                    Otherwise((Put(Name("beam", **_16), "next-beams", **_16),), **_15),
                                    **_11,
                                ),
                            ),
                            **_10,
                        ),
                        Reassign("beams", Name("next-beams", **_17), **_17),
                    ),
                    **_8,
                ),
                Answer(Name("splits", **_18), **_18),
            ),
            **_5,
        ),
        Part(
            2,
            (
                Create(Kind.TALLY, "timelines", items=(Name("start", **_21),), **_21),
                ForEach(
                    ("row",),
                    Name("rows", **_22),
                    (
                        Create(Kind.TALLY, "next-timelines", **_23),
                        ForEach(
                            ("beam", "ways"),
                            Name("timelines", **_24),
                            (
                                If(
                                    (
                                        IfBranch(
                                            _row_at_beam_is_caret(_25),
                                            (
                                                AddTo(
                                                    Name("ways", **_26),
                                                    BinOp("sub", Name("beam", **_26), Int(1, **_26), **_26),
                                                    "next-timelines",
                                                    **_26,
                                                ),
                                                AddTo(
                                                    Name("ways", **_27),
                                                    BinOp("add", Name("beam", **_27), Int(1, **_27), **_27),
                                                    "next-timelines",
                                                    **_27,
                                                ),
                                            ),
                                            **_25,
                                        ),
                                    ),
                                    Otherwise(
                                        (AddTo(Name("ways", **_29), Name("beam", **_29), "next-timelines", **_29),),
                                        **_28,
                                    ),
                                    **_25,
                                ),
                            ),
                            **_24,
                        ),
                        Reassign("timelines", Name("next-timelines", **_30), **_30),
                    ),
                    **_22,
                ),
                Answer(Total(Name("timelines", **_31), **_31), **_31),
            ),
            **_20,
        ),
    ),
    line=1,
    sentence="",
)

EXAMPLE1_CHECKED = CheckedProgram(
    program=EXAMPLE1,
    kinds={
        ("shared", "rows"): Kind.LIST,
        ("shared", "start"): Kind.UNKNOWN,
        ("part1", "beams"): Kind.STOCKING,
        ("part1", "splits"): Kind.UNKNOWN,
        ("part1", "row"): Kind.UNKNOWN,
        ("part1", "next-beams"): Kind.STOCKING,
        ("part1", "beam"): Kind.UNKNOWN,
        ("part2", "timelines"): Kind.TALLY,
        ("part2", "row"): Kind.UNKNOWN,
        ("part2", "next-timelines"): Kind.TALLY,
        ("part2", "beam"): Kind.UNKNOWN,
        ("part2", "ways"): Kind.UNKNOWN,
    },
    python_names={
        ("shared", "rows"): "rows",
        ("shared", "start"): "start",
        ("part1", "beams"): "beams",
        ("part1", "splits"): "splits",
        ("part1", "row"): "row",
        ("part1", "next-beams"): "next_beams",
        ("part1", "beam"): "beam",
        ("part2", "timelines"): "timelines",
        ("part2", "row"): "row",
        ("part2", "next-timelines"): "next_timelines",
        ("part2", "beam"): "beam",
        ("part2", "ways"): "ways",
    },
    recipe_calls={},
    shared_names=["rows", "start"],
)


# --- Example 2: 2023 day 17, part 1 ------------------------------------------------------------------

EXAMPLE2_SOURCE = """\
This is the tale of day 17, 2023.
The elves unwrapped the gifts as a floorplan called city.

Part one:
    Search city for the cheapest way, called heat:
        A state is a place, a heading and a run.
        Starting from the top-left of city, east, 0.
        Starting from the top-left of city, south, 0.
        The next states are:
            For each turn in (heading turned left, heading turned right):
                Go to place moved turn, turn, 1.
            If run is less than 3:
                Go to place moved heading, heading, run plus 1.
        Every step costs the digit of city at place.
        Only where place is inside city.
        Stop when place is the bottom-right of city.
    Santa receives a star for heat.
"""

_e1 = at(1, "This is the tale of day 17, 2023.")
_e2 = at(2, "The elves unwrapped the gifts as a floorplan called city.")
_e4 = at(4, "Part one:")
_e5 = at(5, "Search city for the cheapest way, called heat:")
_e6 = at(6, "A state is a place, a heading and a run.")
_e7 = at(7, "Starting from the top-left of city, east, 0.")
_e8 = at(8, "Starting from the top-left of city, south, 0.")
_e9 = at(9, "The next states are:")
_e10 = at(10, "For each turn in (heading turned left, heading turned right):")
_e11 = at(11, "Go to place moved turn, turn, 1.")
_e12 = at(12, "If run is less than 3:")
_e13 = at(13, "Go to place moved heading, heading, run plus 1.")
_e14 = at(14, "Every step costs the digit of city at place.")
_e15 = at(15, "Only where place is inside city.")
_e16 = at(16, "Stop when place is the bottom-right of city.")
_e17 = at(17, "Santa receives a star for heat.")

EXAMPLE2 = Program(
    header=Header(17, 2023, **_e1),
    shared=(Unwrap(Format.FLOORPLAN, "city", **_e2),),
    recipes=(),
    parts=(
        Part(
            1,
            (
                Search(
                    Name("city", **_e5),
                    GoalKind.CHEAPEST,
                    "heat",
                    state=SearchState(("place", "heading", "run"), **_e6),
                    starts=(
                        SearchStart(
                            (Corner("top-left", Name("city", **_e7), **_e7), Direction("east", **_e7), Int(0, **_e7)),
                            **_e7,
                        ),
                        SearchStart(
                            (Corner("top-left", Name("city", **_e8), **_e8), Direction("south", **_e8), Int(0, **_e8)),
                            **_e8,
                        ),
                    ),
                    next_states=SearchNextStates(
                        (
                            ForEach(
                                ("turn",),
                                Tuple(
                                    (
                                        Turned(Name("heading", **_e10), "left", **_e10),
                                        Turned(Name("heading", **_e10), "right", **_e10),
                                    ),
                                    **_e10,
                                ),
                                (
                                    GoTo(
                                        (
                                            Moved(Name("place", **_e11), Name("turn", **_e11), **_e11),
                                            Name("turn", **_e11),
                                            Int(1, **_e11),
                                        ),
                                        **_e11,
                                    ),
                                ),
                                **_e10,
                            ),
                            If(
                                (
                                    IfBranch(
                                        BinOp("lt", Name("run", **_e12), Int(3, **_e12), **_e12),
                                        (
                                            GoTo(
                                                (
                                                    Moved(Name("place", **_e13), Name("heading", **_e13), **_e13),
                                                    Name("heading", **_e13),
                                                    BinOp("add", Name("run", **_e13), Int(1, **_e13), **_e13),
                                                ),
                                                **_e13,
                                            ),
                                        ),
                                        **_e12,
                                    ),
                                ),
                                **_e12,
                            ),
                        ),
                        **_e9,
                    ),
                    cost=SearchCost(
                        Conversion("digit", Index(Name("city", **_e14), Name("place", **_e14), **_e14), **_e14),
                        **_e14,
                    ),
                    only_where=SearchOnlyWhere(Inside(Name("place", **_e15), Name("city", **_e15), **_e15), **_e15),
                    stop_when=SearchStopWhen(
                        BinOp(
                            "eq",
                            Name("place", **_e16),
                            Corner("bottom-right", Name("city", **_e16), **_e16),
                            **_e16,
                        ),
                        **_e16,
                    ),
                    **_e5,
                ),
                Answer(Name("heat", **_e17), **_e17),
            ),
            **_e4,
        ),
    ),
    line=1,
    sentence="",
)

_HEAT = "part1/search:heat"

EXAMPLE2_CHECKED = CheckedProgram(
    program=EXAMPLE2,
    kinds={
        ("shared", "city"): Kind.FLOORPLAN,
        ("part1", "heat"): Kind.UNKNOWN,
        (_HEAT, "place"): Kind.UNKNOWN,
        (_HEAT, "heading"): Kind.UNKNOWN,
        (_HEAT, "run"): Kind.UNKNOWN,
        (_HEAT, "turn"): Kind.UNKNOWN,
    },
    python_names={
        ("shared", "city"): "city",
        ("part1", "heat"): "heat",
        (_HEAT, "place"): "place",
        (_HEAT, "heading"): "heading",
        (_HEAT, "run"): "run",
        (_HEAT, "turn"): "turn",
    },
    recipe_calls={},
    shared_names=["city"],
)
