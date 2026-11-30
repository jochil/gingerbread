"""Golden tests for the emitter: tests/cases/NAME.gb -> NAME.expected.py, without parser or checker.

Each case's AST is built by hand below, exactly as the parser will produce it from NAME.gb: every
node's line and sentence come from lexing the .gb file, and a test checks that the AST covers every
sentence of the file. `bind()` stands in for the checker (names, kinds, Python names). Once parser and
checker land, tests/test_golden.py checks the same files end to end.

Every expected file must equal the emitter output (ignoring line 1), run on NAME.input with the
expected output, and compile on Python 3.11.
"""

import builtins
import keyword
import pathlib
import shutil
import subprocess
import sys
from dataclasses import fields, replace

import pytest

from ast_examples import EXAMPLE1, EXAMPLE1_CHECKED
from gingerbread import ast as A
from gingerbread.ast import Format, Kind
from gingerbread.emit import emit
from gingerbread.helpers import REGISTRY
from gingerbread.lexer import lex

CASES = pathlib.Path(__file__).resolve().parent / "cases"

# --- AST builders ---------------------------------------------------------------------------------------

_Z = {"line": 0, "sentence": ""}


def x(cls, *args, **kw):
    """An expression node; its line/sentence are filled in by the statement that holds it."""
    return cls(*args, **kw, **_Z)


def n(name):
    return x(A.Name, name)


def i(value):
    return x(A.Int, value)


def s(value):
    return x(A.Str, value)


def op(name, left, right):
    return x(A.BinOp, name, left, right)


def un(name, operand):
    return x(A.UnaryOp, name, operand)


def tup(*items):
    return x(A.Tuple, items)


def lst(*items):
    return x(A.List, items)


def agg(func, operand, key=None):
    return x(A.Aggregate, func, operand, key)


def sop(name, *operands):
    return x(A.StringOp, name, operands)


IT = x(A.It)


def _place(value, pos):
    """Give every expression node in `value` the line/sentence `pos` (statements keep their own)."""
    if isinstance(value, A.Expr):
        changes = {f.name: _place(getattr(value, f.name), pos) for f in fields(value) if f.name not in _Z}
        return replace(value, **changes, **pos)
    if isinstance(value, tuple):
        return tuple(_place(item, pos) for item in value)
    return value


class Gb:
    """Statement builder for one case: line numbers and sentences come from lexing NAME.gb."""

    def __init__(self, name: str) -> None:
        self.source = (CASES / f"{name}.gb").read_text(encoding="utf-8")
        self.sentences = {sentence.line: sentence for sentence in lex(self.source)}

    def pos(self, line: int) -> dict:
        return {"line": line, "sentence": self.sentences[line].text}

    def __call__(self, line: int, cls, *args, **kw):
        pos = self.pos(line)
        return cls(*_place(args, pos), **{k: _place(v, pos) for k, v in kw.items()}, **pos)

    def note(self, line: int):
        return A.Note(self.sentences[line].note.strip(), **self.pos(line))

    def branch(self, line: int, cond, *body):
        return A.IfBranch(_place(cond, self.pos(line)), body, **self.pos(line))

    def otherwise(self, line: int, *body):
        return A.Otherwise(body, **self.pos(line))

    def if_(self, *branches, otherwise=None):
        return A.If(branches, otherwise, line=branches[0].line, sentence=branches[0].sentence)

    def part(self, line: int, number: int, *body):
        return A.Part(number, body, **self.pos(line))

    def program(self, *shared, parts=(), header=None):
        return A.Program(header=header, shared=shared, recipes=(), parts=parts, line=1, sentence="")


# --- a stand-in for the checker -----------------------------------------------------------------------

_MODULES = {"re", "math", "heapq", "itertools", "functools", "collections", "copy", "os", "sys"}


def py_name(raw: str) -> str:
    """Spec name hygiene: hyphens -> underscores, trailing underscore for Python and helper names."""
    name = raw.replace("-", "_")
    if keyword.iskeyword(name) or name in dir(builtins) or name in _MODULES or name in REGISTRY or name == "lines":
        name += "_"
    return name


def bind(program: A.Program) -> A.CheckedProgram:
    """The CheckedProgram a correct checker produces for the (M1, recipe-free) cases below."""
    kinds: dict = {}
    python_names: dict = {}
    shared: list[str] = []

    def bound(scope: str, name: str, kind: Kind = Kind.UNKNOWN) -> None:
        if (scope, name) in kinds:
            return
        kinds[(scope, name)] = kind
        python_names[(scope, name)] = py_name(name)
        if scope == A.SHARED_SCOPE:
            shared.append(name)

    def visit(scope: str, stmt: A.Stmt) -> None:
        for node in A.walk(stmt):
            if isinstance(node, A.Unwrap):
                kind = {Format.FLOORPLAN: Kind.FLOORPLAN, Format.TEXT: Kind.UNKNOWN}.get(node.format, Kind.LIST)
                bound(scope, node.name, kind)
            elif isinstance(node, A.Let):
                bound(scope, node.name, node.value.kind if isinstance(node.value, A.AsKind) else Kind.UNKNOWN)
            elif isinstance(node, A.Assign):
                bound(scope, node.name)
            elif isinstance(node, A.Create):
                bound(scope, node.name, node.kind)
            elif isinstance(node, A.Unpack):
                for name in node.names:
                    bound(scope, name)
            elif isinstance(node, (A.ForFromTo, A.ForBelow)):
                bound(scope, node.name)
            elif isinstance(node, (A.ForEach, A.Generator, A.CountWhere, A.AnyAll)):
                for name in node.names:
                    bound(scope, name)
                if isinstance(node, A.ForEach) and node.index_name:
                    bound(scope, node.index_name)

    for stmt in program.shared:
        visit(A.SHARED_SCOPE, stmt)
    for part in program.parts:
        for stmt in part.body:
            visit(A.part_scope(part.number), stmt)
    return A.CheckedProgram(program, kinds, python_names, recipe_calls={}, shared_names=shared)


# --- the cases ----------------------------------------------------------------------------------------
























BUILDERS = {
    f.__name__: f
    for f in (
    )
}

# What each expected file prints on NAME.input.
EXPECTED_STDOUT = {
    "example1_2025_day07": "part1: 21\npart2: 40\n",
}


def checked_case(name: str) -> A.CheckedProgram:
    if name == "example1_2025_day07":
        return EXAMPLE1_CHECKED
    return bind(BUILDERS[name](Gb(name)))


ALL_CASES = ["example1_2025_day07", *BUILDERS]


def without_line1(text: str) -> str:
    return text.split("\n", 1)[1]


def run_file(path: pathlib.Path, input_path: pathlib.Path, tmp_path: pathlib.Path) -> str:
    target = tmp_path / path.name.replace(".expected", "")
    shutil.copy(path, target)
    shutil.copy(input_path, tmp_path / "input")
    result = subprocess.run([sys.executable, str(target)], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    return result.stdout


# --- tests ----------------------------------------------------------------------------------------------


def test_example1_ast_is_the_shared_example():
    assert EXAMPLE1_CHECKED.program == EXAMPLE1
    assert (CASES / "example1_2025_day07.gb").read_text() == __import__("ast_examples").EXAMPLE1_SOURCE


@pytest.mark.parametrize("name", ALL_CASES)
def test_golden(name):
    expected = (CASES / f"{name}.expected.py").read_text(encoding="utf-8")
    assert without_line1(emit(checked_case(name), f"{name}.gb")) == without_line1(expected)


@pytest.mark.parametrize("name", ALL_CASES)
def test_golden_runs_on_input(name, tmp_path):
    stdout = run_file(CASES / f"{name}.expected.py", CASES / f"{name}.input", tmp_path)
    assert stdout == EXPECTED_STDOUT[name]


@pytest.mark.parametrize("name", list(BUILDERS))
def test_ast_covers_every_sentence(name):
    """The hand-built AST has one node per sentence of NAME.gb, with the lexer's line and text."""
    g = Gb(name)
    program = BUILDERS[name](g)
    in_ast = {(node.line, node.sentence) for node in A.walk(program) if not isinstance(node, A.Program)}
    in_source = {(sentence.line, sentence.text) for sentence in g.sentences.values()}
    assert in_ast == in_source


def test_emit_is_deterministic():
    for name in ALL_CASES:
        checked = checked_case(name)
        assert emit(checked, "x.gb") == emit(checked, "x.gb")


def test_golden_files_compile_on_python_311():
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not installed")
    files = [str(CASES / f"{name}.expected.py") for name in ALL_CASES]
    result = subprocess.run(
        [uv, "run", "--no-project", "--python", "3.11", "python", "-c",
         "import sys\nfor f in sys.argv[1:]: compile(open(f, encoding='utf-8').read(), f, 'exec')\n"
         "print(sys.version_info[:2])", *files],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "(3, 11)"
