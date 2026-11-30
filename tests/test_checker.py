"""Checker tests, built from hand-made ASTs so they do not depend on the parser."""

import pytest
from ast_examples import EXAMPLE1, EXAMPLE1_CHECKED, EXAMPLE2, EXAMPLE2_CHECKED

from gingerbread import ast, helpers
from gingerbread.ast import Kind
from gingerbread.checker import check, python_name
from gingerbread.errors import GingerbreadError

# --- tiny AST builders: every node gets `line=N` (default 1) and a dummy sentence --------------------


def at(line):
    return {"line": line, "sentence": f"<L{line}>"}


def n(name, line=1):
    return ast.Name(name, **at(line))


def i(value, line=1):
    return ast.Int(value, **at(line))


def let(name, value, line=1):
    return ast.Let(name, value, **at(line))


def now(name, value, line=1):
    return ast.Reassign(name, value, **at(line))


def create(kind, name, line=1, items=()):
    return ast.Create(kind, name, items=items, **at(line))


def put(value, target, line=1):
    return ast.Put(value, target, **at(line))


def answer(value, line=1):
    return ast.Answer(value, **at(line))


def for_each(names, iterable, *body, line=1):
    return ast.ForEach(tuple(names), iterable, tuple(body), **at(line))


def if_(cond, then, otherwise=None, line=1):
    other = None if otherwise is None else ast.Otherwise(tuple(otherwise), **at(line))
    return ast.If((ast.IfBranch(cond, tuple(then), **at(line)),), other, **at(line))


def yes(line=1):
    return ast.Bool(True, **at(line))


def unwrap(name="rows", fmt=ast.Format.LINES, line=1):
    return ast.Unwrap(fmt, name, **at(line))


def part(number, *body, line=100):
    return ast.Part(number, tuple(body), **at(line))


def program(shared=(), parts=(), recipes=(), header=None):
    return ast.Program(header, tuple(shared), tuple(recipes), tuple(parts), line=1, sentence="")


def in_part(*body):
    """A program with `rows` unwrapped as lines and `body` as part one (body lines start at 10)."""
    return program([unwrap()], [part(1, *body, line=5)])


def error_of(prog, **kwargs) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        check(prog, **kwargs)
    return info.value


# --- the spec examples --------------------------------------------------------------------------------


def test_example1_checks_to_example1_checked():
    checked = check(EXAMPLE1)
    assert checked.kinds == EXAMPLE1_CHECKED.kinds
    assert checked.python_names == EXAMPLE1_CHECKED.python_names
    assert checked.shared_names == EXAMPLE1_CHECKED.shared_names
    assert checked.recipe_calls == EXAMPLE1_CHECKED.recipe_calls
    assert checked.warnings == []
    assert checked == EXAMPLE1_CHECKED


def test_example1_kinds():
    checked = check(EXAMPLE1)
    assert checked.kind("part1", "beams") is Kind.STOCKING
    assert checked.kind("part2", "timelines") is Kind.TALLY
    assert checked.kind("part1", "rows") is Kind.LIST  # read through the shared scope


def test_example2_checks_to_example2_checked():
    assert check(EXAMPLE2) == EXAMPLE2_CHECKED


# --- errors -------------------------------------------------------------------------------------------


def test_is_now_before_definition():
    err = error_of(in_part(let("a", i(1), 10), now("total", i(3), 11)))
    assert err.line == 11
    assert err.message == "total is not known yet; use 'Let total be …' first"


def test_is_now_on_a_shared_name_rebinds_it_in_the_part():
    checked = check(in_part(now("rows", ast.List((), **at(10)), 10), answer(n("rows"), 11)))
    assert checked.kinds[("part1", "rows")] is Kind.LIST


def test_increase_before_definition():
    err = error_of(in_part(ast.Update("increase", n("count-x", 12), None, **at(12))))
    assert (err.line, err.message) == (12, "count-x is not known yet; use 'Let count-x be …' first")


def test_undefined_name_in_expression():
    err = error_of(in_part(let("a", i(1), 10), let("b", ast.BinOp("add", n("a", 11), n("c", 11), **at(11)), 11)))
    assert err.line == 11
    assert "c" in err.message and "know" in err.message


def test_name_defined_later_is_still_undefined():
    err = error_of(in_part(answer(n("x", 10), 10), let("x", i(1), 11)))
    assert err.line == 10


UNKNOWN_KIND_MESSAGE = 'Tell me what bag is, e.g. "A stocking called bag." or "from bag as a sack"'


@pytest.mark.parametrize(
    "verb",
    [
        lambda: put(i(1), "bag", 11),
        lambda: ast.Take("x", "bag", **at(11)),
        lambda: ast.Remove(i(1), "bag", **at(11)),
        lambda: for_each(["k", "v"], n("bag", 11), line=11),
    ],
    ids=["put", "take", "remove", "for-each-two-names"],
)
def test_kind_dependent_verb_on_unknown_kind(verb):
    err = error_of(in_part(let("bag", ast.StringOp("words", (n("rows"),), **at(10)), 10), verb()))
    assert (err.line, err.message) == (11, UNKNOWN_KIND_MESSAGE)


def test_kind_dependent_verbs_on_known_kinds():
    check(
        in_part(
            let("xs", ast.List((i(1),), **at(10)), 10),
            put(i(2), "xs", 11),
            ast.Remove(i(1), "xs", **at(12)),
            create(Kind.SACK, "s", 13),
            ast.Take("top", "s", **at(14)),
            create(Kind.LEDGER, "l", 15),
            for_each(["k", "v"], n("l"), line=16),
            for_each(["x", "y"], ast.PairedWith(n("xs"), n("xs"), **at(17)), line=17),  # not a name: no kind needed
        )
    )


def test_answer_outside_a_part():
    err = error_of(program([unwrap(), answer(i(1), 2)]))
    assert err.line == 2 and "Part" in err.message


def test_answer_inside_a_recipe_is_an_error():
    recipe = ast.Recipe(("twice",), "of", (ast.Param("x", **at(3)),), False, (answer(n("x", 4), 4),), **at(3))
    assert error_of(program([unwrap()], recipes=[recipe])).line == 4


def test_plus_with_a_direction_suggests_moved():
    plus = ast.BinOp("add", n("p", 11), ast.Direction("north", **at(11)), **at(11))
    err = error_of(in_part(let("p", ast.Tuple((i(0), i(0)), **at(10)), 10), let("q", plus, 11)))
    assert err.line == 11 and "moved" in err.message


def test_stop_outside_a_loop():
    assert error_of(in_part(ast.Stop(**at(10)))).line == 10


def test_statement_after_a_part():
    prog = program([unwrap(line=1), let("late", i(1), 9)], [part(1, answer(i(1), 6), line=5)])
    assert error_of(prog).line == 9


# --- kinds --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fmt", "kind"),
    [
        (ast.Format.LINES, Kind.LIST),
        (ast.Format.BLOCKS, Kind.LIST),
        (ast.Format.NUMBERS, Kind.LIST),
        (ast.Format.NUMBER_LINES, Kind.LIST),
        (ast.Format.FLOORPLAN, Kind.FLOORPLAN),
        (ast.Format.TEXT, Kind.UNKNOWN),
    ],
)
def test_unwrap_kind(fmt, kind):
    assert check(program([unwrap("gifts", fmt)])).kinds[("shared", "gifts")] is kind


def test_kind_rules():
    words = ast.StringOp("words", (n("rows"),), **at(10))
    checked = check(
        in_part(
            let("xs", ast.List((), **at(10)), 10),
            let("s", ast.AsKind(n("xs"), Kind.STOCKING, **at(11)), 11),
            let("alias", n("s"), 12),
            let("w", words, 13),
            let("sections", ast.ReadAsFormat(n("w"), ast.Format.NUMBER_LINES, **at(14)), 14),
            ast.Assign(i(0), "zero", **at(15)),
        )
    )
    kinds = {name: checked.kinds[("part1", name)] for name in ("xs", "s", "alias", "w", "sections", "zero")}
    assert kinds == {
        "xs": Kind.LIST,
        "s": Kind.STOCKING,
        "alias": Kind.STOCKING,
        "w": Kind.UNKNOWN,
        "sections": Kind.LIST,
        "zero": Kind.UNKNOWN,
    }


def test_is_now_copies_the_kind_and_last_write_wins():
    checked = check(
        in_part(
            create(Kind.STOCKING, "beams", 10),
            create(Kind.TALLY, "counts", 11),
            now("beams", n("counts"), 12),
        )
    )
    assert checked.kinds[("part1", "beams")] is Kind.TALLY


def test_disagreeing_branches_give_unknown():
    prog = in_part(
        if_(yes(), [create(Kind.STOCKING, "bag", 10)], [create(Kind.LEDGER, "bag", 11)], line=10),
        put(i(1), "bag", 12),
    )
    err = error_of(prog)
    assert err.line == 12
    assert check(in_part(prog.parts[0].body[0])).kinds[("part1", "bag")] is Kind.UNKNOWN


def test_agreeing_branches_keep_the_kind():
    checked = check(
        in_part(
            if_(yes(), [create(Kind.STOCKING, "bag", 10)], [create(Kind.STOCKING, "bag", 11)], line=10),
            put(i(1), "bag", 12),
        )
    )
    assert checked.kinds[("part1", "bag")] is Kind.STOCKING


def test_branch_without_otherwise_merges_with_before():
    prog = in_part(
        create(Kind.STOCKING, "bag", 10),
        if_(yes(), [let("bag", ast.List((), **at(11)), 11)], line=11),
        put(i(1), "bag", 12),
    )
    assert error_of(prog).line == 12


# --- scopes -------------------------------------------------------------------------------------------


def test_loop_variables_are_bound_in_the_enclosing_scope():
    checked = check(in_part(for_each(["row"], n("rows"), line=10), answer(n("row"), 11)))
    assert ("part1", "row") in checked.kinds
    assert checked.py("part1", "row") == "row"


def test_generator_variables_are_recorded_but_not_visible_afterwards():
    gen = ast.Generator("sum", n("x"), ("x",), n("rows"), **at(10))
    checked = check(in_part(let("total", gen, 10)))
    assert checked.kinds[("part1", "x")] is Kind.UNKNOWN
    assert error_of(in_part(let("total", gen, 10), answer(n("x", 11), 11))).line == 11


def test_parts_see_shared_names_without_repeating_them():
    checked = check(in_part(answer(n("rows"), 10)))
    assert ("part1", "rows") not in checked.kinds
    assert checked.py("part1", "rows") == "rows"


def test_part_names_are_not_visible_in_the_other_part():
    prog = program([unwrap()], [part(1, let("a", i(1), 6), line=5), part(2, answer(n("a", 9), 9), line=8)])
    assert error_of(prog).line == 9


def test_shared_names_in_definition_order():
    prog = program(
        [
            unwrap("gifts", line=2),
            let("zeta", i(1), 3),
            for_each(["line"], n("gifts"), let("alpha", n("line"), 5), line=4),
            create(Kind.STOCKING, "mid", 6),
            let("zeta", i(2), 7),
        ]
    )
    # alpha is bound only inside the loop, so parse() cannot return it
    assert check(prog).shared_names == ["gifts", "zeta", "mid"]


def test_search_scope_and_no_outer_assignment():
    space = n("grid", 10)
    start = (ast.SearchStart((ast.Tuple((i(0, 11), i(0, 11)), **at(11)),), **at(11)),)
    search = ast.Search(space, ast.GoalKind.EVERY_REACHABLE, "seen", starts=start, **at(10))
    checked = check(program([unwrap("grid", ast.Format.FLOORPLAN)], [part(1, search, line=5)]))
    assert checked.kinds[("part1/search:seen", "place")] is Kind.UNKNOWN
    assert checked.kinds[("part1", "seen")] is Kind.LEDGER

    bad = ast.Search(
        space,
        ast.GoalKind.SHORTEST,
        "way",
        starts=(ast.SearchStart((i(0, 11),), **at(11)),),
        next_states=ast.SearchNextStates((now("grid", i(0), 12),), **at(11)),
        **at(10),
    )
    assert error_of(program([unwrap("grid", ast.Format.FLOORPLAN)], [part(1, bad, line=5)])).line == 12


def _recipe(name, params, *body, line):
    words = tuple(name.split())
    return ast.Recipe(words, "of", tuple(ast.Param(p, **at(line)) for p in params), False, tuple(body), **at(line))


def _call(name, *args, line):
    return ast.Call(name, "of", tuple(args), **at(line))


def test_recipes_scopes_and_call_order():
    report = lambda value, line: ast.Report(value, **at(line))  # noqa: E731
    helper = _recipe("inner", ["x"], report(n("x"), 21), line=20)
    outer = _recipe("count paths", ["y"], report(_call("inner", n("y"), line=31), 31), line=30)
    unused = _recipe("unused", ["z"], report(n("rows"), 41), line=40)  # recipes see shared names
    prog = program(
        [unwrap()], [part(1, answer(_call("count paths", i(1), line=6), 6), line=5)], [helper, outer, unused]
    )
    checked = check(prog)
    assert checked.recipe_calls == {"part1": ["inner", "count paths"]}
    assert checked.recipe_python_names == {"inner": "inner", "count paths": "count_paths", "unused": "unused"}
    assert checked.kinds[("recipe:inner", "x")] is Kind.UNKNOWN


def test_recipe_cannot_assign_a_shared_name():
    recipe = _recipe("clobber", ["x"], now("rows", n("x"), 21), line=20)
    assert error_of(program([unwrap()], recipes=[recipe])).line == 21


def test_unknown_recipe():
    assert error_of(in_part(answer(_call("nothing here", line=10), 10))).line == 10


# --- name hygiene -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "py"),
    [
        ("next", "next_"),
        ("sum", "sum_"),
        ("map", "map_"),
        ("len", "len_"),
        ("lines", "lines_"),
        ("next-beams", "next_beams"),
        ("move", "move_"),  # helper
        ("math", "math_"),  # module
        ("blocks", "blocks"),  # the helper is called split_blocks
        ("beams", "beams"),
    ],
)
def test_python_name(name, py):
    assert python_name(name) == py


def test_hygiene_reaches_python_names():
    checked = check(
        in_part(*(let(name, i(0), 10 + k) for k, name in enumerate(["next", "sum", "map", "lines", "next-beams"])))
    )
    assert [checked.py("part1", name) for name in ["next", "sum", "map", "lines", "next-beams"]] == [
        "next_",
        "sum_",
        "map_",
        "lines_",
        "next_beams",
    ]


def test_hygiene_uses_the_helper_registry(monkeypatch):
    monkeypatch.setattr(helpers, "REGISTRY", {"zigzag": object()}, raising=False)
    assert python_name("zigzag") == "zigzag_"
    assert python_name("move") == "move_"  # fallback names still apply


# --- warnings -----------------------------------------------------------------------------------------


def test_header_folder_mismatch_is_a_warning():
    prog = program([unwrap()], header=ast.Header(8, 2025, **at(1)))
    checked = check(prog, "/repo/2025/day07/day07.gb")
    assert len(checked.warnings) == 1
    assert checked.warnings[0].line == 1
    assert "2025/day07" in checked.warnings[0].message


def test_header_matching_folder_or_no_folder_gives_no_warning():
    prog = program([unwrap()], header=ast.Header(7, 2025, **at(1)))
    assert check(prog, "2025/day07/day07.gb").warnings == []
    assert check(prog, "scratch/test.gb").warnings == []
    assert check(prog).warnings == []
