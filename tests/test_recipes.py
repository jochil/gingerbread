"""Recipes: definitions, calls, nested emission, `remembering` and `freeze`.

Everything here goes through the real pipeline (`cli.transpile`: lexer, parser, checker, emitter).
Golden cases tests/cases/m2_recipe_NAME.gb -> m2_recipe_NAME.expected.py must match exactly (apart
from line 1), run on m2_recipe_NAME.input and compile on Python 3.11.
"""

import pathlib
import shutil
import subprocess
import sys
import time
from collections import deque

import pytest

from gingerbread import ast as A
from gingerbread import checker, cli, lexer, parser
from gingerbread.errors import GingerbreadError
from gingerbread.helpers import REGISTRY

CASES = pathlib.Path(__file__).resolve().parent / "cases"

GOLDEN = {
    "m2_recipe_reports": "first report safe: True\npart1: 2\nsafe reports: 4\npart2: 4\n",  # 2024 day 2 example
    "m2_recipe_stones": "part1: 55312\npart2: 65601038650482\n",  # 2024 day 11 example, 75 blinks in part 2
    "m2_recipe_grid": "part1: 4\npart2: 1\n",
}

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def transpile(source: str) -> str:
    return cli.transpile(source, "day01.gb")


def check(source: str) -> A.CheckedProgram:
    return checker.check(parser.parse(lexer.lex(source)))


def error_of(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        transpile(source)
    return info.value


def run(python: str, tmp_path, stdin: str = "", timeout: float = 10) -> tuple[str, float]:
    """Run a generated file on `stdin` as its input file; returns stdout and the run time in seconds."""
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, str(tmp_path / "day.py")], capture_output=True, text=True, cwd=tmp_path, timeout=timeout
    )
    elapsed = time.perf_counter() - start
    assert result.returncode == 0, result.stderr
    return result.stdout, elapsed


def function(python: str, name: str) -> str:
    """The text of the top-level function `name` in a generated file."""
    start = python.index(f"\ndef {name}(")
    end = python.find("\n\n\n", start)
    return python[start + 1 : end]


# --- golden cases ------------------------------------------------------------------------------------


def without_line1(text: str) -> str:
    return text.split("\n", 1)[1]


@pytest.mark.parametrize("name", list(GOLDEN))
def test_golden_end_to_end(name):
    source = (CASES / f"{name}.gb").read_text(encoding="utf-8")
    expected = (CASES / f"{name}.expected.py").read_text(encoding="utf-8")
    assert without_line1(cli.transpile(source, f"{name}.gb")) == without_line1(expected)


@pytest.mark.parametrize("name", list(GOLDEN))
def test_golden_runs_on_input(name, tmp_path):
    shutil.copy(CASES / f"{name}.expected.py", tmp_path / "day.py")
    shutil.copy(CASES / f"{name}.input", tmp_path / "input")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    assert result.stdout == GOLDEN[name]


def test_golden_files_compile_on_python_311():
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not installed")
    files = [str(CASES / f"{name}.expected.py") for name in GOLDEN]
    result = subprocess.run(
        [uv, "run", "--no-project", "--python", "3.11", "python", "-c",
         "import sys\nfor f in sys.argv[1:]: compile(open(f, encoding='utf-8').read(), f, 'exec')\n"
         "print(sys.version_info[:2])", *files],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "(3, 11)"


# --- issue criteria ------------------------------------------------------------------------------------


def test_call_before_definition(tmp_path):
    python = transpile(
        HEADER
        + "Part one:\n"
        "    Santa receives a star for double of the size of rows.\n"
        "To double of x:\n"
        "    Report x times 2.\n"
    )
    assert "return double(len(rows))" in python
    assert run(python, tmp_path, "a\nb\nc\n")[0] == "part1: 6\npart2: None\n"


GRAPH = (
    "The elves unwrapped the gifts as number lines called rows.\n"
    "A ledger called graph.\n"
    "For each row in rows:\n"
    "    Graph at the first of row is now the rest of row.\n"
    "Let goal be the size of rows.\n"
    "\n"
    "To count paths from place, remembering:\n"
    "    If place is goal:\n"
    "        Report 1.\n"
    "    Report the sum of count paths from next for each next in graph at place.\n"
    "\n"
    "Part one:\n"
    "    Santa receives a star for count paths from 0.\n"
)


def dag(nodes: int) -> str:
    """Node i leads to i+1 and i+2; the last node is the goal. Paths from 0: a Fibonacci number."""
    return "".join(f"{i} {' '.join(str(j) for j in (i + 1, i + 2) if j <= nodes)}\n" for i in range(nodes))


def test_recipe_reads_shared_names(tmp_path):
    """`graph` and `goal` come from the shared setup; the recipe reads them inside each part."""
    python = transpile(GRAPH)
    part1 = function(python, "part1")
    assert part1.startswith("def part1(lines):\n    rows, graph, goal = parse(lines)\n    # [L7] To count paths")
    assert "if place == goal:" in part1 and "for next_ in graph[place]" in part1
    assert run(python, tmp_path, dag(5))[0] == "part1: 8\npart2: None\n"


def test_remembering_dag_path_count_is_fast(tmp_path):
    """Fibonacci-many paths: without the cache this would take longer than the universe is old."""
    stdout, elapsed = run(transpile(GRAPH), tmp_path, dag(200))
    fib = [0, 1]
    while len(fib) < 202:
        fib.append(fib[-1] + fib[-2])
    assert stdout == f"part1: {fib[201]}\npart2: None\n"
    assert elapsed < 2


def test_remembering_stone_counting_is_fast(tmp_path):
    """2024 day 11: 75 blinks on the example, which needs the cache."""
    python = transpile((CASES / "m2_recipe_stones.gb").read_text(encoding="utf-8"))
    stdout, elapsed = run(python, tmp_path, "125 17\n")
    assert stdout == "part1: 55312\npart2: 65601038650482\n"
    assert elapsed < 2


def test_remembering_recipe_with_a_grid_argument(tmp_path):
    """A list of lists cannot be a cache key: the call site freezes it, the recipe gets tuples."""
    python = transpile(
        "The elves unwrapped the gifts as number lines called grid.\n"
        "To corner sum with g and i, remembering:\n"
        "    Report g at i at 0 plus g at i at 1.\n"
        "Part one:\n"
        "    Santa receives a star for the sum of corner sum with grid and k for each k in (0, 1).\n"
        "Part two:\n"
        "    Santa receives a star for corner sum with grid and 1.\n"
    )
    assert "corner_sum(freeze(grid), freeze(k))" in python  # a generator variable may be anything
    assert "return corner_sum(freeze(grid), 1)" in python
    assert run(python, tmp_path, "1 2\n3 4\n")[0] == "part1: 10\npart2: 7\n"


def test_safe_of_levels_and_done_is_a_call_and_a_condition():
    source = (
        "The elves unwrapped the gifts as number lines called reports.\n"
        "To safe of levels:\n"
        "    Report the size of levels is less than 3.\n"
        "Part one:\n"
        "    Let done be yes.\n"
        "    Let levels be the first of reports.\n"
        "    If safe of levels and done:\n"
        "        Santa receives a star for 1.\n"
    )
    cond = parser.parse(lexer.lex(source)).parts[0].body[2].branches[0].cond
    assert isinstance(cond, A.BinOp) and cond.op == "and"
    assert isinstance(cond.left, A.Call) and cond.left.recipe == "safe"
    assert [type(arg) for arg in cond.left.args] == [A.Name]
    assert cond.right == A.Name("done", line=7, sentence="If safe of levels and done:")
    assert "    if safe(levels) and done:\n" in transpile(source)


def test_assigning_a_shared_name_inside_a_recipe_is_an_error():
    error = error_of(HEADER + "Let best be 0.\nTo improve with x:\n    Best is now x.\n    Report x.\n")
    assert error.line == 4
    assert "best" in error.message and "pass it in instead" in error.message


@pytest.mark.parametrize(
    "sentence",
    ["Let best be x.", "For every best below x:", "Increase best.", "Take best from x."],
)
def test_any_binding_of_a_shared_name_inside_a_recipe_is_an_error(sentence):
    body = f"    {sentence}\n" + ("        Report x.\n" if sentence.endswith(":") else "")
    error = error_of(HEADER + "Let best be 0.\nTo improve with x as a sack:\n" + body)
    assert error.line == 4 and "pass it in instead" in error.message


# --- nested emission ---------------------------------------------------------------------------------


def test_recipes_are_nested_where_needed_in_dependency_order():
    python = transpile(
        HEADER + "Let base be 1.\n"
        "To outer of x:\n"
        "    Report inner of x plus 1.\n"
        "To unused of x:\n"
        "    Report x.\n"
        "To inner of x, remembering:\n"
        "    Report x plus base.\n"
        "Part one:\n"
        "    Santa receives a star for outer of 1.\n"
        "Part two:\n"
        "    Santa receives a star for inner of 2.\n"
    )
    assert "unused" not in python
    assert "def outer" not in function(python, "parse") and "def inner" not in function(python, "parse")
    assert function(python, "part1") == (
        "def part1(lines):\n"
        "    rows, base = parse(lines)\n"
        "    # [L7] To inner of x, remembering:\n"
        "    @functools.cache\n"
        "    def inner(x):\n"
        "        # [L8] Report x plus base.\n"
        "        return x + base\n"
        "\n"
        "    # [L3] To outer of x:\n"
        "    def outer(x):\n"
        "        # [L4] Report inner of x plus 1.\n"
        "        return inner(freeze(x + 1))\n"  # x may be anything in a non-remembering recipe
        "\n"
        "    # [L10] Santa receives a star for outer of 1.\n"
        "    return outer(1)"
    )
    assert "    def inner(x):" in function(python, "part2") and "def outer" not in function(python, "part2")
    assert "import functools\n" in python


def test_recipe_called_in_shared_setup_goes_to_the_top_of_parse(tmp_path):
    python = transpile(
        HEADER + "Let n be double of the size of rows.\nTo double of x:\n    Report x times 2.\nPart one:\n"
        "    Santa receives a star for n.\n"
    )
    assert function(python, "parse") == (
        "def parse(lines):\n"
        "    # [L3] To double of x:\n"
        "    def double(x):\n"
        "        # [L4] Report x times 2.\n"
        "        return x * 2\n"
        "\n"
        "    # [L1] The elves unwrapped the gifts as lines called rows.\n"
        '    rows = [line.rstrip("\\n") for line in lines]\n'
        "    # [L2] Let n be double of the size of rows.\n"
        "    n = double(len(rows))\n"
        "    return rows, n"
    )
    assert "def double" not in function(python, "part1")
    assert run(python, tmp_path, "a\nb\n")[0] == "part1: 4\npart2: None\n"


def test_part_without_shared_names_nests_at_the_top():
    python = transpile("Part one:\n    Santa receives a star for unit of 0.\nTo unit of x:\n    Report 1.\n")
    assert function(python, "part1").startswith("def part1(lines):\n    # [L3] To unit of x:\n    def unit(x):\n")


def test_call_statement_and_bare_report(tmp_path):
    python = transpile(
        HEADER + "Part one:\n    Greet with 3.\n    Santa receives a star for 1.\n"
        "To greet with x:\n    The elves whisper x.\n    Report.\n"
    )
    assert "        return None\n" in python
    assert "    # [L3] Greet with 3.\n    greet(3)\n" in python
    assert run(python, tmp_path, "a\n")[0] == "3\npart1: 1\npart2: None\n"


def test_recursive_recipe_and_hygiene(tmp_path):
    """A recipe called `sum` and a parameter called `max` get the trailing underscore.

    (`To sum of max:` is now rejected because it would hide the value form `sum of`; `sum with` is fine.)
    """
    python = transpile(
        HEADER + "Part one:\n    Santa receives a star for sum with 4.\n"
        "To sum with max:\n    If max is 0:\n        Report 0.\n    Report max plus sum with max minus 1.\n"
    )
    assert "    def sum_(max_):\n" in python and "return max_ + sum_(max_ - 1)" in python
    assert run(python, tmp_path, "a\n")[0] == "part1: 10\npart2: None\n"


def test_parameter_kind_annotation_drives_kind_dependent_verbs(tmp_path):
    python = transpile(
        HEADER + "Part one:\n    A sack called s holds 1, 2.\n    Santa receives a star for drained of s.\n"
        "To drained of pile as a sack:\n    Take item from pile.\n    Report item.\n"
    )
    assert "item = pile.pop()" in python
    assert run(python, tmp_path, "a\n")[0] == "part1: 2\npart2: None\n"


def test_each_part_gets_a_fresh_cache(tmp_path):
    """The cache lives in the nested def, so part 2 does not see values part 1 remembered."""
    python = transpile(
        HEADER + "Part one:\n    Santa receives a star for measured of rows.\n"
        "Part two:\n    Santa receives a star for measured of rows.\n"
        "To measured of xs, remembering:\n    The elves whisper \"computing\".\n    Report the size of xs.\n"
    )
    assert run(python, tmp_path, "a\nb\n")[0] == "computing\npart1: 2\ncomputing\npart2: 2\n"


# --- freeze --------------------------------------------------------------------------------------------


def freeze_function():
    namespace = {"deque": deque}
    exec(REGISTRY["freeze"].source, namespace)
    return namespace["freeze"]


def test_freeze_helper():
    freeze = freeze_function()
    assert freeze([[1, 2], [3, 4]]) == ((1, 2), (3, 4))
    assert freeze({1, 2}) == frozenset({1, 2})
    assert freeze({"a": [1], "b": {2}}) == frozenset({("a", (1,)), ("b", frozenset({2}))})
    assert freeze(deque([1, [2]])) == (1, (2,))
    assert freeze(((1, [2]), "x")) == ((1, (2,)), "x")
    for value in (3, "abc", True, None, (1, 2)):
        assert freeze(value) == value
    hash(freeze([{1: [{2}]}]))


def test_freeze_needs_its_import():
    assert REGISTRY["freeze"].imports == ["from collections import deque"]


@pytest.mark.parametrize(
    ("argument", "frozen"),
    [
        ("3", False),
        ('"abc"', False),
        ("yes", False),
        ("(1, 2)", False),
        ("the size of rows", False),
        ("the number in the first of rows", False),
        ("n plus 1", False),  # n is only ever bound to ints
        ("(n, n times 2)", False),
        ("x", False),  # a parameter of this remembering recipe: already frozen by every caller
        ("rows", True),
        ("the first of rows", True),
        ("(rows, 1)", True),
        ("words", True),
        ("x plus words", True),
    ],
)
def test_which_arguments_are_frozen(argument, frozen):
    emitted = transpile(
        HEADER + "Let n be 1.\nIncrease n by 2.\nLet words be the words of \"a b\".\n"
        "Part one:\n"
        "    Santa receives a star for f of 1 and 2.\n"
        "To f of x and y, remembering:\n"
        "    If x is 1:\n"
        "        Report 0.\n"
        f"    Report f of 1 and {argument}.\n"
    )
    call = next(line.strip() for line in emitted.splitlines() if line.strip().startswith("return f(1, "))
    assert call.startswith("return f(1, freeze(") is frozen, call


def test_parameter_bound_by_a_loop_is_frozen():
    python = transpile(
        HEADER + "Part one:\n    Santa receives a star for f of 3.\n"
        "To f of x, remembering:\n    For each x in rows:\n        Report f of x.\n    Report 0.\n"
    )
    assert "return f(freeze(x))" in python


def test_non_remembering_recipe_never_freezes():
    python = transpile(HEADER + "Part one:\n    Santa receives a star for f of rows.\nTo f of x:\n    Report x.\n")
    assert "freeze" not in python


# --- checker errors ------------------------------------------------------------------------------------


def test_report_outside_a_recipe_is_an_error():
    error = error_of(HEADER + "Part one:\n    Report 1.\n")
    assert error.line == 3 and "recipe" in error.message


def test_answer_inside_a_recipe_is_an_error():
    error = error_of(HEADER + "Part one:\n    Santa receives a star for f of 1.\nTo f of x:\n"
                     "    Santa receives a star for x.\n")  # fmt: skip
    assert error.line == 5


def test_wrong_number_of_arguments_is_an_error():
    """The parser takes as many arguments as the header has parameters; a direct AST check here."""
    source = HEADER + "Part one:\n    Santa receives a star for f of 1.\nTo f of x:\n    Report x.\n"
    program = parser.parse(lexer.lex(source))
    answer = program.parts[0].body[0]
    bad = A.Answer(A.Call("f", "of", (), line=3, sentence=answer.sentence), line=3, sentence=answer.sentence)
    program = A.Program(None, program.shared, program.recipes, (A.Part(1, (bad,), line=2, sentence="Part one:"),),
                        line=1, sentence="")  # fmt: skip
    with pytest.raises(GingerbreadError) as info:
        checker.check(program)
    assert info.value.line == 3 and "needs 1 values" in info.value.message


def test_name_that_collides_with_a_recipe_is_an_error():
    error = error_of(HEADER + "Part one:\n    Let double be 2.\n    Santa receives a star for double of 1.\n"
                     "To double of x:\n    Report x times 2.\n")  # fmt: skip
    assert error.line == 3 and "recipe 'double'" in error.message


def test_parameter_that_collides_with_a_recipe_is_an_error():
    error = error_of(HEADER + "To double of half:\n    Report half times 2.\nTo half of x:\n    Report x.\n")
    assert error.line == 2 and "recipe 'half'" in error.message


def test_duplicate_parameter_is_an_error():
    error = error_of(HEADER + "To combine with x and x:\n    Report x.\n")
    assert error.line == 2 and "two parameters" in error.message


def test_shared_call_before_the_name_the_recipe_reads_is_an_error():
    error = error_of(
        HEADER + "Let n be scaled of 2.\nLet factor be 3.\nTo scaled of x:\n    Report x times factor.\n"
    )
    assert error.line == 2 and "factor" in error.message


def test_shared_call_after_the_name_the_recipe_reads_is_fine():
    check(HEADER + "Let factor be 3.\nLet n be scaled of 2.\nTo scaled of x:\n    Report x times factor.\n")


def test_shared_call_checks_recipes_called_through_other_recipes():
    error = error_of(
        HEADER + "Let n be outer of 2.\nLet factor be 3.\n"
        "To outer of x:\n    Report inner of x.\nTo inner of x:\n    Report x times factor.\n"
    )
    assert error.line == 2 and "'inner' reads factor" in error.message


def test_recipe_cannot_read_a_shared_loop_variable():
    error = error_of(
        HEADER + "For each row in rows:\n    Let seen be row.\nTo f of x:\n    Report row.\n"
    )
    assert error.line == 5 and "loop variable" in error.message


def test_recipe_scope_records_parameters_and_locals():
    checked = check(GRAPH)
    assert checked.kind("recipe:count paths", "place") is A.Kind.UNKNOWN
    assert checked.py("recipe:count paths", "next") == "next_"
    assert checked.kind("recipe:count paths", "graph") is A.Kind.LEDGER  # read from the shared setup
    assert checked.recipe_calls == {"part1": ["count paths"]}
