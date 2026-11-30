import copy
import dataclasses
import inspect
import re
import typing

import pytest

import gingerbread.ast as A
from ast_examples import (
    EXAMPLE1,
    EXAMPLE1_CHECKED,
    EXAMPLE1_SOURCE,
    EXAMPLE2,
    EXAMPLE2_CHECKED,
    EXAMPLE2_SOURCE,
)

NODE_CLASSES = [
    cls
    for cls in vars(A).values()
    if inspect.isclass(cls) and issubclass(cls, A.Node) and cls.__module__ == A.__name__
]
BASE_CLASSES = {A.Node, A.Stmt, A.Expr}
CONCRETE_CLASSES = [cls for cls in NODE_CLASSES if cls not in BASE_CLASSES]
EXAMPLES = [(EXAMPLE1, EXAMPLE1_SOURCE), (EXAMPLE2, EXAMPLE2_SOURCE)]


def _mapping_block() -> str:
    """The `#` comment block at the top of ast.py (EBNF production -> class)."""
    source = inspect.getsource(A)
    return "\n".join(line for line in source.splitlines() if line.startswith("#"))


def test_module_has_many_node_classes():
    assert len(CONCRETE_CLASSES) > 100


@pytest.mark.parametrize("cls", NODE_CLASSES, ids=lambda c: c.__name__)
def test_node_is_frozen_slotted_dataclass_with_position(cls):
    assert dataclasses.is_dataclass(cls)
    assert cls.__dataclass_params__.frozen
    assert "__slots__" in cls.__dict__
    by_name = {f.name: f for f in dataclasses.fields(cls)}
    assert by_name["line"].kw_only and by_name["sentence"].kw_only
    assert by_name["line"].type == "int" and by_name["sentence"].type == "str"


@pytest.mark.parametrize("cls", CONCRETE_CLASSES, ids=lambda c: c.__name__)
def test_node_has_sentence_form_docstring_and_mapping_entry(cls):
    doc = cls.__doc__ or ""
    assert doc.strip() and not doc.startswith(f"{cls.__name__}("), "needs a hand-written docstring"
    assert re.search(rf"\b{cls.__name__}\b", _mapping_block()), "missing from the EBNF -> class comment block"


@pytest.mark.parametrize("cls", CONCRETE_CLASSES, ids=lambda c: c.__name__)
def test_children_are_tuples_never_lists(cls):
    for f in dataclasses.fields(cls):
        assert "list[" not in str(f.type) and "dict[" not in str(f.type) and "set[" not in str(f.type), f.name


def test_statements_and_expressions_are_separated():
    for cls in CONCRETE_CLASSES:
        assert not (issubclass(cls, A.Stmt) and issubclass(cls, A.Expr))
    assert issubclass(A.Note, A.Stmt) and issubclass(A.Unwrap, A.Stmt) and issubclass(A.GoTo, A.Stmt)
    assert issubclass(A.Call, A.Expr) and issubclass(A.Matches, A.Expr)


def test_nodes_are_hashable_comparable_and_immutable():
    twin = copy.deepcopy(EXAMPLE1)
    assert twin == EXAMPLE1 and twin is not EXAMPLE1
    assert hash(twin) == hash(EXAMPLE1)
    assert len({EXAMPLE1, twin, EXAMPLE2}) == 2
    assert EXAMPLE1 != EXAMPLE2
    with pytest.raises(dataclasses.FrozenInstanceError):
        EXAMPLE1.header.day = 8  # type: ignore[misc]
    a = A.Name("x", line=1, sentence="Let y be x.")
    assert a == A.Name("x", line=1, sentence="Let y be x.")
    assert a != A.Name("x", line=2, sentence="Let y be x.")


def test_without_positions_ignores_line_and_sentence():
    one = A.Let("y", A.Name("x", line=1, sentence="Let y be x."), line=1, sentence="Let y be x.")
    two = A.Let("y", A.Name("x", line=7, sentence="Then let y be x."), line=7, sentence="Then let y be x.")
    assert one != two
    assert A.without_positions(one) == A.without_positions(two)
    stripped = A.without_positions(EXAMPLE1)
    assert all(n.line == 0 and n.sentence == "" for n in A.walk(stripped))


def test_kind_enum_is_exactly_the_spec_list():
    assert [k.value for k in A.Kind] == (
        "list sack chimney workshop stocking ledger tally floorplan garland family roads span unknown".split()
    )


def test_literal_types_match_op_constants():
    pairs = [
        (A.BinaryOp, A.BINARY_OPS),
        (A.UnaryOpName, A.UNARY_OPS),
        (A.StringOpName, set(A.STRING_OPS)),
        (A.ConversionOp, A.CONVERSION_OPS),
        (A.AggregateFunc, A.AGGREGATE_FUNCS),
        (A.GeneratorAgg, A.GENERATOR_AGGS),
        (A.MathFuncName, set(A.MATH_FUNCS)),
        (A.UpdateOp, A.UPDATE_OPS),
        (A.PutEnd, A.PUT_ENDS),
        (A.TakeEnd, A.TAKE_ENDS),
        (A.TurnWay, A.TURN_WAYS),
        (A.Quantifier, A.QUANTIFIERS),
        (A.CornerName, A.CORNERS),
        (A.DirectionName, A.DIRECTIONS),
    ]
    for alias, constant in pairs:
        assert set(typing.get_args(alias.__value__)) == set(constant), alias


@pytest.mark.parametrize("program, source", EXAMPLES, ids=["example1", "example2"])
def test_example_builds_with_positions_matching_source(program, source):
    lines = source.splitlines()
    nodes = list(A.walk(program))
    assert isinstance(program, A.Program) and program.line == 1 and program.sentence == ""
    for node in nodes[1:]:
        assert node.sentence == lines[node.line - 1].strip(), node
    # Every non-blank source line is some node's sentence (so the emitter can comment every sentence).
    assert {n.line for n in nodes[1:]} == {i for i, text in enumerate(lines, 1) if text.strip()}


@pytest.mark.parametrize("program, source", EXAMPLES, ids=["example1", "example2"])
def test_example_uses_only_documented_ops(program, source):
    for node in A.walk(program):
        match node:
            case A.BinOp(op=op):
                assert op in A.BINARY_OPS
            case A.StringOp(op=op, operands=operands):
                assert len(operands) == len(A.STRING_OPS[op])
            case A.Conversion(op=op):
                assert op in A.CONVERSION_OPS
            case A.Update(op=op):
                assert op in A.UPDATE_OPS
            case A.Turned(way=way):
                assert way in A.TURN_WAYS
            case A.Corner(corner=corner):
                assert corner in A.CORNERS
            case A.Direction(name=name):
                assert name in A.DIRECTIONS
            case A.If(branches=branches):
                assert (node.line, node.sentence) == (branches[0].line, branches[0].sentence)
        for f in dataclasses.fields(node):
            assert not isinstance(getattr(node, f.name), (list, dict, set)), (node, f.name)


def test_example1_shape():
    assert EXAMPLE1.header == A.Header(7, 2025, line=1, sentence="This is the tale of day 7, 2025.")
    assert EXAMPLE1.unwrap == A.Unwrap(
        A.Format.LINES, "rows", line=2, sentence="The elves unwrapped the gifts as lines called rows."
    )
    assert [p.number for p in EXAMPLE1.parts] == [1, 2]
    assert EXAMPLE1.part(2) is EXAMPLE1.parts[1] and EXAMPLE1.part(3) is None
    otherwise = EXAMPLE1.parts[0].body[2].body[1].body[0].otherwise
    assert (otherwise.line, otherwise.sentence) == (15, "Otherwise:")


def test_example2_search_sub_sentences_have_own_positions():
    search = EXAMPLE2.parts[0].body[0]
    assert isinstance(search, A.Search) and search.goal is A.GoalKind.CHEAPEST
    assert [s.line for s in search.starts] == [7, 8]
    assert (search.state.line, search.next_states.line, search.cost.line) == (6, 9, 14)
    assert (search.only_where.line, search.stop_when.line) == (15, 16)
    assert search.guess is None and search.avoiding is None and search.remember_path is None


def test_checked_program_has_required_fields():
    names = {f.name for f in dataclasses.fields(A.CheckedProgram)}
    assert {
        "program",
        "kinds",
        "python_names",
        "recipe_calls",
        "shared_names",
        "warnings",
        "helpers_used",
        "recipe_python_names",
    } <= names
    checked = A.CheckedProgram(program=EXAMPLE1, kinds={}, python_names={}, recipe_calls={}, shared_names=[])
    assert checked.warnings == [] and checked.helpers_used is None and checked.recipe_python_names == {}


def test_scope_ids():
    assert A.SHARED_SCOPE == "shared"
    assert A.part_scope(1) == "part1" and A.part_scope(2) == "part2"
    assert A.recipe_scope("count paths") == "recipe:count paths"
    assert A.search_scope("part1", "heat") == "part1/search:heat"
    assert A.parent_scope("part1/search:heat") == "part1"
    assert A.parent_scope("recipe:count paths/search:heat") == "recipe:count paths"
    assert A.parent_scope("recipe:count paths") == "shared"
    assert A.parent_scope("part2") == "shared"
    assert A.parent_scope("shared") is None


def test_checked_lookups_follow_parent_scopes():
    c = EXAMPLE1_CHECKED
    assert c.py("part1", "next-beams") == "next_beams"
    assert c.py("part2", "rows") == "rows"  # read from shared
    assert c.kind("part2", "timelines") is A.Kind.TALLY
    assert c.kind("part1", "rows") is A.Kind.LIST
    with pytest.raises(KeyError):
        c.py("part2", "next-beams")
    assert c.recipes_for("part1") == []
    assert c.shared_names == ["rows", "start"]

    c2 = EXAMPLE2_CHECKED
    heat = A.search_scope("part1", "heat")
    assert c2.py(heat, "place") == "place"
    assert c2.kind(heat, "city") is A.Kind.FLOORPLAN  # search -> part1 -> shared
    assert c2.py("part1", "heat") == "heat"


def test_checked_recipe_helpers():
    pos = {"line": 3, "sentence": "To count paths from place and goal, remembering:"}
    recipe = A.Recipe(
        ("count", "paths"),
        "from",
        (A.Param("place", **pos), A.Param("goal", A.Kind.UNKNOWN, **pos)),
        True,
        (A.Report(A.Int(1, line=4, sentence="Report 1."), line=4, sentence="Report 1."),),
        **pos,
    )
    program = A.Program(None, (), (recipe,), (), line=1, sentence="")
    checked = A.CheckedProgram(
        program=program,
        kinds={},
        python_names={},
        recipe_calls={"part1": ["count paths"]},
        shared_names=[],
        recipe_python_names={"count paths": "count_paths"},
    )
    assert recipe.name == "count paths"
    assert checked.recipe("count paths") is recipe
    assert checked.recipes_for("part1") == [recipe]
    assert checked.recipes_for("part2") == []
    assert checked.recipe_py("count paths") == "count_paths"


def test_walk_and_children():
    names = [n.name for n in A.walk(EXAMPLE1) if isinstance(n, A.Name)]
    assert names[:2] == ["rows", "start"]
    assert list(A.children(A.Stop(line=1, sentence="Stop."))) == []
