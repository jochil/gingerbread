"""Pattern captures stay inside their `If` branch (spec: Strings; Decisions -> Pattern
emission details, "Captures bind inside the branch only").

A capture of `If … matches "PAT":` is visible only in that branch. Reading it after the `If` is the
usual "I don't know NAME yet" error with the line; a name bound before the `If` stays readable.
"""

import subprocess
import sys

import pytest

from gingerbread import cli
from gingerbread.errors import GingerbreadError

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def program(body: str, shared: str = "") -> str:
    indented = "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))
    return HEADER + shared + "\nPart one:\n" + indented


def transpile(body: str, shared: str = "") -> str:
    return cli.transpile(program(body, shared), "day01.gb")


def error_of(body: str, shared: str = "") -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        transpile(body, shared)
    return info.value


def run(python: str, tmp_path, stdin: str) -> str:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    result = subprocess.run([sys.executable, "day.py"], capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_reading_a_capture_after_its_branch_is_an_error_with_the_line():
    # The old bug: inside a loop, `low` was readable after the If and crashed at runtime.
    error = error_of(
        """
For each row in rows:
    If row matches "{low}-{b}":
        The elves whisper b.
    The elves whisper low.
Santa receives a star for 0.
"""
    )
    assert error.line == 7
    assert "I don't know low yet" in error.message


def test_reading_a_capture_after_the_if_at_function_level():
    error = error_of(
        """
Let row be the first of rows.
If row matches "{low}-{high}":
    The elves whisper high.
Santa receives a star for low.
"""
    )
    assert error.line == 7
    assert "I don't know low yet" in error.message


def test_a_name_bound_before_the_if_stays_readable(tmp_path):
    python = transpile(
        """
Let low be 0.
For each row in rows:
    If row matches "{low}-{b}":
        The elves whisper b.
    The elves whisper low.
Santa receives a star for low.
"""
    )
    # the capture overwrites the earlier value, exactly as the Python does
    assert run(python, tmp_path, "x\n4-5\nz\n") == "0\n5\n4\n4\npart1: 4\npart2: None\n"


def test_captures_are_not_visible_in_otherwise_if_or_otherwise():
    for branch in ('Otherwise if row matches "{c}!":', "Otherwise:"):
        error = error_of(
            f"""
Let row be the first of rows.
If row matches "{{low}}-{{b}}":
    The elves whisper b.
{branch}
    The elves whisper low.
Santa receives a star for 0.
"""
        )
        assert error.line == 8
        assert "I don't know low yet" in error.message


def test_otherwise_if_captures_work_in_their_own_branch(tmp_path):
    python = transpile(
        """
For each row in rows:
    If row matches "{a}-{b}":
        The elves whisper a plus b.
    Otherwise if row matches "{c}!":
        The elves whisper c.
Santa receives a star for 0.
"""
    )
    assert run(python, tmp_path, "1-2\n7!\n") == "3\n7\npart1: 0\npart2: None\n"


def test_nested_branches_see_outer_captures_but_not_after_their_own_if(tmp_path):
    body = """
For each row in rows:
    If row matches "{a}:{tail}":
        If tail matches "{b}-{c}":
            The elves whisper a, b, c.
        The elves whisper a.
Santa receives a star for 0.
"""
    assert run(transpile(body), tmp_path, "1:2-3\n4:x\n") == "1 2 3\n1\n4\npart1: 0\npart2: None\n"
    error = error_of(body.replace("The elves whisper a.", "The elves whisper b."))
    assert error.line == 8
    assert "I don't know b yet" in error.message
    error = error_of(body.replace("Santa receives a star for 0.", "Santa receives a star for a."))
    assert error.line == 9
    assert "I don't know a yet" in error.message


def test_a_capture_in_the_shared_setup_is_not_a_shared_name():
    shared = 'Let row be the first of rows.\nIf row matches "{low}-{b}":\n    The elves whisper b.\n'
    error = error_of("Santa receives a star for low.", shared=shared)
    assert error.line == 7
    assert "I don't know low yet" in error.message
    assert "return rows, row\n" in transpile("Santa receives a star for row.", shared=shared)


def test_a_capture_rebound_inside_its_branch_is_still_dropped():
    error = error_of(
        """
Let row be the first of rows.
If row matches "{low}-{b}":
    Let low be low plus 1.
Santa receives a star for low.
"""
    )
    assert error.line == 7
