"""Gingerbread AST: one frozen dataclass per sentence form and expression form, plus `CheckedProgram`.

This module is the contract between parser (produces `Program`), checker (produces `CheckedProgram`)
and emitter (consumes `CheckedProgram`). It contains no parsing or emitting logic. See docs/SPEC.md.
"""

# ---------------------------------------------------------------------------------------------------
# EBNF production / sentence form  ->  class        (spec: Grammar reference, Usage manual tables)
# ---------------------------------------------------------------------------------------------------
# program                                           Program(header, shared, recipes, parts)
# header      This is the tale of day N, YEAR.      Header
# toplevel    unwrap | recipe | part | statement    -> Program.shared / .recipes / .parts
# unwrap      … unwrapped the gifts as F called N.  Unwrap      (a statement inside Program.shared)
# format                                            Format (StrEnum)
# part        Part INT:                             Part
# recipe      To WORDS prep params[, remembering]:  Recipe
# prep                                              Recipe.prep / Call.prep (str, see PREPOSITIONS)
# params / param   NAME [as a KIND]                 Param
# block                                             tuple[Stmt, ...] (field `body`)
# Note: …                                           Note        (anywhere a statement can be)
#
# statement:
# let         Let NAME be EXPR.                     Let
# assign      EXPR is called NAME.                  Assign
# reassign    NAME is now EXPR.                     Reassign
#             TARGET at KEY is now EXPR.            IndexAssign
# update      Increase/Decrease T [by E]. Multiply T by E.        Update
# unpack      Unpack EXPR into NAME, NAME and NAME. Unpack
# swap        Swap NAME and NAME.                   Swap
# create      A KIND called NAME [with default E] [holds …[with priority P]].   Create
#             Into a KIND called NAME, put E, E.    Create
# put         Put E into NAME [with priority P]. / Put E at the front of NAME.  Put
# take        Take NAME [and NAME] from [the front|back of] NAME.               Take
# (table)     Remove E from NAME.                   Remove
# (table)     Count E in NAME.                      Count
# (table)     Add E to E in NAME.                   AddTo
# (table)     Rotate NAME by E.                     Rotate
# (table)     Join E and E in NAME.                 Join
# (table)     Add a road from E to E [of length E] [both ways] to NAME.        AddRoad
# ifst        If COND: / Otherwise if COND: / Otherwise:          If, IfBranch, Otherwise
# loop        While COND: / Until COND:             While
#             For each X [and Y] [at I] in E:       ForEach
#             For every X from A [down] to B:       ForFromTo
#             For every X below N:                  ForBelow
#             Repeat N times: / Repeat forever:     Repeat
#             Repeat until NAME stops changing:     RepeatUntilStable
#             Repeat N times, skipping cycles in NAME:              RepeatSkippingCycles
#             For every pair A and B in E:          ForPairs
#             For every group G of N in E:          ForGroups
#             For every order O of E:               ForOrders
#             For every choice C of N from E:       ForChoices
#             For every choice A from E and B from E:               ForProduct
#             For every window W of N in E:         ForWindows
#             For each match of "PAT" in E:         ForEachMatch
# (strings)   Read E as "PAT".                      ReadAs
# search      Search E for GOAL, called NAME:       Search
# goalkind                                          GoalKind (StrEnum)
# searchbody  A state is F, F and F.                SearchState
#             Starting from E, E.                   SearchStart
#             The next states are:                  SearchNextStates
#             Go to E, E.     (inside that block)   GoTo
#             Every step costs E.                   SearchCost
#             Only where COND.                      SearchOnlyWhere
#             Avoiding "#".                         SearchAvoiding
#             Stop when COND.                       SearchStopWhen
#             Guessing by E.                        SearchGuess
#             Remembering the path.                 SearchRememberPath
# fields                                            SearchState.fields
# (short)     The shortest way through G from P to Q[, avoiding "#"], is called NAME.   ShortestWay
# answer      Santa receives a star for E.          Answer
# report      Report [E].                           Report
# print       The elves whisper E[, E].             Whisper
#             Show NAME.                            Show
#             Stop. / Skip.                         Stop / Skip
# call        WORDS prep args.   (as a statement)   ExprStmt(Call)
# args                                              Call.args
#
# expressions (precedence level from the spec in brackets):
# NAME, INT, STRING, yes/no/nice/naughty, nothing, it               Name, Int, Str, Bool, Nothing, It
# (a, b) / [a, b]                                   Tuple / List
# north … north-west                                Direction
# the four directions / every direction             Directions
# the direction called E                            DirectionCalled
# A if COND, otherwise B                  [1]       Conditional
# or, and                                 [2, 3]    BinOp("or"/"and")
# not X                                   [4]       UnaryOp("not")
# is, is not, is less than … is in, is not in, is within          [5]   BinOp
# is empty / is not empty                 [5]       UnaryOp("empty"/"not_empty")
# is between A and B                      [5]       Between
# E matches "PAT"                         [5]       Matches
# G shows E at P                          [5]       GridShows
# P is inside G                           [5]       Inside
# P is not inside G                       [5]       UnaryOp("not", Inside)
# A and B are related in F                [5]       Related
# s starts with / ends with / contains x  [5]       StringOp
# plus minus times divided (exactly) by modulo to the power of      [6-8]  BinOp
# negative X / -X                         [9]       UnaryOp("neg")
# E at K                                  [10]      Index
# P moved D [by N]                        [10]      Moved
# D turned left|right|around, G turned right        [10]  Turned
# E sorted [by E] [descending]            [10]      Sorted
# E reversed / G flipped                  [10]      Reversed / Flipped
# A paired with B                         [10]      PairedWith
# E without item I                        [10]      WithoutItem
# E read as FORMAT                        [10]      ReadAsFormat
# E as a KIND                             [10]      AsKind
# a shared with / joined with / without b [10]      BinOp("intersect"/"union"/"difference")
# s split by / xs joined by / s with a replaced by b / s trimmed   [10]  StringOp
# spans merged                            [10]      Merged
# the sum|product|least|greatest of E [by E]        Aggregate
# the AGG of E for each X in E [where C]            Generator
# the size of E                                     Size
# how many E in E                                   HowMany
# the count of X in E where C                       CountWhere
# any X in E where C / every X in E where C         AnyAll
# every match of "PAT" in E                         EveryMatch
# items I to J of E                                 Items
# the first [N] of E / the last [N] of E            First / Last
# the rest of E / the top of E                      Rest / Top
# a [deep] copy of E                                Copy
# the absolute|sign|square root|gcd|lcm of …, the distance from P to Q    MathFunc
# the number in|numbers in|whole numbers in|number of|digits of|digit of|text of E   Conversion
# the words of / the characters of / the position of x in s              StringOp
# the keys of / the values of E                     Keys / Values
# the total of E / the N most common in E           Total / MostCommon
# the height of / the width of / the columns of G   Height / Width / Columns
# the top-left|top-right|bottom-left|bottom-right of G                   Corner
# the place where G shows E                         PlaceWhere
# the places in G [showing E]                       GridPlaces
# the [eight] neighbors of P in G                   Neighbors
# the span from A to B                              SpanRange
# the length of S                                   SpanLength
# the overlap of A and B                            Overlap
# the groups of F / the number of groups in F       Groups / GroupCount
# the roads from A in R                             RoadsFrom
# the length of road from A to B in R               RoadLength
# the places of R                                   RoadPlaces
# the order of R by dependencies                    TopoOrder
# the smallest N from LO to HI where C              SmallestWhere
# the area of polygon E / the inner points of polygon E                   PolygonArea / PolygonInnerPoints
# the path of NAME                                  PathOf
# the windows of N in E                             Windows
# WORDS prep args                                   Call
# ---------------------------------------------------------------------------------------------------
#
# Conventions every node follows (the parser MUST produce exactly this, the emitter MAY rely on it):
# * Every node has keyword-only `line: int` and `sentence: str`. `line` is the 1-based line where the
#   sentence starts. `sentence` is the sentence's source text without leading indentation, with any
#   continuation lines joined by a single space, including the final "." or ":". It is what the
#   emitter writes after `# [Ln] `. Expression nodes carry the line and sentence of the sentence
#   they appear in. `Program` has line 1 and sentence "".
# * Names are the raw .gb spelling ("next-beams"). Only the checker maps them to Python names.
# * Recipe names are their words joined by one space ("count paths"), without the preposition.
# * Children are tuples, never lists. Optional children are `None`; absent lists are `()`.
# * Articles, `Then` and narrators are never represented. Number words are `Int`.
# * Strings (`Str.value`, patterns, `SearchAvoiding.text`) hold the decoded value (escapes applied).
# * A parenthesized single expression is that expression (no wrapper node).
# * Generic nodes (`BinOp`, `UnaryOp`, `StringOp`, `Conversion`, `Aggregate`, `MathFunc`, …) take
#   only the op strings in the matching `*_OPS` / `*_FUNCS` constant below; tests enforce the sets.

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, fields, replace
from enum import StrEnum
from typing import Literal

from gingerbread.errors import GingerbreadError

# --- vocabularies -----------------------------------------------------------------------------------


class Kind(StrEnum):
    """Collection kind of a name, recorded by the checker (spec: Pass responsibilities)."""

    LIST = "list"
    SACK = "sack"
    CHIMNEY = "chimney"
    WORKSHOP = "workshop"
    STOCKING = "stocking"
    LEDGER = "ledger"
    TALLY = "tally"
    FLOORPLAN = "floorplan"
    GARLAND = "garland"
    FAMILY = "family"
    ROADS = "roads"
    SPAN = "span"
    UNKNOWN = "unknown"


class Format(StrEnum):
    """Input format of `unwrapped … as FORMAT` and `E read as FORMAT`.

    Kind the checker records for an unwrapped name: FLOORPLAN -> Kind.FLOORPLAN, TEXT -> Kind.UNKNOWN,
    all others -> Kind.LIST.
    """

    TEXT = "text"
    LINES = "lines"
    BLOCKS = "blocks"
    NUMBERS = "numbers"
    NUMBER_LINES = "number lines"
    FLOORPLAN = "floorplan"


class GoalKind(StrEnum):
    """GOAL-KIND of a Search (articles dropped)."""

    SHORTEST = "shortest way"
    CHEAPEST = "cheapest way"
    EVERY_REACHABLE = "every reachable state"
    EVERY_WAY = "every way"


type BinaryOp = Literal[
    "add", "sub", "mul", "floordiv", "truediv", "mod", "pow",
    "eq", "ne", "lt", "gt", "le", "ge", "in", "not_in", "within",
    "and", "or",
    "intersect", "union", "difference",
]  # fmt: skip
BINARY_OPS = frozenset({
    "add",        # plus, +
    "sub",        # minus, -
    "mul",        # times, *
    "floordiv",   # divided by, /   (Python //)
    "truediv",    # divided exactly by
    "mod",        # modulo, %
    "pow",        # to the power of, **
    "eq",         # is, ==
    "ne",         # is not, !=
    "lt",         # is less than, <
    "gt",         # is more than, is greater than, >
    "le",         # is at most, <=
    "ge",         # is at least, >=
    "in",         # is in
    "not_in",     # is not in
    "within",     # X is within SPAN          (lo <= x <= hi)
    "and",        # and
    "or",         # or
    "intersect",  # a shared with b   (&)
    "union",      # a joined with b   (|)
    "difference", # a without b       (-)    (`without item` is WithoutItem)
})  # fmt: skip

type UnaryOpName = Literal["neg", "not", "empty", "not_empty"]
UNARY_OPS = frozenset({"neg", "not", "empty", "not_empty"})  # negative X / -X, not X, X is empty, X is not empty

type StringOpName = Literal[
    "words", "characters", "split", "join", "replace", "trim", "starts_with", "ends_with", "position", "contains"
]
#: op -> operand roles, in the order of StringOp.operands (always the surface order of the sentence)
STRING_OPS: dict[str, tuple[str, ...]] = {
    "words": ("s",),                    # the words of s              s.split()
    "characters": ("s",),               # the characters of s         list(s)
    "split": ("s", "sep"),              # s split by ","              s.split(",")
    "join": ("xs", "sep"),              # xs joined by ","            ",".join(str(x) for x in xs)
    "replace": ("s", "old", "new"),     # s with "a" replaced by "b"  s.replace("a", "b")
    "trim": ("s",),                     # s trimmed                   s.strip()
    "starts_with": ("s", "prefix"),     # s starts with "x"
    "ends_with": ("s", "suffix"),       # s ends with "x"
    "position": ("item", "s"),          # the position of x in s      s.index(x)
    "contains": ("s", "item"),          # s contains "x"              "x" in s
}  # fmt: skip

type ConversionOp = Literal["number_in", "numbers_in", "whole_numbers_in", "number_of", "digits", "digit", "text"]
CONVERSION_OPS = frozenset({
    "number_in",   # the number in s    first int in s
    "numbers_in",  # the numbers in s   all ints in s
    "whole_numbers_in",  # the whole numbers in s   all unsigned ints in s ("11-22" -> [11, 22])
    "number_of",   # the number of s    int(s) for the whole string
    "digits",      # the digits of n
    "digit",       # the digit of s     int(s) for one character
    "text",        # the text of x      str(x)
})  # fmt: skip

type AggregateFunc = Literal["sum", "product", "least", "greatest"]
AGGREGATE_FUNCS = frozenset({"sum", "product", "least", "greatest"})
type GeneratorAgg = Literal["sum", "product", "least", "greatest", "list", "set"]
GENERATOR_AGGS = frozenset({"sum", "product", "least", "greatest", "list", "set"})

type MathFuncName = Literal["absolute", "sign", "sqrt", "gcd", "lcm", "distance"]
#: func -> allowed numbers of args
MATH_FUNCS: dict[str, tuple[int, ...]] = {
    "absolute": (1,),   # the absolute of x
    "sign": (1,),       # the sign of x
    "sqrt": (1,),       # the square root of x
    "gcd": (1, 2),      # the gcd of xs / the gcd of a and b
    "lcm": (1, 2),      # the lcm of xs / the lcm of a and b
    "distance": (2,),   # the distance from P to Q   (Manhattan)
}  # fmt: skip

type UpdateOp = Literal["increase", "decrease", "multiply"]
UPDATE_OPS = frozenset({"increase", "decrease", "multiply"})
type PutEnd = Literal["back", "front"]
PUT_ENDS = frozenset({"back", "front"})
type TakeEnd = Literal["natural", "front", "back"]
TAKE_ENDS = frozenset({"natural", "front", "back"})  # natural: no "the front/back of" in the sentence
type TurnWay = Literal["left", "right", "around"]
TURN_WAYS = frozenset({"left", "right", "around"})
type Quantifier = Literal["any", "every"]
QUANTIFIERS = frozenset({"any", "every"})
type CornerName = Literal["top-left", "top-right", "bottom-left", "bottom-right"]
CORNERS = frozenset({"top-left", "top-right", "bottom-left", "bottom-right"})
type DirectionName = Literal[
    "north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"
]
DIRECTIONS = frozenset({"north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"})
PREPOSITIONS = frozenset({"from", "with", "of", "for", "on"})


# --- base classes -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Node:
    """Base of every AST node: `line` and `sentence` (keyword-only, see the conventions above)."""

    line: int = field(kw_only=True)
    sentence: str = field(kw_only=True)


@dataclass(frozen=True, slots=True)
class Stmt(Node):
    """Base of every statement (anything that can stand in a `body`)."""


@dataclass(frozen=True, slots=True)
class Expr(Node):
    """Base of every expression (conditions included)."""


# --- program level ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Header(Node):
    """`This is the tale of day N, YEAR.`"""

    day: int
    year: int


@dataclass(frozen=True, slots=True)
class Note(Stmt):
    """`Note: TEXT` — `text` is everything after `Note:`, stripped. Emitted as `# TEXT` (no `[Ln]`)."""

    text: str


@dataclass(frozen=True, slots=True)
class Unwrap(Stmt):
    """`The elves unwrapped the gifts as FORMAT called NAME.` (a statement in Program.shared)"""

    format: Format
    name: str


@dataclass(frozen=True, slots=True)
class Param(Node):
    """Recipe parameter `NAME [as a KIND]` (line/sentence of the recipe header)."""

    name: str
    kind: Kind | None = None


@dataclass(frozen=True, slots=True)
class Recipe(Node):
    """`To WORDS PREP PARAM, PARAM and PARAM[, remembering]:` + block."""

    name_words: tuple[str, ...]
    prep: str  # one of PREPOSITIONS
    params: tuple[Param, ...]
    remembering: bool
    body: tuple[Stmt, ...]

    @property
    def name(self) -> str:
        """Recipe name as used in Call.recipe, CheckedProgram and scope ids: words joined by a space."""
        return " ".join(self.name_words)


@dataclass(frozen=True, slots=True)
class Part(Node):
    """`Part one:` / `Part two:` (also `Part 1:` / `Part 2:`) + block. `number` is 1 or 2."""

    number: int
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class Program(Node):
    """A whole .gb file (line=1, sentence="").

    `shared` holds every top-level statement in source order, including `Unwrap` and top-level `Note`s
    (also those written after a part; a non-Note statement after the first part is a checker error).
    `recipes` and `parts` are in source order.
    """

    header: Header | None
    shared: tuple[Stmt, ...]
    recipes: tuple[Recipe, ...] = ()
    parts: tuple[Part, ...] = ()

    @property
    def unwrap(self) -> Unwrap | None:
        """The (first) Unwrap statement in shared setup, if any."""
        return next((s for s in self.shared if isinstance(s, Unwrap)), None)

    def part(self, number: int) -> Part | None:
        """The part with this number, or None if the program has none."""
        return next((p for p in self.parts if p.number == number), None)


# --- statements: variables --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Let(Stmt):
    """`Let NAME be EXPR.` (`Let NAME be EXPR as a KIND.` has value=AsKind(...))"""

    name: str
    value: Expr


@dataclass(frozen=True, slots=True)
class Assign(Stmt):
    """`EXPR is called NAME.`"""

    value: Expr
    name: str


@dataclass(frozen=True, slots=True)
class Reassign(Stmt):
    """`NAME is now EXPR.`"""

    name: str
    value: Expr


@dataclass(frozen=True, slots=True)
class IndexAssign(Stmt):
    """`TARGET at KEY is now EXPR.` (list index, ledger/tally key, floorplan place; target is postfix-level)"""

    target: Expr
    key: Expr
    value: Expr


@dataclass(frozen=True, slots=True)
class Update(Stmt):
    """`Increase T [by E].` / `Decrease T [by E].` / `Multiply T by E.` (op in UPDATE_OPS; T is Name or Index)"""

    op: UpdateOp
    target: Expr
    amount: Expr | None = None  # None: no "by" (means 1); never None for multiply


@dataclass(frozen=True, slots=True)
class Unpack(Stmt):
    """`Unpack EXPR into NAME, NAME and NAME.`"""

    value: Expr
    names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Swap(Stmt):
    """`Swap NAME and NAME.`"""

    first: str
    second: str


# --- statements: collections ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Create(Stmt):
    """`A KIND called NAME [with default E] [holds E, E [with priority P]].` / `Into a KIND called NAME, put E, E.`

    `A map of roads called r.` has kind=Kind.ROADS. Both surface forms give the same node.
    """

    kind: Kind
    name: str
    default: Expr | None = None
    items: tuple[Expr, ...] = ()
    priority: Expr | None = None


@dataclass(frozen=True, slots=True)
class Put(Stmt):
    """`Put E into NAME [with priority P].` (end="back") / `Put E at the front of NAME.` (end="front")"""

    value: Expr
    target: str
    end: PutEnd = "back"
    priority: Expr | None = None


@dataclass(frozen=True, slots=True)
class Take(Stmt):
    """`Take NAME [and PRIO] from [the front of | the back of] SOURCE.` (end in TAKE_ENDS)"""

    name: str
    source: str
    end: TakeEnd = "natural"
    priority_name: str | None = None  # `Take X and P from w.` (workshop)


@dataclass(frozen=True, slots=True)
class Remove(Stmt):
    """`Remove E from NAME.`"""

    value: Expr
    source: str


@dataclass(frozen=True, slots=True)
class Count(Stmt):
    """`Count E in NAME.` (tally: t[e] += 1)"""

    value: Expr
    target: str


@dataclass(frozen=True, slots=True)
class AddTo(Stmt):
    """`Add AMOUNT to KEY in NAME.` (tally: t[key] += amount)"""

    amount: Expr
    key: Expr
    target: str


@dataclass(frozen=True, slots=True)
class Rotate(Stmt):
    """`Rotate NAME by E.` (garland)"""

    target: str
    amount: Expr


@dataclass(frozen=True, slots=True)
class Join(Stmt):
    """`Join A and B in NAME.` (family)"""

    first: Expr
    second: Expr
    family: str


@dataclass(frozen=True, slots=True)
class AddRoad(Stmt):
    """`Add a road from A to B [of length N] [both ways] to NAME.` (map of roads)"""

    source: Expr
    dest: Expr
    roads: str
    length: Expr | None = None
    both_ways: bool = False


# --- statements: control flow -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class IfBranch(Node):
    """`If COND:` (first branch) or `Otherwise if COND:` + block; carries its own line/sentence."""

    cond: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class Otherwise(Node):
    """`Otherwise:` + block; carries its own line/sentence."""

    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class If(Stmt):
    """`If COND:` … {`Otherwise if COND:` …} [`Otherwise:` …]. line/sentence equal branches[0]'s."""

    branches: tuple[IfBranch, ...]  # at least one
    otherwise: Otherwise | None = None


@dataclass(frozen=True, slots=True)
class While(Stmt):
    """`While COND:` (negate=False) / `Until COND:` (negate=True) + block."""

    cond: Expr
    body: tuple[Stmt, ...]
    negate: bool = False


@dataclass(frozen=True, slots=True)
class ForEach(Stmt):
    """`For each X in E:` / `For each X and Y in E:` / `For each X at I in E:` + block."""

    names: tuple[str, ...]  # ("x",) or ("x", "y")
    iterable: Expr
    body: tuple[Stmt, ...]
    index_name: str | None = None  # the I of `at I`


@dataclass(frozen=True, slots=True)
class ForFromTo(Stmt):
    """`For every X from A to B:` (inclusive) / `For every X from A down to B:` (descending=True) + block."""

    name: str
    start: Expr
    stop: Expr
    body: tuple[Stmt, ...]
    descending: bool = False


@dataclass(frozen=True, slots=True)
class ForBelow(Stmt):
    """`For every X below N:` + block (range(n))."""

    name: str
    limit: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class Repeat(Stmt):
    """`Repeat N times:` / `Repeat forever:` (count=None) + block."""

    count: Expr | None
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class RepeatUntilStable(Stmt):
    """`Repeat until NAME stops changing:` + block (fixpoint)."""

    name: str
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class RepeatSkippingCycles(Stmt):
    """`Repeat N times, skipping cycles in NAME:` + block (cycle skip)."""

    count: Expr
    name: str
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForPairs(Stmt):
    """`For every pair A and B in E:` + block (combinations of 2)."""

    names: tuple[str, str]
    source: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForGroups(Stmt):
    """`For every group G of N in E:` + block (combinations of N)."""

    name: str
    size: Expr
    source: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForOrders(Stmt):
    """`For every order O of E:` + block (permutations)."""

    name: str
    source: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForChoices(Stmt):
    """`For every choice C of N from E:` + block (product with repeat=N)."""

    name: str
    size: Expr
    source: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForProduct(Stmt):
    """`For every choice A from E and B from E:` + block (cartesian product; names[i] ranges over sources[i])."""

    names: tuple[str, ...]
    sources: tuple[Expr, ...]
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForWindows(Stmt):
    """`For every window W of N in E:` + block."""

    name: str
    size: Expr
    source: Expr
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ForEachMatch(Stmt):
    """`For each match of "PAT" in E:` + block; binds the pattern's names in the block."""

    pattern: str
    source: Expr
    names: tuple[str, ...]  # every {…} placeholder of `pattern` in order, "_" included (matched, not bound)
    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class ReadAs(Stmt):
    """`Read E as "PAT".` — binds the pattern's names or raises naming the line."""

    source: Expr
    pattern: str
    names: tuple[str, ...]  # as in ForEachMatch.names


@dataclass(frozen=True, slots=True)
class Stop(Stmt):
    """`Stop.` (break)"""


@dataclass(frozen=True, slots=True)
class Skip(Stmt):
    """`Skip.` (continue)"""


@dataclass(frozen=True, slots=True)
class Report(Stmt):
    """`Report E.` / `Report.` (value=None) — return from a recipe."""

    value: Expr | None = None


@dataclass(frozen=True, slots=True)
class Answer(Stmt):
    """`Santa receives a star for E.` — the part's answer."""

    value: Expr


@dataclass(frozen=True, slots=True)
class Whisper(Stmt):
    """`The elves whisper E[, E].` — debug print."""

    values: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Show(Stmt):
    """`Show NAME.` — pretty-print."""

    name: str


@dataclass(frozen=True, slots=True)
class ExprStmt(Stmt):
    """`WORDS PREP ARGS.` — a recipe call used as a statement."""

    call: Call


# --- statements: search -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SearchState(Node):
    """`A state is F, F and F.` (articles before fields dropped)."""

    fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SearchStart(Node):
    """`Starting from E, E, E.` (one node per start; values are the state's fields)."""

    values: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class SearchNextStates(Node):
    """`The next states are:` + block (each GoTo yields one successor)."""

    body: tuple[Stmt, ...]


@dataclass(frozen=True, slots=True)
class GoTo(Stmt):
    """`Go to E, E, E.` — only inside a SearchNextStates body."""

    values: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class SearchCost(Node):
    """`Every step costs E.`"""

    value: Expr


@dataclass(frozen=True, slots=True)
class SearchOnlyWhere(Node):
    """`Only where COND.`"""

    cond: Expr


@dataclass(frozen=True, slots=True)
class SearchAvoiding(Node):
    """`Avoiding "#".`"""

    text: str


@dataclass(frozen=True, slots=True)
class SearchStopWhen(Node):
    """`Stop when COND.`"""

    cond: Expr


@dataclass(frozen=True, slots=True)
class SearchGuess(Node):
    """`Guessing by E.`"""

    value: Expr


@dataclass(frozen=True, slots=True)
class SearchRememberPath(Node):
    """`Remembering the path.`"""


@dataclass(frozen=True, slots=True)
class Search(Stmt):
    """`Search SPACE for GOAL-KIND, called NAME:` + search body. Every sub-sentence has its own node.

    `notes` holds `Note:` lines written inside the search body (emitted right after the Search comment).
    """

    space: Expr  # postfix level
    goal: GoalKind
    name: str
    state: SearchState | None = None  # None: one field, `state` (or `place` with the grid default)
    starts: tuple[SearchStart, ...] = ()
    next_states: SearchNextStates | None = None
    cost: SearchCost | None = None
    only_where: SearchOnlyWhere | None = None
    avoiding: SearchAvoiding | None = None
    stop_when: SearchStopWhen | None = None
    guess: SearchGuess | None = None
    remember_path: SearchRememberPath | None = None
    notes: tuple[Note, ...] = ()


@dataclass(frozen=True, slots=True)
class ShortestWay(Stmt):
    """`The shortest way through GRID from P to Q[, avoiding "#"], is called NAME.` (Search short form)

    The parser tries this before the generic `Assign`.
    """

    grid: Expr
    start: Expr
    goal: Expr
    name: str
    avoiding: str | None = None


# --- expressions: atoms -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Name(Expr):
    """`NAME` — a variable (raw spelling)."""

    name: str


@dataclass(frozen=True, slots=True)
class Int(Expr):
    """`42`, `-3`, `1_000_000`, `zero` … `twelve`."""

    value: int


@dataclass(frozen=True, slots=True)
class Str(Expr):
    """`"text"` (value has escapes applied)."""

    value: str


@dataclass(frozen=True, slots=True)
class Bool(Expr):
    """`yes` / `nice` (True), `no` / `naughty` (False)."""

    value: bool


@dataclass(frozen=True, slots=True)
class Nothing(Expr):
    """`nothing` (None)."""


@dataclass(frozen=True, slots=True)
class It(Expr):
    """`it` — the element inside `sorted by` / `least of … by` / `greatest of … by`."""


@dataclass(frozen=True, slots=True)
class Tuple(Expr):
    """`(a, b, c)`."""

    items: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class List(Expr):
    """`[a, b, c]`."""

    items: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Direction(Expr):
    """`north`, `east`, …, `north-west` (name in DIRECTIONS)."""

    name: DirectionName


@dataclass(frozen=True, slots=True)
class Directions(Expr):
    """`the four directions` (eight=False) / `every direction` (eight=True)."""

    eight: bool


@dataclass(frozen=True, slots=True)
class DirectionCalled(Expr):
    """`the direction called E` (E is "^", ">", "v", "<", "U", "R", "D" or "L")."""

    symbol: Expr


# --- expressions: operators -------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BinOp(Expr):
    """Binary operator, op in BINARY_OPS (`plus`, `+`, `is`, `is at least`, `and`, `shared with`, …)."""

    op: BinaryOp
    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class UnaryOp(Expr):
    """`negative X` / `-X` (neg), `not X` (not), `X is empty` (empty), `X is not empty` (not_empty)."""

    op: UnaryOpName
    operand: Expr


@dataclass(frozen=True, slots=True)
class Between(Expr):
    """`X is between A and B` (inclusive)."""

    value: Expr
    low: Expr
    high: Expr


@dataclass(frozen=True, slots=True)
class Conditional(Expr):
    """`A if COND, otherwise B`."""

    then: Expr
    cond: Expr
    otherwise: Expr


@dataclass(frozen=True, slots=True)
class Matches(Expr):
    """`E matches "PAT"` — condition; in `If`/`Otherwise if` it binds the names inside that branch."""

    subject: Expr
    pattern: str
    names: tuple[str, ...]  # as in ForEachMatch.names


# --- expressions: postfix forms ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Index(Expr):
    """`E at K` (list/string index, ledger/tally key, floorplan place)."""

    target: Expr
    key: Expr


@dataclass(frozen=True, slots=True)
class Moved(Expr):
    """`P moved D [by N]`."""

    place: Expr
    direction: Expr
    count: Expr | None = None


@dataclass(frozen=True, slots=True)
class Turned(Expr):
    """`D turned left|right|around`, `G turned right` (floorplan rotation; emitter decides by kind)."""

    operand: Expr
    way: TurnWay


@dataclass(frozen=True, slots=True)
class Sorted(Expr):
    """`E sorted [by KEY] [descending]` (`it` is the element in KEY)."""

    source: Expr
    key: Expr | None = None
    descending: bool = False


@dataclass(frozen=True, slots=True)
class Reversed(Expr):
    """`E reversed`."""

    source: Expr


@dataclass(frozen=True, slots=True)
class Flipped(Expr):
    """`G flipped` (reverse rows of a floorplan)."""

    grid: Expr


@dataclass(frozen=True, slots=True)
class PairedWith(Expr):
    """`A paired with B` (list(zip(a, b)))."""

    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class WithoutItem(Expr):
    """`E without item I` (copy without index I)."""

    source: Expr
    index: Expr


@dataclass(frozen=True, slots=True)
class ReadAsFormat(Expr):
    """`E read as FORMAT`."""

    source: Expr
    format: Format


@dataclass(frozen=True, slots=True)
class AsKind(Expr):
    """`E as a KIND` (conversion; `Let NAME be E as a KIND.` records the kind)."""

    operand: Expr
    kind: Kind


@dataclass(frozen=True, slots=True)
class Merged(Expr):
    """`SPANS merged` (sorted, merged list of spans)."""

    spans: Expr


# --- expressions: value forms (`the X of E`, operand at postfix level) ------------------------------


@dataclass(frozen=True, slots=True)
class Aggregate(Expr):
    """`the sum|product|least|greatest of E` / `the least|greatest of E by KEY` (func in AGGREGATE_FUNCS)."""

    func: AggregateFunc
    operand: Expr
    key: Expr | None = None  # only for least/greatest; `it` is the element


@dataclass(frozen=True, slots=True)
class Generator(Expr):
    """`the AGG of ELEMENT for each X [and Y] in ITERABLE [where COND]` (agg in GENERATOR_AGGS)."""

    agg: GeneratorAgg
    element: Expr
    names: tuple[str, ...]
    iterable: Expr
    where: Expr | None = None


@dataclass(frozen=True, slots=True)
class Size(Expr):
    """`the size of E` (len)."""

    operand: Expr


@dataclass(frozen=True, slots=True)
class HowMany(Expr):
    """`how many ITEM in SOURCE` (occurrences)."""

    item: Expr
    source: Expr


@dataclass(frozen=True, slots=True)
class CountWhere(Expr):
    """`the count of X [and Y] in ITERABLE where COND`."""

    names: tuple[str, ...]
    iterable: Expr
    cond: Expr


@dataclass(frozen=True, slots=True)
class AnyAll(Expr):
    """`any X in E where COND` (quantifier="any") / `every X in E where COND` (quantifier="every")."""

    quantifier: Quantifier
    names: tuple[str, ...]
    iterable: Expr
    cond: Expr


@dataclass(frozen=True, slots=True)
class EveryMatch(Expr):
    """`every match of "PAT" in E` (list of capture tuples)."""

    pattern: str
    source: Expr
    names: tuple[str, ...]  # as in ForEachMatch.names


@dataclass(frozen=True, slots=True)
class Items(Expr):
    """`items I to J of E` (inclusive slice)."""

    source: Expr
    start: Expr
    stop: Expr


@dataclass(frozen=True, slots=True)
class First(Expr):
    """`the first of E` (count=None: xs[0]) / `the first N of E` (xs[:n])."""

    source: Expr
    count: Expr | None = None


@dataclass(frozen=True, slots=True)
class Last(Expr):
    """`the last of E` (count=None: xs[-1]) / `the last N of E` (xs[-n:])."""

    source: Expr
    count: Expr | None = None


@dataclass(frozen=True, slots=True)
class Rest(Expr):
    """`the rest of E` (xs[1:])."""

    source: Expr


@dataclass(frozen=True, slots=True)
class Top(Expr):
    """`the top of E` (sack: s[-1])."""

    source: Expr


@dataclass(frozen=True, slots=True)
class Copy(Expr):
    """`a copy of E` (deep=False) / `a deep copy of E` (deep=True)."""

    operand: Expr
    deep: bool = False


@dataclass(frozen=True, slots=True)
class MathFunc(Expr):
    """`the absolute|sign|square root|gcd|lcm of …`, `the distance from P to Q` (func/arity in MATH_FUNCS)."""

    func: MathFuncName
    args: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Conversion(Expr):
    """`the number in s`, `the numbers in s`, `the whole numbers in s`, `the number of s`, `the digits of n`,
    `the digit of s`, `the text of x` (CONVERSION_OPS)."""

    op: ConversionOp
    operand: Expr


@dataclass(frozen=True, slots=True)
class StringOp(Expr):
    """String forms (`the words of s`, `s split by ","`, `the position of x in s`, …); op/operands in STRING_OPS."""

    op: StringOpName
    operands: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Windows(Expr):
    """`the windows of N in E` (list of N-tuples)."""

    size: Expr
    source: Expr


@dataclass(frozen=True, slots=True)
class Keys(Expr):
    """`the keys of E` (ledger)."""

    operand: Expr


@dataclass(frozen=True, slots=True)
class Values(Expr):
    """`the values of E` (ledger)."""

    operand: Expr


@dataclass(frozen=True, slots=True)
class Total(Expr):
    """`the total of E` (tally: t.total())."""

    operand: Expr


@dataclass(frozen=True, slots=True)
class MostCommon(Expr):
    """`the N most common in E` (tally)."""

    count: Expr
    tally: Expr


# --- expressions: floorplan -------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class GridShows(Expr):
    """`G shows E at P` — condition."""

    grid: Expr
    char: Expr
    place: Expr


@dataclass(frozen=True, slots=True)
class Inside(Expr):
    """`P is inside G` — condition."""

    place: Expr
    grid: Expr


@dataclass(frozen=True, slots=True)
class Neighbors(Expr):
    """`the neighbors of P in G` (eight=False) / `the eight neighbors of P in G` (eight=True)."""

    place: Expr
    grid: Expr
    eight: bool = False


@dataclass(frozen=True, slots=True)
class Corner(Expr):
    """`the top-left|top-right|bottom-left|bottom-right of G` (corner in CORNERS)."""

    corner: CornerName
    grid: Expr


@dataclass(frozen=True, slots=True)
class Height(Expr):
    """`the height of G` (len(grid))."""

    grid: Expr


@dataclass(frozen=True, slots=True)
class Width(Expr):
    """`the width of G` (len(grid[0]))."""

    grid: Expr


@dataclass(frozen=True, slots=True)
class Columns(Expr):
    """`the columns of G` (transpose)."""

    grid: Expr


@dataclass(frozen=True, slots=True)
class PlaceWhere(Expr):
    """`the place where G shows E` (first, row-major)."""

    grid: Expr
    char: Expr


@dataclass(frozen=True, slots=True)
class GridPlaces(Expr):
    """`the places in G [showing E]`."""

    grid: Expr
    char: Expr | None = None


# --- expressions: span, family, roads ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SpanRange(Expr):
    """`the span from A to B`."""

    low: Expr
    high: Expr


@dataclass(frozen=True, slots=True)
class SpanLength(Expr):
    """`the length of S` (hi - lo + 1)."""

    span: Expr


@dataclass(frozen=True, slots=True)
class Overlap(Expr):
    """`the overlap of A and B` (span or nothing)."""

    first: Expr
    second: Expr


@dataclass(frozen=True, slots=True)
class Related(Expr):
    """`A and B are related in F` — condition (family)."""

    first: Expr
    second: Expr
    family: Expr


@dataclass(frozen=True, slots=True)
class Groups(Expr):
    """`the groups of F` (list of sets)."""

    family: Expr


@dataclass(frozen=True, slots=True)
class GroupCount(Expr):
    """`the number of groups in F`."""

    family: Expr


@dataclass(frozen=True, slots=True)
class RoadsFrom(Expr):
    """`the roads from A in R` (neighbors)."""

    place: Expr
    roads: Expr


@dataclass(frozen=True, slots=True)
class RoadLength(Expr):
    """`the length of road from A to B in R`."""

    source: Expr
    dest: Expr
    roads: Expr


@dataclass(frozen=True, slots=True)
class RoadPlaces(Expr):
    """`the places of R`."""

    roads: Expr


@dataclass(frozen=True, slots=True)
class TopoOrder(Expr):
    """`the order of R by dependencies` (Kahn's algorithm)."""

    roads: Expr


# --- expressions: algorithms, search, calls ---------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SmallestWhere(Expr):
    """`the smallest N from LO to HI where COND` (binary search; N is bound in COND)."""

    name: str
    low: Expr
    high: Expr
    cond: Expr


@dataclass(frozen=True, slots=True)
class PolygonArea(Expr):
    """`the area of polygon E` (shoelace)."""

    points: Expr


@dataclass(frozen=True, slots=True)
class PolygonInnerPoints(Expr):
    """`the inner points of polygon E` (Pick's theorem)."""

    points: Expr


@dataclass(frozen=True, slots=True)
class PathOf(Expr):
    """`the path of NAME` (a Search with `Remembering the path.`)."""

    name: str


@dataclass(frozen=True, slots=True)
class Call(Expr):
    """`WORDS PREP ARG, ARG and ARG` — recipe call; `recipe` is the recipe name ("count paths")."""

    recipe: str
    prep: str
    args: tuple[Expr, ...]


# --- tree utilities (generic, no parsing or emitting) -----------------------------------------------

_POSITION_FIELDS = ("line", "sentence")


def children(node: Node) -> Iterator[Node]:
    """Direct child nodes of `node`, in field order."""
    for f in fields(node):
        if f.name not in _POSITION_FIELDS:
            yield from _nodes_in(getattr(node, f.name))


def _nodes_in(value: object) -> Iterator[Node]:
    if isinstance(value, Node):
        yield value
    elif isinstance(value, tuple):
        for item in value:
            yield from _nodes_in(item)


def walk(node: Node) -> Iterator[Node]:
    """`node` and all its descendants, depth first, in field order."""
    yield node
    for child in children(node):
        yield from walk(child)


def without_positions[N: Node](node: N) -> N:
    """Copy of `node` with every line set to 0 and every sentence to "" (for grammar tests that
    compare ASTs of sentences that differ only in articles, narrators or `Then`)."""

    def strip(value: object) -> object:
        if isinstance(value, Node):
            return without_positions(value)
        if isinstance(value, tuple):
            return tuple(strip(item) for item in value)
        return value

    changes = {f.name: strip(getattr(node, f.name)) for f in fields(node) if f.name not in _POSITION_FIELDS}
    return replace(node, line=0, sentence="", **changes)


# --- checker -> emitter contract --------------------------------------------------------------------

SHARED_SCOPE = "shared"


def part_scope(number: int) -> str:
    """Scope id of a part: "part1" / "part2"."""
    return f"part{number}"


def recipe_scope(recipe_name: str) -> str:
    """Scope id of a recipe: "recipe:count paths"."""
    return f"recipe:{recipe_name}"


def search_scope(parent: str, search_name: str) -> str:
    """Scope id of a Search's sub-sentences: "part1/search:heat". Holds the state fields and every name
    bound inside the search body (they live in the nested `NAME_*` functions)."""
    return f"{parent}/search:{search_name}"


def parent_scope(scope: str) -> str | None:
    """Scope whose names `scope` can read: search -> its enclosing scope; part/recipe -> shared; shared -> None."""
    if "/search:" in scope:
        return scope.rsplit("/search:", 1)[0]
    if scope == SHARED_SCOPE:
        return None
    return SHARED_SCOPE


@dataclass(slots=True)
class CheckedProgram:
    """What `checker.check()` returns and `emit.emit()` consumes (not an AST node).

    Scope ids: "shared", "part1", "part2", "recipe:<name>" and "<scope>/search:<NAME>" (see the
    `*_scope` functions). Names are the raw .gb spelling.

    * kinds / python_names: one entry per name *bound* in a scope (assignment, creation, unwrap, loop
      and generator variables, parameters, pattern captures, search fields and the search result name,
      which belongs to the enclosing scope). A name only read from an enclosing scope is not repeated;
      use `kind()` / `py()`, which follow `parent_scope`.
    * python_names values are final Python identifiers (hyphen -> underscore plus the hygiene rule).
    * recipe_python_names: recipe name ("count paths") -> Python function name ("count_paths").
    * recipe_calls: scope id -> every recipe the function for that scope must nest, transitively, in
      emission order (callees before callers; source order inside cycles). Missing key = no recipes.
      The emitter reads the "shared", "part1" and "part2" entries.
    * shared_names: names `parse()` returns, in definition order (raw spelling).
    * warnings: non-fatal problems (e.g. header vs. folder mismatch).
    * helpers_used: None means the emitter works it out itself.
    """

    program: Program
    kinds: dict[tuple[str, str], Kind]
    python_names: dict[tuple[str, str], str]
    recipe_calls: dict[str, list[str]]
    shared_names: list[str]
    recipe_python_names: dict[str, str] = field(default_factory=dict)
    warnings: list[GingerbreadError] = field(default_factory=list)
    helpers_used: set[str] | None = None

    def _lookup[V](self, table: dict[tuple[str, str], V], scope: str, name: str) -> V:
        current: str | None = scope
        while current is not None:
            if (current, name) in table:
                return table[(current, name)]
            current = parent_scope(current)
        raise KeyError(f"{name!r} is not bound in scope {scope!r} or its parents")

    def py(self, scope: str, name: str) -> str:
        """Python identifier for `name` as seen from `scope`."""
        return self._lookup(self.python_names, scope, name)

    def kind(self, scope: str, name: str) -> Kind:
        """Kind of `name` as seen from `scope`."""
        return self._lookup(self.kinds, scope, name)

    def recipe_py(self, recipe_name: str) -> str:
        """Python function name of a recipe."""
        return self.recipe_python_names[recipe_name]

    def recipe(self, recipe_name: str) -> Recipe:
        """The Recipe node with this name."""
        for recipe in self.program.recipes:
            if recipe.name == recipe_name:
                return recipe
        raise KeyError(recipe_name)

    def recipes_for(self, scope: str) -> list[Recipe]:
        """Recipe nodes to nest in the function for `scope`, in emission order."""
        return [self.recipe(name) for name in self.recipe_calls.get(scope, [])]
