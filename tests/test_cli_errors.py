"""Tests for runtime error mapping in `gb run` (spec: Repo integration & CLI -> Runtime errors).

The parser and emitter are not wired up here: `cli.transpile` returns a
hand-written day07.py with `# [Ln]` comments, the generated main block and a
deliberate error. It runs as a real subprocess in a temp repo layout.
"""

import os
import subprocess
import sys
import threading
import time

from gingerbread import cli
from test_cli import day07, repo  # noqa: F401  (fixture)

try:
    1 // 0
except ZeroDivisionError as err:  # the wording differs between Python versions
    ZERO = f"ZeroDivisionError: {err}\n"

MAIN_BLOCK = '''

if __name__ == "__main__":
    wd = os.path.dirname(os.path.realpath(__file__))
    name = sys.argv[1] if len(sys.argv) > 1 else "input"
    with open(os.path.join(wd, name), "r") as f:
        lines = f.readlines()

    print("part1:", part1(lines.copy()))
'''

DIVIDE_BY_ZERO = '''import os
import sys


def part1(lines):
    # [L3] The number of lines is called n.
    n = len(lines)
    # [L4] The elves whisper n.
    print(n, flush=True)
    # [L5] 0 is called nobody.
    nobody = 0
    # [L6] Santa receives a star for n divided by nobody.
    return n // nobody
''' + MAIN_BLOCK

NESTED = '''import os
import sys


def part1(lines):
    # [L3] To share N among K:
    def share(n, k):
        # [L4] Report n divided by k.
        return n // k

    # [L6] Santa receives a star for share 10 among 0.
    return share(10, 0)
''' + MAIN_BLOCK

NO_COMMENTS = '''import os
import sys


def part1(lines):
    return 1 // 0
''' + MAIN_BLOCK

QUIET_STDERR = '''import os
import sys


def part1(lines):
    # [L3] The elves whisper "hello".
    print("note: all fine", file=sys.stderr)
    return 7
''' + MAIN_BLOCK


def run(monkeypatch, python, *flags):
    monkeypatch.setattr(cli, "transpile", lambda *a, **k: python)
    return cli.main(["run", "2025", "7", "--example", "1", *flags])


def test_division_by_zero_maps_to_gb_line(repo, monkeypatch, capfd):
    assert run(monkeypatch, DIVIDE_BY_ZERO) == 1
    captured = capfd.readouterr()
    assert captured.out == "16\n"
    assert captured.err == (
        "day07.gb line 6: Santa receives a star for n divided by nobody.\n" + ZERO
    )


def test_trace_also_shows_full_traceback(repo, monkeypatch, capfd):
    assert run(monkeypatch, DIVIDE_BY_ZERO, "--trace") == 1
    err = capfd.readouterr().err
    assert err.startswith("Traceback (most recent call last):\n")
    assert 'day07.py", line 13, in part1' in err
    assert err.endswith(ZERO + "day07.gb line 6: Santa receives a star for n divided by nobody.\n" + ZERO)


def test_nested_helper_maps_deepest_frame(repo, monkeypatch, capfd):
    assert run(monkeypatch, NESTED) == 1
    assert capfd.readouterr().err == (
        "day07.gb line 4: Report n divided by k.\n" + ZERO
    )


def test_no_line_comment_prints_raw_traceback(repo, monkeypatch, capfd):
    assert run(monkeypatch, NO_COMMENTS) == 1
    err = capfd.readouterr().err
    assert err.startswith("Traceback (most recent call last):\n")
    assert "day07.gb line" not in err
    assert err.endswith(ZERO)


def test_unparsable_stderr_is_printed_as_is(repo, monkeypatch, capfd):
    python = "import sys\nsys.stderr.write('something odd\\n')\nsys.exit(4)\n"
    assert run(monkeypatch, python) == 4
    assert capfd.readouterr().err == "something odd\n"


def test_exit_zero_forwards_stderr_unchanged(repo, monkeypatch, capfd):
    assert run(monkeypatch, QUIET_STDERR) == 0
    captured = capfd.readouterr()
    assert captured.out == "part1: 7\n"
    assert captured.err == "note: all fine\n"


def test_output_before_crash_comes_before_report(repo, repo_root):
    """Real `gb run` process, stdout and stderr merged into one pipe."""
    (day07(repo) / "day07.py").write_text(DIVIDE_BY_ZERO, encoding="utf-8")  # no header: run as is
    code = "import sys; from gingerbread import cli; sys.exit(cli.main(sys.argv[1:]))"
    env = {**os.environ, "PYTHONPATH": str(repo_root)}
    done = subprocess.run(
        [sys.executable, "-c", code, "run", "2025", "7", "--example", "1"],
        cwd=day07(repo),  # not the temp root: its empty gingerbread/ would shadow the package
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert done.returncode == 1
    assert done.stdout == (
        "day07.py was edited by hand; running it as is\n"
        "16\n"
        "day07.gb line 6: Santa receives a star for n divided by nobody.\n" + ZERO
    )


def test_stdout_streams_while_child_runs(repo, monkeypatch, capfd):
    """The answer line is visible before the child has finished."""
    waits = DIVIDE_BY_ZERO.replace(
        "    # [L5]",
        "    while not os.path.exists(os.path.join(os.path.dirname(__file__), 'go')):\n"
        "        __import__('time').sleep(0.01)\n"
        "    # [L5]",
    )
    monkeypatch.setattr(cli, "transpile", lambda *a, **k: waits)
    result = {}
    worker = threading.Thread(target=lambda: result.update(code=cli.main(["run", "2025", "7", "--example", "1"])))
    worker.start()
    try:
        out = ""
        deadline = time.monotonic() + 10
        while "16\n" not in out and time.monotonic() < deadline:
            time.sleep(0.02)
            out += capfd.readouterr().out
        assert out == "16\n"
        assert worker.is_alive()
    finally:
        (day07(repo) / "go").touch()
        worker.join(10)
    assert result["code"] == 1
    assert "day07.gb line 6:" in capfd.readouterr().err
