"""Tests for `gb run --pypy` / `gb watch --pypy` (spec: Repo integration & CLI -> CLI).

PyPy is never downloaded here. A fake `uv` script (run with the current Python) stands in for uv:
`uv python find` succeeds or fails on request, and `uv run ... dayNN.py input`
runs the script with the current CPython (or prints a canned PyPy traceback).
Every call is logged with its cwd, so the tests see the exact command.
"""

import json
import os
import sys
from types import SimpleNamespace

import pytest

from gingerbread import cli
from test_cli import day07, repo  # noqa: F401  (fixture)
from test_cli_errors import DIVIDE_BY_ZERO, QUIET_STDERR, ZERO

UV_NOT_FOUND = "error: No interpreter found for PyPy 3.11 in virtual environments, managed installations, or search path"

# Captured from a real `uv run --no-project --python pypy@3.11 day07.py input` crash (PyPy 3.11.15).
PYPY_TRACEBACK = """\
Traceback (most recent call last):
  File "{folder}/day07.py", line 18, in <module>
    print("part1:", part1(lines.copy()))
                    ^^^^^^^^^^^^^^^^^^^
  File "{folder}/day07.py", line 13, in part1
    return n // nobody
           ~~^^~~~~~~~
ZeroDivisionError: integer division or modulo by zero
"""

FAKE_UV = '''\
import json, os, subprocess, sys
args = sys.argv[1:]
with open(os.environ["FAKE_UV_LOG"], "a") as log:
    log.write(json.dumps({{"args": args, "cwd": os.getcwd()}}) + "\\n")
if args[:2] == ["python", "find"]:
    if os.environ.get("FAKE_UV_HAS_PYPY") == "1":
        print("/fake/pypy3.11")
        sys.exit(0)
    print({not_found!r}, file=sys.stderr)
    sys.exit(2)
if args[:1] == ["run"]:
    if os.environ.get("FAKE_UV_PYPY_TRACEBACK"):
        sys.stdout.write("16\\n")
        sys.stderr.write(os.environ["FAKE_UV_PYPY_TRACEBACK"])
        sys.exit(1)
    script = args[args.index("--python") + 2:]
    sys.exit(subprocess.call([{python!r}, *script]))
sys.exit(99)
'''


@pytest.fixture
def fake_uv(tmp_path, monkeypatch):
    """Make gb start a fake `uv` script; returns a function that reads its call log.

    Replacing `cli.UV` instead of putting an executable on PATH works on Windows too."""
    uv = tmp_path / "fake_uv.py"
    uv.write_text(FAKE_UV.format(python=sys.executable, not_found=UV_NOT_FOUND), encoding="utf-8")
    log = tmp_path / "uv.log"
    log.write_text("")
    monkeypatch.setattr(cli, "UV", [sys.executable, str(uv)])
    monkeypatch.setenv("FAKE_UV_LOG", str(log))
    monkeypatch.setenv("FAKE_UV_HAS_PYPY", "1")
    monkeypatch.delenv("FAKE_UV_PYPY_TRACEBACK", raising=False)
    return lambda: [json.loads(line) for line in log.read_text().splitlines()]


def run(monkeypatch, python, *flags):
    monkeypatch.setattr(cli, "transpile", lambda *a, **k: python)
    return cli.main(["run", "2025", "7", "--example", "1", *flags])


# --- Command construction ----------------------------------------------------------


def test_pypy_command_is_uv_run_no_project(repo):
    day = cli.locate_day(2025, 7)
    assert cli.python_command(day, "input", pypy=True) == [
        "uv", "run", "--no-project", "--python", "pypy@3.11", "day07.py", "input",
    ]


def test_default_command_is_project_interpreter(repo):
    day = cli.locate_day(2025, 7)
    assert cli.python_command(day, "input_example2") == [sys.executable, "day07.py", "input_example2"]


def test_run_and_watch_accept_pypy_flag():
    parser = cli.build_parser()
    assert parser.parse_args(["run", "2025", "7", "--pypy"]).pypy is True
    assert parser.parse_args(["run", "2025", "7"]).pypy is False
    assert parser.parse_args(["watch", "--pypy", "--example", "1"]).pypy is True


# --- Running through (fake) uv ------------------------------------------------------


def test_run_pypy_calls_uv_in_day_folder(repo, monkeypatch, capfd, fake_uv):
    assert run(monkeypatch, QUIET_STDERR, "--pypy") == 0
    captured = capfd.readouterr()
    assert captured.out == "part1: 7\n"
    assert captured.err == "note: all fine\n"
    folder = str(day07(repo))
    assert fake_uv() == [
        {"args": ["python", "find", "--no-project", "pypy@3.11"], "cwd": folder},
        {"args": ["run", "--no-project", "--python", "pypy@3.11", "day07.py", "input_example1"], "cwd": folder},
    ]


def test_run_without_pypy_does_not_touch_uv(repo, monkeypatch, capfd, fake_uv):
    assert run(monkeypatch, QUIET_STDERR) == 0
    assert fake_uv() == []


def test_pypy_crash_maps_to_gb_line(repo, monkeypatch, capfd, fake_uv):
    """The script really runs (via the fake uv) and its crash is mapped as usual."""
    assert run(monkeypatch, DIVIDE_BY_ZERO, "--pypy") == 1
    captured = capfd.readouterr()
    assert captured.out == "16\n"
    assert captured.err == "day07.gb line 6: Santa receives a star for n divided by nobody.\n" + ZERO


def test_pypy_style_traceback_maps_to_gb_line(repo, monkeypatch, capfd, fake_uv):
    """A PyPy 3.11 traceback (absolute paths, caret lines) maps like CPython's."""
    traceback = PYPY_TRACEBACK.format(folder=day07(repo))
    monkeypatch.setenv("FAKE_UV_PYPY_TRACEBACK", traceback)
    assert run(monkeypatch, DIVIDE_BY_ZERO, "--pypy", "--trace") == 1
    err = capfd.readouterr().err
    assert err == traceback + (
        "day07.gb line 6: Santa receives a star for n divided by nobody.\n"
        "ZeroDivisionError: integer division or modulo by zero\n"
    )


# --- uv cannot provide PyPy ---------------------------------------------------------


def test_missing_pypy_suggests_install_and_fails(repo, monkeypatch, capfd, fake_uv):
    monkeypatch.setenv("FAKE_UV_HAS_PYPY", "0")
    assert run(monkeypatch, QUIET_STDERR, "--pypy") == 1
    captured = capfd.readouterr()
    assert captured.out == ""
    assert captured.err.endswith(
        "gb: uv cannot provide PyPy 3.11 (No interpreter found for PyPy 3.11 in virtual environments, "
        "managed installations, or search path); install it with: uv python install pypy@3.11\n"
    )
    assert [call["args"][:2] for call in fake_uv()] == [["python", "find"]]  # never `uv run`, never install


def test_missing_uv_is_a_clear_error(repo, monkeypatch, capfd, tmp_path):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    assert run(monkeypatch, QUIET_STDERR, "--pypy") == 1
    assert capfd.readouterr().err.endswith("gb: --pypy needs uv, but uv was not found on PATH\n")


def test_watch_pypy_checks_once_up_front(repo, monkeypatch, capfd, fake_uv):
    monkeypatch.setenv("FAKE_UV_HAS_PYPY", "0")
    monkeypatch.setattr(cli, "transpile", lambda *a, **k: QUIET_STDERR)
    assert cli.main(["watch", "2025", "7", "--example", "1", "--pypy"]) == 1
    assert "install it with: uv python install pypy@3.11" in capfd.readouterr().err


def test_watch_pypy_runs_on_uv(repo, monkeypatch, capfd, fake_uv):
    monkeypatch.setattr(cli, "transpile", lambda *a, **k: QUIET_STDERR)
    args = SimpleNamespace(example=1, trace=False, pypy=True)
    assert cli.cmd_watch(cli.locate_day(2025, 7), args, sleep=lambda s: None, max_polls=1) == 0
    assert capfd.readouterr().out.endswith("part1: 7\n")
    assert [call["args"][0] for call in fake_uv()] == ["python", "python", "run"]  # up front, then per run
