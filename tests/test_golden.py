"""End-to-end golden tests: tests/cases/NAME.gb -> cli.transpile -> NAME.expected.py.

For every case:

* the transpiled Python equals NAME.expected.py exactly, ignoring line 1 (the hash header);
* the transpiled Python runs on NAME.input (an empty input if there is none) and prints exactly what
  NAME.expected.py prints on the same input;
* every generated file compiles on Python 3.11 (the PyPy target), via `uv run --python 3.11`.

`tests/test_emit_golden.py` checks the same expected files against hand-built ASTs (emitter only);
this file goes through the real lexer, parser, checker and emitter. The helpers below are shared with
tests/test_ports.py and tests/test_manual.py.
"""

import pathlib
import shutil
import subprocess
import sys

import pytest

from gingerbread import cli

TESTS = pathlib.Path(__file__).resolve().parent
CASES = TESTS / "cases"
CASE_NAMES = sorted(path.stem for path in CASES.glob("*.gb"))


# --- shared helpers -------------------------------------------------------------------------------------


def without_line1(text: str) -> str:
    return text.split("\n", 1)[1]


def transpile_file(path: pathlib.Path) -> str:
    return cli.transpile(path.read_text(encoding="utf-8"), path.name)


def run_python(python: str, input_text: str, tmp_path: pathlib.Path, name: str = "day00.py") -> str:
    """Write `python` and an `input` file into tmp_path, run it like `gb run` does, return stdout."""
    target = tmp_path / name
    target.write_text(python, encoding="utf-8", newline="\n")
    (tmp_path / "input").write_text(input_text, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, target.name, "input"], capture_output=True, text=True, cwd=tmp_path, timeout=60
    )
    assert result.returncode == 0, f"{name} failed:\n{result.stderr}"
    return result.stdout


def compile_on_python_311(files: list[pathlib.Path]) -> None:
    """`python -m py_compile` every file with Python 3.11 through uv.

    Skips (with a clear message) only when no Python 3.11 can be found or installed.
    """
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not installed, so Python 3.11 cannot be found")
    base = [uv, "run", "--no-project", "--python", "3.11", "python"]
    probe = subprocess.run([*base, "-c", "import sys; print(sys.version_info[:2])"], capture_output=True, text=True)
    if probe.returncode != 0 or probe.stdout.strip() != "(3, 11)":
        pytest.skip(f"Python 3.11 is not available through uv: {probe.stderr.strip() or probe.stdout.strip()}")
    result = subprocess.run([*base, "-m", "py_compile", *map(str, files)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


# --- tests ----------------------------------------------------------------------------------------------


def test_there_are_cases():
    assert "example1_2025_day07" in CASE_NAMES
    for name in CASE_NAMES:
        assert (CASES / f"{name}.expected.py").is_file(), f"{name}.gb has no {name}.expected.py"


@pytest.mark.parametrize("name", CASE_NAMES)
def test_transpiles_to_expected(name):
    expected = (CASES / f"{name}.expected.py").read_text(encoding="utf-8")
    assert without_line1(transpile_file(CASES / f"{name}.gb")) == without_line1(expected)


@pytest.mark.parametrize("name", CASE_NAMES)
def test_runs_like_expected(name, tmp_path):
    input_file = CASES / f"{name}.input"
    input_text = input_file.read_text(encoding="utf-8") if input_file.is_file() else ""
    want_dir = tmp_path / "expected"
    got_dir = tmp_path / "generated"
    want_dir.mkdir()
    got_dir.mkdir()
    want = run_python((CASES / f"{name}.expected.py").read_text(encoding="utf-8"), input_text, want_dir)
    got = run_python(transpile_file(CASES / f"{name}.gb"), input_text, got_dir)
    assert got == want
    assert "part1:" in got and "part2:" in got


def test_example1_prints_the_known_answers(tmp_path):
    python = transpile_file(CASES / "example1_2025_day07.gb")
    input_text = (CASES / "example1_2025_day07.input").read_text(encoding="utf-8")
    assert run_python(python, input_text, tmp_path) == "part1: 21\npart2: 40\n"


def test_example1_input_is_the_repo_example():
    repo_example = TESTS.parent / "2025" / "day07" / "input_example1"
    assert (CASES / "example1_2025_day07.input").read_bytes() == repo_example.read_bytes()


def test_transpile_is_deterministic():
    for name in CASE_NAMES:
        assert transpile_file(CASES / f"{name}.gb") == transpile_file(CASES / f"{name}.gb")


def test_generated_cases_compile_on_python_311(tmp_path):
    files = []
    for name in CASE_NAMES:
        target = tmp_path / f"{name}.py"
        target.write_text(transpile_file(CASES / f"{name}.gb"), encoding="utf-8", newline="\n")
        files.append(target)
    compile_on_python_311(files)
