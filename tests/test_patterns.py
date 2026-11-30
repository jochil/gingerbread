"""String patterns: `matches`, `Read … as`, `every match of`, `For each match of`, plus
`Unpack` and `Swap`.

Everything except the regex unit tests goes through the real pipeline (`cli.transpile`: lexer, parser,
checker, emitter) and runs the generated file. Golden cases tests/cases/m2_pattern_NAME.gb must match
m2_pattern_NAME.expected.py exactly (tests/test_golden.py also runs them and compiles them on 3.11).
"""

import pathlib
import re
import subprocess
import sys

import pytest

from gingerbread import cli
from gingerbread.emit import pattern_regex
from gingerbread.errors import GingerbreadError
from gingerbread.helpers import REGISTRY

CASES = pathlib.Path(__file__).resolve().parent / "cases"

DAY3_EXAMPLE = "xmul(2,4)%&mul[3,7]!@^do_not_mul(5,5)+mul(32,64]then(mul(11,8)mul(8,5))"

GOLDEN = {
    "m2_pattern_mul": "part1: 161\npart2: 161\n",  # 2024 day 3 part 1, official example
    "m2_pattern_orders": (
        "-3 7\npart1: 478\ndots and plus: a.b+c*\n[4, -5, 6] ['hi', 'there']\n"
        "part2: (['abc', 'nobody'], 5, '<hi><there>')\n"
    ),
}

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def transpile(source: str) -> str:
    return cli.transpile(source, "day01.gb")


def error_of(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        transpile(source)
    return info.value


def execute(python: str, tmp_path, stdin: str = "") -> subprocess.CompletedProcess:
    (tmp_path / "day.py").write_text(python, encoding="utf-8")
    (tmp_path / "input").write_text(stdin, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(tmp_path / "day.py")], capture_output=True, text=True, cwd=tmp_path, timeout=10
    )


def run(python: str, tmp_path, stdin: str = "") -> str:
    result = execute(python, tmp_path, stdin)
    assert result.returncode == 0, result.stderr
    return result.stdout


def part1(body: str, tmp_path, stdin: str = "", header: str = HEADER) -> str:
    """Run a program whose part one is `body` (indented 4 spaces); returns its stdout."""
    indented = "".join(f"    {line}\n" if line else "\n" for line in body.strip("\n").split("\n"))
    return run(transpile(header + "\nPart one:\n" + indented), tmp_path, stdin)


# --- golden cases -------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(GOLDEN))
def test_golden_case(name, tmp_path):
    source = (CASES / f"{name}.gb").read_text(encoding="utf-8")
    python = cli.transpile(source, f"{name}.gb")
    expected = (CASES / f"{name}.expected.py").read_text(encoding="utf-8")
    assert python.split("\n", 1)[1] == expected.split("\n", 1)[1]
    assert run(python, tmp_path, (CASES / f"{name}.input").read_text(encoding="utf-8")) == GOLDEN[name]


def test_2024_day3_example_gives_161(tmp_path):
    source = (CASES / "m2_pattern_mul.gb").read_text(encoding="utf-8")
    assert (CASES / "m2_pattern_mul.input").read_text().strip() == DAY3_EXAMPLE
    assert run(transpile(source), tmp_path, DAY3_EXAMPLE + "\n").startswith("part1: 161\n")


def test_for_each_match_reads_like_the_issue():
    python = transpile((CASES / "m2_pattern_mul.gb").read_text(encoding="utf-8"))
    assert (
        '    for match in re.finditer(r"mul\\(([^(),]*?),([^(),]*?)\\)", memory):\n'
        "        a, b = map(cap, match.groups())\n"
    ) in python
    assert REGISTRY["cap"].source in python


# --- the regex of a pattern ---------------------------------------------------------------------------


def test_scanning_regex_is_the_spec_example():
    assert pattern_regex("mul({a},{b})", scanning=True) == r"mul\(([^(),]*?),([^(),]*?)\)"


def test_whole_string_regex_uses_lazy_any_groups():
    assert pattern_regex("{name}: {a}-{b}", scanning=False) == r"(.*?): (.*?)-(.*?)"


def test_literal_text_escapes_only_metacharacters():
    assert pattern_regex("Game {id}: one, two!", scanning=False) == r"Game (.*?): one, two!"


@pytest.mark.parametrize("meta", ["(", ")", ".", "+", "*", "?", "[", "]", "^", "$", "|", "\\", "}"])
def test_metacharacters_match_literally(meta):
    pattern = f"a{meta}b={{x}}"
    for scanning in (False, True):
        regex = re.compile(pattern_regex(pattern, scanning))
        found = regex.fullmatch(f"a{meta}b=7") if not scanning else regex.search(f"zz a{meta}b=7")
        assert found is not None and found[1] == "7", (meta, scanning, regex.pattern)
        assert regex.search("aXb=7") is None and regex.search("ab=7") is None


def test_quotes_and_tabs_in_a_pattern_make_a_valid_raw_string():
    regex = pattern_regex('say "{w}"\t{_}!', scanning=False)
    assert regex == r"say \"(.*?)\"\t.*?!"
    assert eval(f'r"{regex}"') == regex
    assert re.fullmatch(regex, 'say "hi"\tthere!')[1] == "hi"


def test_underscore_matches_without_a_group():
    assert pattern_regex("{_}-{a}", scanning=False) == r".*?-(.*?)"
    assert pattern_regex("<{_}|{a}>", scanning=True) == r"<[^<>|]*?\|([^<>|]*?)>"


def test_a_placeholder_that_ends_a_scanning_pattern_is_greedy():
    """A lazy group at the very end would always capture nothing (`x=` + ``)."""
    assert pattern_regex("x={n}", scanning=True) == "x=([^=]*)"
    assert [m[1] for m in re.finditer(pattern_regex("x={n}", scanning=True), "x=7")] == ["7"]
    assert [m.groups() for m in re.finditer(pattern_regex("{a},{b}", scanning=True), "1,2")] == [("1", "2")]


def test_scanning_captures_stop_at_the_pattern_punctuation():
    regex = pattern_regex("mul({a},{b})", scanning=True)
    assert [m.groups() for m in re.finditer(regex, DAY3_EXAMPLE)] == [("2", "4"), ("5", "5"), ("11", "8"), ("8", "5")]


# --- captures ---------------------------------------------------------------------------------------


def test_captures_convert_ints_and_keep_strings(tmp_path):
    out = part1(
        """
Read "abc=-12 7 x9" as "{word}={neg} {pos} {mixed}".
The elves whisper word, neg plus 1, pos times 2, mixed.
Santa receives a star for 0.
""",
        tmp_path,
    )
    assert out.startswith("abc -11 14 x9\n")


def test_only_whole_numbers_become_ints():
    cap = {}
    exec(f"import re\n{REGISTRY['cap'].source}", cap)
    assert [cap["cap"](x) for x in ["12", "-3", "007", "1.5", "- 3", "3-", "", "abc"]] == [
        12, -3, 7, "1.5", "- 3", "3-", "", "abc"
    ]  # fmt: skip


# --- If … matches ------------------------------------------------------------------------------------


def test_if_matches_binds_inside_the_branch(tmp_path):
    source = HEADER + """
Part one:
    For each row in rows:
        If row matches "{name}: {a}-{b}":
            The elves whisper name, a plus b.
        Otherwise if row matches "#{_}":
            The elves whisper "comment".
        Otherwise if row matches "{word}!":
            The elves whisper word.
        Otherwise:
            The elves whisper "other".
    Santa receives a star for 0.
"""
    python = transpile(source)
    assert '        match = re.fullmatch(r"(.*?): (.*?)-(.*?)", row)\n        if match:\n' in python
    assert "            name, a, b = map(cap, match.groups())\n" in python
    assert '        elif re.fullmatch(r"\\#.*?", row):\n' not in python  # `#` is not a regex metacharacter
    assert '        elif re.fullmatch(r"#.*?", row):\n' in python
    assert '        elif match := re.fullmatch(r"(.*?)!", row):\n            word = cap(match[1])\n' in python
    assert run(python, tmp_path, "x: 1-2\n# note\nhey!\nplain\n") == "x 3\ncomment\nhey\nother\npart1: 0\npart2: None\n"


def test_captures_are_not_visible_in_the_rest_of_the_condition():
    err = error_of(HEADER + """
Part one:
    For each row in rows:
        If row matches "{a}-{b}" and a is 3:
            The elves whisper b.
    Santa receives a star for 0.
""")
    assert err.line == 5 and "a" in err.message


def test_and_chain_with_two_patterns_runs(tmp_path):
    python = transpile(HEADER + """
Part one:
    For each row in rows:
        If row matches "{a} {_}" and row matches "{_} {b}" and the size of row is more than 2:
            The elves whisper b, a.
    Santa receives a star for 0.
""")
    assert (
        'if (match := re.fullmatch(r"(.*?) .*?", row)) and (match_2 := re.fullmatch(r".*? (.*?)", row))'
        " and len(row) > 2:\n"
    ) in python
    assert "a = cap(match[1])\n" in python and "b = cap(match_2[1])\n" in python
    assert run(python, tmp_path, "1 2\nx\n") == "2 1\npart1: 0\npart2: None\n"


def test_matches_as_a_value_is_a_bool(tmp_path):
    out = part1(
        """
Let good be "12-34" matches "{a}-{b}".
Let bad be "1234" matches "{a}-{b}".
Santa receives a star for (good, bad, the count of r in rows where r matches "{_}x{_}").
""",
        tmp_path,
        "axb\nab\nx\n",
    )
    assert out.startswith("part1: (True, False, 2)\n")


def test_names_matched_with_underscore_are_not_bound():
    python = transpile(HEADER + """
Part one:
    Read "a-b" as "{_}-{second}".
    Santa receives a star for second.
""")
    assert '    match = re.fullmatch(r".*?-(.*?)", "a-b")\n' in python
    assert "    second = cap(match[1])\n" in python


# --- Read … as ----------------------------------------------------------------------------------------


def test_read_as_binds_the_names(tmp_path):
    out = part1(
        """
Read the first of rows as "{x},{y}".
Santa receives a star for x times y.
""",
        tmp_path,
        "6,7\n",
    )
    assert out.startswith("part1: 42\n")


def test_read_as_failure_names_the_line_and_the_pattern(tmp_path):
    python = transpile(HEADER + "\nPart one:\n    Let s be the first of rows.\n    Read s as \"{x},{y}\".\n"
                       "    Santa receives a star for x.\n")
    assert 'raise ValueError(f"line 5: {s!r} does not match \\"{{x}},{{y}}\\"")' in python
    result = execute(python, tmp_path, "no comma here\n")
    assert result.returncode != 0
    assert "ValueError: line 5: 'no comma here' does not match \"{x},{y}\"" in result.stderr


def test_read_as_failure_with_quotes_in_the_source(tmp_path):
    python = transpile(HEADER + """
Part one:
    Read (the first of rows) trimmed with "a" replaced by "b" as "{x}-{y}".
    Santa receives a star for x.
""")
    assert '"line 4: " + repr(' in python
    compile(python, "day.py", "exec")
    result = execute(python, tmp_path, "nope\n")
    assert "ValueError: line 4: 'nope' does not match \"{x}-{y}\"" in result.stderr


# --- every match of / For each match of ---------------------------------------------------------------


def test_every_match_of_gives_tuples_values_or_texts(tmp_path):
    out = part1(
        """
Let s be the first of rows.
Let pairs be every match of "({a},{b})" in s.
Let firsts be every match of "({a},{_})" in s.
Let hits be every match of "(" in s.
Santa receives a star for (pairs, firsts, the size of hits).
""",
        tmp_path,
        "(1,-2) (x,4) (5,6\n",
    )
    assert out.startswith("part1: ([(1, -2), ('x', 4)], [1, 'x'], 3)\n")


def test_two_scans_in_one_part_do_not_clash(tmp_path):
    source = HEADER + """
Part one:
    Let s be the first of rows.
    Let answer be 0.
    For each match of "<{a}>" in s:
        For each match of "[{b}]" in s:
            Increase answer by a times b.
        Read "9:9" as "{c}:{d}".
        Increase answer by c minus d.
    For each match of "[{b}]" in s:
        Increase answer by b times 100.
    Let both be (every match of "<{a}>" in s, every match of "[{b}]" in s).
    The elves whisper both.
    Santa receives a star for answer.
"""
    python = transpile(source)
    assert python.count("for match in re.finditer(") == 5  # three loops, two comprehensions
    assert run(python, tmp_path, "<2>[3]<4>[5]\n") == "([2, 4], [3, 5])\npart1: 848\npart2: None\n"


def test_a_name_called_match_is_reserved():
    err = error_of(HEADER + "\nPart one:\n    Let match be 3.\n    Santa receives a star for match.\n")
    assert "reserved" in err.message


def test_a_user_name_like_a_match_variable_is_renamed(tmp_path):
    python = transpile(HEADER + """
Part one:
    Let match-2 be 5.
    For each row in rows:
        If row matches "{a} {_}" and row matches "{_} {b}":
            Increase match-2 by b.
    Santa receives a star for match-2.
""")
    assert "match_2_ = 5" in python and "match_2 := " in python
    assert run(python, tmp_path, "1 2\n3 4\n") == "part1: 11\npart2: None\n"


# --- patterns in recipes and searches ---------------------------------------------------------------


def test_patterns_inside_a_recipe(tmp_path):
    out = run(
        transpile(HEADER + """
To volume of box:
    Read box as "{l}x{w}x{h}".
    Let total-area be 0.
    For each match of "{n}x" in box:
        Increase total-area by n.
    If box matches "{_}x1x{_}":
        Report 0.
    Report l times w times h plus total-area.

Part one:
    Santa receives a star for the list of volume of r for each r in rows.
"""),
        tmp_path,
        "2x3x4\n5x1x2\n",
    )
    assert out == "part1: [29, 0]\npart2: None\n"


def test_a_recipe_capture_cannot_change_a_shared_name():
    err = error_of(HEADER + """Let a be 1.

To pick of s:
    If s matches "{a}-{b}":
        Report b.
    Report 0.

Part one:
    Santa receives a star for pick of "x-y".
""")
    assert err.line == 5 and "recipe cannot change a" in err.message


def test_scanning_inside_a_search(tmp_path):
    source = """The elves unwrapped the gifts as lines called wiring.
A ledger called outputs.
For each line in wiring:
    Read line as "{device}: {targets}".
    outputs at device is now targets.

Part one:
    Search outputs for every way, called paths:
        Starting from "you".
        The next states are:
            If state is in outputs:
                For each match of "{next}," in outputs at state:
                    Go to next.
        Stop when state is "out".
    Santa receives a star for paths.
"""
    python = transpile(source)
    assert 'for match in re.finditer(r"([^,]*?),", outputs[state]):' in python
    assert run(python, tmp_path, "you: a,b,\na: out,\nb: a,out,\n") == "part1: 3\npart2: None\n"


# --- Unpack and Swap ----------------------------------------------------------------------------------


def test_unpack_pair_into_a_and_b(tmp_path):
    python = transpile(HEADER + """
Part one:
    Let pair be (3, 4).
    Unpack pair into a and b.
    Santa receives a star for a times 10 plus b.
""")
    assert "    a, b = pair\n" in python
    assert run(python, tmp_path) == "part1: 34\npart2: None\n"


def test_unpack_into_three_names_and_swap(tmp_path):
    python = transpile(HEADER + """
Part one:
    Unpack (the first of rows) split by "," into x, y and z.
    Swap x and z.
    Santa receives a star for (x, y, z).
""")
    assert '    x, y, z = rows[0].split(",")\n' in python and "    x, z = z, x\n" in python
    assert run(python, tmp_path, "1,2,3\n") == "part1: ('3', '2', '1')\npart2: None\n"


def test_swap_needs_known_names():
    err = error_of(HEADER + "\nPart one:\n    Let a be 1.\n    Swap a and b.\n    Santa receives a star for a.\n")
    assert err.line == 5


# --- checker errors for placeholders ------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern, words",
    [
        ("{total}-{b}", "reserved"),
        ("{three}", "reserved"),
        ("{a}-{a}", "twice"),
        ("{two words}", "one lowercase name"),
        ("{}", "one lowercase name"),
        ("{Name}", "one lowercase name"),
        ("{1x}", "one lowercase name"),
    ],
)
@pytest.mark.parametrize(
    "form",
    [
        'Read "x" as "PAT".',
        'If "x" matches "PAT":\n        Let y be 1.',
        'For each match of "PAT" in "x":\n        Let y be 1.',
        'Let found be every match of "PAT" in "x".',
    ],
)
def test_bad_placeholders_are_errors(pattern, words, form):
    sentence = form.replace("PAT", pattern)
    err = error_of(HEADER + f"\nPart one:\n    {sentence}\n    Santa receives a star for 0.\n")
    assert err.line == 4 and words in err.message, err.message


def test_an_unclosed_brace_is_literal_text():
    assert pattern_regex("{x} {", scanning=False) == r"(.*?) \{"
    assert re.fullmatch(pattern_regex("{x} {", scanning=False), "ab {")[1] == "ab"
