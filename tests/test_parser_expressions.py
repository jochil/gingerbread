"""Expressions, precedence and value forms (spec: Variables and arithmetic, Value forms, Strings)."""

import pytest

import gingerbread.ast as A
from ast_examples import EXAMPLE2
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import lex
from gingerbread.parser import parse

Z = {"line": 0, "sentence": ""}


def expr(text: str) -> A.Expr:
    """The value of `Let x be TEXT.`, positions stripped (parsed in check_unique mode)."""
    program = parse(lex(f"Let x be {text}."), check_unique=True)
    (stmt,) = program.shared
    return A.without_positions(stmt.value)


def error(text: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        parse(lex(f"Let x be {text}."), check_unique=True)
    return info.value


def n(name):
    return A.Name(name, **Z)


def i(value):
    return A.Int(value, **Z)


def s(value):
    return A.Str(value, **Z)


def b(op, left, right):
    return A.BinOp(op, left, right, **Z)


def u(op, operand):
    return A.UnaryOp(op, operand, **Z)


# --- precedence ------------------------------------------------------------------------------------

PRECEDENCE = [
    # level 1: conditional (lowest)
    ("a if c, otherwise b", A.Conditional(n("a"), n("c"), n("b"), **Z)),
    ("a or b if c, otherwise d", A.Conditional(b("or", n("a"), n("b")), n("c"), n("d"), **Z)),
    ("a if c, otherwise b if d, otherwise e",
     A.Conditional(n("a"), n("c"), A.Conditional(n("b"), n("d"), n("e"), **Z), **Z)),
    # level 2/3: or binds looser than and
    ("a or b and c", b("or", n("a"), b("and", n("b"), n("c")))),
    ("a and b or c", b("or", b("and", n("a"), n("b")), n("c"))),
    # level 4: not binds looser than comparisons, tighter than and
    ("not a and b", b("and", u("not", n("a")), n("b"))),
    ("not a is b", u("not", b("eq", n("a"), n("b")))),
    # level 5: comparisons
    ("x is between 1 and 3 and y", b("and", A.Between(n("x"), i(1), i(3), **Z), n("y"))),
    ("a plus 1 is less than b times 2", b("lt", b("add", n("a"), i(1)), b("mul", n("b"), i(2)))),
    # level 6/7: sum and product
    ("a plus b times c", b("add", n("a"), b("mul", n("b"), n("c")))),
    ("a minus b minus c", b("sub", b("sub", n("a"), n("b")), n("c"))),
    ("a times b modulo c", b("mod", b("mul", n("a"), n("b")), n("c"))),
    # level 8: power, right-associative, above product
    ("a times b to the power of c", b("mul", n("a"), b("pow", n("b"), n("c")))),
    ("a ** b ** c", b("pow", n("a"), b("pow", n("b"), n("c")))),
    # level 9: unary binds tighter than power
    ("negative a ** 2", b("pow", u("neg", n("a")), i(2))),
    ("- a plus b", b("add", u("neg", n("a")), n("b"))),
    # level 10: postfix binds tightest
    ("xs at 0 plus 1", b("add", A.Index(n("xs"), i(0), **Z), i(1))),
    ("negative xs at 0", u("neg", A.Index(n("xs"), i(0), **Z))),
    ("(a plus b) times c", b("mul", b("add", n("a"), n("b")), n("c"))),
    # value forms: operand at postfix level
    ("the sum of xs plus 1", b("add", A.Aggregate("sum", n("xs"), **Z), i(1))),
    ("the size of xs at 0", A.Size(A.Index(n("xs"), i(0), **Z), **Z)),
]


@pytest.mark.parametrize(("text", "expected"), PRECEDENCE, ids=[t for t, _ in PRECEDENCE])
def test_precedence(text, expected):
    assert expr(text) == expected


# --- operators: word and symbol forms ----------------------------------------------------------------

OPERATORS = [
    ("a plus b", "add"), ("a + b", "add"), ("a minus b", "sub"), ("a - b", "sub"),
    ("a times b", "mul"), ("a * b", "mul"), ("a divided by b", "floordiv"), ("a / b", "floordiv"),
    ("a divided exactly by b", "truediv"), ("a modulo b", "mod"), ("a % b", "mod"),
    ("a to the power of b", "pow"), ("a ** b", "pow"),
    ("a is b", "eq"), ("a == b", "eq"), ("a is not b", "ne"), ("a != b", "ne"),
    ("a is less than b", "lt"), ("a < b", "lt"), ("a is more than b", "gt"), ("a is greater than b", "gt"),
    ("a > b", "gt"), ("a is at least b", "ge"), ("a >= b", "ge"), ("a is at most b", "le"), ("a <= b", "le"),
    ("a is in b", "in"), ("a is not in b", "not_in"), ("a is within b", "within"),
    ("a and b", "and"), ("a or b", "or"),
    ("a shared with b", "intersect"), ("a joined with b", "union"), ("a without b", "difference"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "op"), OPERATORS, ids=[t for t, _ in OPERATORS])
def test_binary_operators(text, op):
    assert expr(text) == b(op, n("a"), n("b"))


def test_minus_seven_divided_by_two_is_floordiv():
    assert expr("-7 divided by 2") == b("floordiv", i(-7), i(2))


def test_unary_and_emptiness():
    assert expr("negative x") == u("neg", n("x"))
    assert expr("-x") == u("neg", n("x"))
    assert expr("not x") == u("not", n("x"))
    assert expr("xs is empty") == u("empty", n("xs"))
    assert expr("xs is not empty") == u("not_empty", n("xs"))


def test_a_and_b_are_names():
    assert expr("a plus b") == b("add", n("a"), n("b"))
    assert expr("a") == n("a")
    assert expr("an times i") == b("mul", n("an"), n("i"))


def test_hyphen_inside_a_word_is_a_name_and_spaced_minus_is_subtraction():
    assert expr("a-b") == n("a-b")
    assert expr("a - b") == b("sub", n("a"), n("b"))
    assert expr("next-beams minus 1") == b("sub", n("next-beams"), i(1))


def test_glued_negative_number_is_an_error_suggesting_spaces():
    err = error("x -1")
    assert err.line == 1
    assert "x - 1" in err.message
    assert str(err).startswith("line 1: ")
    assert err.suggestions == []


# --- atoms and literals ----------------------------------------------------------------------------


def test_literals():
    assert expr("42") == i(42)
    assert expr("-3") == i(-3)
    assert expr("1_000_000") == i(1_000_000)
    assert expr("twelve") == i(12)
    assert expr('"a \\"b\\""') == s('a "b"')
    assert expr("yes") == A.Bool(True, **Z)
    assert expr("nice") == A.Bool(True, **Z)
    assert expr("no") == A.Bool(False, **Z)
    assert expr("naughty") == A.Bool(False, **Z)
    assert expr("nothing") == A.Nothing(**Z)
    assert expr("it") == A.It(**Z)
    assert expr("north-east") == A.Direction("north-east", **Z)


def test_tuples_lists_and_parentheses():
    assert expr("(a, b, 1)") == A.Tuple((n("a"), n("b"), i(1)), **Z)
    assert expr("(a,)") == A.Tuple((n("a"),), **Z)
    assert expr("()") == A.Tuple((), **Z)
    assert expr("[a, b]") == A.List((n("a"), n("b")), **Z)
    assert expr("[]") == A.List((), **Z)
    assert expr("(a)") == n("a")
    assert expr("[a if c, otherwise b, 2]") == A.List((A.Conditional(n("a"), n("c"), n("b"), **Z), i(2)), **Z)


# --- postfix forms -----------------------------------------------------------------------------------

POSTFIX = [
    ("xs at i", A.Index(n("xs"), n("i"), **Z)),
    ("grid at p at q", A.Index(A.Index(n("grid"), n("p"), **Z), n("q"), **Z)),
    ("xs at -1", A.Index(n("xs"), i(-1), **Z)),
    ("p moved north", A.Moved(n("p"), A.Direction("north", **Z), **Z)),
    ("p moved d by 3", A.Moved(n("p"), n("d"), i(3), **Z)),
    ("d turned left", A.Turned(n("d"), "left", **Z)),
    ("d turned around", A.Turned(n("d"), "around", **Z)),
    ("xs sorted", A.Sorted(n("xs"), **Z)),
    ("xs sorted descending", A.Sorted(n("xs"), None, True, **Z)),
    ("xs sorted by it at 1 descending", A.Sorted(n("xs"), A.Index(A.It(**Z), i(1), **Z), True, **Z)),
    ("xs reversed", A.Reversed(n("xs"), **Z)),
    ("grid flipped", A.Flipped(n("grid"), **Z)),
    ("spans merged", A.Merged(n("spans"), **Z)),
    ("xs paired with ys", A.PairedWith(n("xs"), n("ys"), **Z)),
    ("xs without item 2", A.WithoutItem(n("xs"), i(2), **Z)),
    ("block read as number lines", A.ReadAsFormat(n("block"), A.Format.NUMBER_LINES, **Z)),
    ("block read as a floorplan", A.ReadAsFormat(n("block"), A.Format.FLOORPLAN, **Z)),
    ("xs as a stocking", A.AsKind(n("xs"), A.Kind.STOCKING, **Z)),
    ("xs as tally", A.AsKind(n("xs"), A.Kind.TALLY, **Z)),
    ("s split by \",\"", A.StringOp("split", (n("s"), s(",")), **Z)),
    ("xs joined by \"-\"", A.StringOp("join", (n("xs"), s("-")), **Z)),
    ("s with \"a\" replaced by \"b\"", A.StringOp("replace", (n("s"), s("a"), s("b")), **Z)),
    ("s trimmed", A.StringOp("trim", (n("s"),), **Z)),
    ("xs sorted reversed at 0", A.Index(A.Reversed(A.Sorted(n("xs"), **Z), **Z), i(0), **Z)),
]


@pytest.mark.parametrize(("text", "expected"), POSTFIX, ids=[t for t, _ in POSTFIX])
def test_postfix_forms(text, expected):
    assert expr(text) == expected


COMPARISON_FORMS = [
    ("s starts with \"x\"", A.StringOp("starts_with", (n("s"), s("x")), **Z)),
    ("s ends with \"x\"", A.StringOp("ends_with", (n("s"), s("x")), **Z)),
    ("s contains \"x\"", A.StringOp("contains", (n("s"), s("x")), **Z)),
    ("p is inside grid", A.Inside(n("p"), n("grid"), **Z)),
    ("grid shows \"#\" at p", A.GridShows(n("grid"), s("#"), n("p"), **Z)),
    ("s matches \"{a}-{b}\"", A.Matches(n("s"), "{a}-{b}", ("a", "b"), **Z)),
    ("x is nothing", b("eq", n("x"), A.Nothing(**Z))),
]


@pytest.mark.parametrize(("text", "expected"), COMPARISON_FORMS, ids=[t for t, _ in COMPARISON_FORMS])
def test_comparison_level_forms(text, expected):
    assert expr(text) == expected


# --- value forms -------------------------------------------------------------------------------------

VALUE_FORMS = [
    ("the sum of xs", A.Aggregate("sum", n("xs"), **Z)),
    ("the product of xs", A.Aggregate("product", n("xs"), **Z)),
    ("the least of xs", A.Aggregate("least", n("xs"), **Z)),
    ("the greatest of xs by it at 1",
     A.Aggregate("greatest", n("xs"), A.Index(A.It(**Z), i(1), **Z), **Z)),
    ("the size of xs", A.Size(n("xs"), **Z)),
    ("the first of xs", A.First(n("xs"), **Z)),
    ("the first 3 of xs", A.First(n("xs"), i(3), **Z)),
    ("the last of xs", A.Last(n("xs"), **Z)),
    ("the last n of xs", A.Last(n("xs"), n("n"), **Z)),
    ("the rest of xs", A.Rest(n("xs"), **Z)),
    ("the top of s", A.Top(n("s"), **Z)),
    ("items 1 to j minus 1 of xs", A.Items(n("xs"), i(1), b("sub", n("j"), i(1)), **Z)),
    ("the total of t", A.Total(n("t"), **Z)),
    ("the keys of l", A.Keys(n("l"), **Z)),
    ("the values of l", A.Values(n("l"), **Z)),
    ("the 3 most common in t", A.MostCommon(i(3), n("t"), **Z)),
    ("the words of s", A.StringOp("words", (n("s"),), **Z)),
    ("the characters of s", A.StringOp("characters", (n("s"),), **Z)),
    ("the digits of x", A.Conversion("digits", n("x"), **Z)),
    ("the digit of c", A.Conversion("digit", n("c"), **Z)),
    ("the number in s", A.Conversion("number_in", n("s"), **Z)),
    ("the numbers in s", A.Conversion("numbers_in", n("s"), **Z)),
    ("the text of x", A.Conversion("text", n("x"), **Z)),
    ("the absolute of x", A.MathFunc("absolute", (n("x"),), **Z)),
    ("the sign of x", A.MathFunc("sign", (n("x"),), **Z)),
    ("the square root of x", A.MathFunc("sqrt", (n("x"),), **Z)),
    ("the gcd of a and b", A.MathFunc("gcd", (n("a"), n("b")), **Z)),
    ("the lcm of xs", A.MathFunc("lcm", (n("xs"),), **Z)),
    ("the distance from p to q", A.MathFunc("distance", (n("p"), n("q")), **Z)),
    ("the position of \"S\" in s", A.StringOp("position", (s("S"), n("s")), **Z)),
    ("how many \"#\" in row", A.HowMany(s("#"), n("row"), **Z)),
    ("the count of x in xs where x is 0",
     A.CountWhere(("x",), n("xs"), b("eq", n("x"), i(0)), **Z)),
    ("any x in xs where x is 0", A.AnyAll("any", ("x",), n("xs"), b("eq", n("x"), i(0)), **Z)),
    ("every k and v in l where v is 0",
     A.AnyAll("every", ("k", "v"), n("l"), b("eq", n("v"), i(0)), **Z)),
    ("the windows of 3 in xs", A.Windows(i(3), n("xs"), **Z)),
    ("a copy of xs", A.Copy(n("xs"), **Z)),
    ("a deep copy of xs", A.Copy(n("xs"), True, **Z)),
    ("the top-left of grid", A.Corner("top-left", n("grid"), **Z)),
    ("the four directions", A.Directions(False, **Z)),
    ("every direction", A.Directions(True, **Z)),
    ("the neighbors of p in grid", A.Neighbors(n("p"), n("grid"), **Z)),
    ("the eight neighbors of p in grid", A.Neighbors(n("p"), n("grid"), True, **Z)),
    ("the height of grid", A.Height(n("grid"), **Z)),
    ("the place where grid shows \"S\"", A.PlaceWhere(n("grid"), s("S"), **Z)),
    ("the places in grid showing \"#\"", A.GridPlaces(n("grid"), s("#"), **Z)),
    ("the span from 1 to 3", A.SpanRange(i(1), i(3), **Z)),
    ("every match of \"mul({a},{b})\" in s", A.EveryMatch("mul({a},{b})", n("s"), ("a", "b"), **Z)),
]


@pytest.mark.parametrize(("text", "expected"), VALUE_FORMS, ids=[t for t, _ in VALUE_FORMS])
def test_value_forms(text, expected):
    assert expr(text) == expected


def test_value_form_operand_is_postfix_level():
    assert expr("the first of rows at 0") == A.First(A.Index(n("rows"), i(0), **Z), **Z)
    assert expr("the size of xs sorted") == A.Size(A.Sorted(n("xs"), **Z), **Z)
    assert expr("the size of xs plus the size of ys") == b("add", A.Size(n("xs"), **Z), A.Size(n("ys"), **Z))


# --- generators ----------------------------------------------------------------------------------


def test_generator_fixed_shape():
    assert expr("the sum of x times 2 for each x in xs where x is at least 3") == A.Generator(
        "sum", b("mul", n("x"), i(2)), ("x",), n("xs"), b("ge", n("x"), i(3)), **Z
    )
    for agg in ("sum", "product", "least", "greatest", "list", "set"):
        assert expr(f"the {agg} of x for each x in xs") == A.Generator(agg, n("x"), ("x",), n("xs"), **Z)
    assert expr("the list of a plus b for each a and b in pairs") == A.Generator(
        "list", b("add", n("a"), n("b")), ("a", "b"), n("pairs"), **Z
    )


def test_generator_ends_its_iterable_before_a_comparison():
    assert expr("the sum of x for each x in xs is 3") == b(
        "eq", A.Generator("sum", n("x"), ("x",), n("xs"), **Z), i(3)
    )


def test_parenthesized_generator_is_a_list_generator():
    assert expr("(x plus 1 for each x in xs)") == A.Generator("list", b("add", n("x"), i(1)), ("x",), n("xs"), **Z)
    assert expr("the size of (x for each x in xs where x)") == A.Size(
        A.Generator("list", n("x"), ("x",), n("xs"), n("x"), **Z), **Z
    )


def test_bare_generator_outside_the_shape_is_an_error():
    err = error("x plus 1 for each x in xs")
    assert "parentheses" in err.message
    err = error("the size of x for each x in xs")
    assert "parentheses" in err.message


def test_list_of_without_for_each_is_an_error():
    assert "for each" in error("the list of xs").message


# --- Example 2 (M3) expressions --------------------------------------------------------------------


def test_example2_expressions():
    search = EXAMPLE2.parts[0].body[0]
    for_each, if_stmt = search.next_states.body
    assert expr("(heading turned left, heading turned right)") == A.without_positions(for_each.iterable)
    assert expr("place moved turn") == A.without_positions(for_each.body[0].values[0])
    assert expr("run is less than 3") == A.without_positions(if_stmt.branches[0].cond)
    assert expr("run plus 1") == A.without_positions(if_stmt.branches[0].body[0].values[2])
    assert expr("the digit of city at place") == A.without_positions(search.cost.value)
    assert expr("place is inside city") == A.without_positions(search.only_where.cond)
    assert expr("place is the bottom-right of city") == A.without_positions(search.stop_when.cond)
    assert expr("the top-left of city") == A.without_positions(search.starts[0].values[0])


# --- errors -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("3 plus", "expected a value"),
        ("let", "reserved"),
        ("(a, b", "expected ')'"),
        ("a if b", "otherwise"),
        ("x is between 1", "and"),
        ("d turned up", "left"),
    ],
)
def test_expression_errors_name_the_problem(text, fragment):
    err = error(text)
    assert err.line == 1
    assert fragment in err.message
