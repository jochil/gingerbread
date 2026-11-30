"""The VS Code extension in editors/vscode-gingerbread/.

The TextMate grammar is generated from the language's own vocabulary by generate.py; the committed
JSON must equal what the script generates now, so a vocabulary change without regenerating fails here.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from gingerbread import ast as A
from gingerbread.lexer import NUMBER_WORDS
from gingerbread.parser import NARRATORS, RESERVED

EXTENSION = Path(__file__).resolve().parents[1] / "editors" / "vscode-gingerbread"


def _load_generator():
    spec = importlib.util.spec_from_file_location("vscode_grammar_generate", EXTENSION / "generate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generate = _load_generator()
GRAMMAR = json.loads((EXTENSION / "syntaxes" / "gingerbread.tmLanguage.json").read_text(encoding="utf-8"))
REPO = GRAMMAR["repository"]


def rule(scope: str) -> re.Pattern[str]:
    """The compiled `match` of the (nested) rule with this scope name."""
    stack = list(REPO.values())
    while stack:
        node = stack.pop()
        if node.get("name") == scope and "match" in node:
            return re.compile(node["match"])
        stack.extend(node.get("patterns", []))
    raise KeyError(scope)


def words_of(scope: str) -> set[str]:
    inner = re.search(r"\(\?i:([^)]*)\)", rule(scope).pattern).group(1)
    return set(inner.split("|"))


# --- generated, not hand-edited ---------------------------------------------------------------------


def test_committed_grammar_equals_the_generated_one():
    committed = (EXTENSION / "syntaxes" / "gingerbread.tmLanguage.json").read_text(encoding="utf-8")
    assert committed == generate.render(), "run: uv run python editors/vscode-gingerbread/generate.py"


def test_check_mode_reports_up_to_date():
    assert generate.main(["--check"]) == 0


def test_every_reserved_word_is_highlighted():
    keyword_scopes = [p["name"] for p in REPO["keyword"]["patterns"]]
    covered = set().union(*(words_of(scope) for scope in keyword_scopes))
    covered |= words_of("storage.type.kind.gingerbread")
    covered |= words_of("constant.language.direction.gingerbread")
    assert RESERVED - NARRATORS <= covered
    assert covered <= RESERVED  # nothing that could be a name is coloured as a keyword


def test_keyword_groups_do_not_overlap():
    scopes = [p["name"] for p in REPO["keyword"]["patterns"]]
    seen: set[str] = set()
    for scope in scopes:
        group = words_of(scope)
        assert not group & seen, scope
        seen |= group


def test_curated_groups_must_be_reserved(monkeypatch):
    monkeypatch.setattr(generate, "CONTROL_WORDS", generate.CONTROL_WORDS | {"place"})
    with pytest.raises(ValueError, match="place"):
        generate.render()


def test_kinds_directions_corners_and_number_words_come_from_the_language():
    assert words_of("storage.type.kind.gingerbread") == {k.value for k in A.Kind} - {"unknown"}
    assert words_of("constant.language.direction.gingerbread") == set(A.DIRECTIONS)
    assert words_of("constant.language.corner.gingerbread") == set(A.CORNERS)
    assert words_of("constant.numeric.word.gingerbread") == set(NUMBER_WORDS)


# --- the regexes (Python's `re` accepts the subset of Oniguruma this grammar uses) -----------------


def test_keywords_are_whole_words_and_case_insensitive():
    keyword = rule("keyword.other.gingerbread")
    assert keyword.search("Let x be 3.").group() == "Let"
    assert keyword.search("next-let-go") is None  # hyphenated names are names
    assert keyword.search("letter") is None


def test_directions_and_corners():
    assert rule("constant.language.direction.gingerbread").search("p moved north-west.").group() == "north-west"
    assert rule("constant.language.corner.gingerbread").search("the top-left of g").group() == "top-left"
    assert rule("constant.language.direction.gingerbread").search("next-north") is None


def test_numbers():
    number = rule("constant.numeric.integer.gingerbread")
    assert [m.group() for m in number.finditer("1_000 plus (-1) - 2")] == ["1_000", "-1", "2"]
    assert number.search("row2") is None
    assert rule("constant.numeric.word.gingerbread").search("Part Two:").group() == "Two"


def test_minus_inside_a_name_is_not_an_operator():
    operator = rule("keyword.operator.symbol.gingerbread")
    assert operator.search("next-beams") is None
    assert operator.search("a - b").group() == "-"
    assert operator.search("a ** 2").group() == "**"


def test_placeholders_in_strings():
    placeholder = rule("variable.other.placeholder.gingerbread")
    assert [m.group(2) for m in placeholder.finditer('"{name}: {a}-{b} {_}"')] == ["name", "a", "b", "_"]


def test_note_lines_are_comments_with_continuations():
    note = REPO["note"]
    assert note["name"].startswith("comment.")
    begin = re.compile(note["begin"])
    assert begin.match("    Note: hello").group(1) == "    "
    assert begin.match("note: lower case too")
    end = re.compile(note["end"].replace(r"\1", "    "))  # the begin's indentation
    assert end.match("        continued") is None
    assert end.match("    Next sentence.")


def test_narrators_are_dimmed_and_the_verb_is_a_keyword():
    narrator = REPO["narrator"]
    assert narrator["captures"]["1"]["name"].startswith("comment.")
    pattern = re.compile(narrator["match"])
    found = pattern.match("    The elves took a place from the queue.")
    assert found.group(1, 2) == ("The elves", "took")
    assert pattern.match("We is now 3.") is None  # not a narrator: no statement verb follows


def test_answer_sentence_is_highlighted_before_the_narrator():
    keys = [p["include"] for p in GRAMMAR["patterns"]]
    assert keys.index("#answer") < keys.index("#narrator")
    answer = re.compile(REPO["answer"]["match"])
    assert answer.match("    Santa receives a star for the size of rows.").group(1) == "Santa receives a star for"
    assert answer.match("Santa received star for 1.")


# --- the extension files -----------------------------------------------------------------------------


def test_package_json_points_at_existing_files():
    package = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    assert "scripts" not in package and "dependencies" not in package  # no build step
    (language,) = package["contributes"]["languages"]
    assert language["extensions"] == [".gb"]
    assert (EXTENSION / language["configuration"]).is_file()
    (grammar,) = package["contributes"]["grammars"]
    assert grammar["scopeName"] == GRAMMAR["scopeName"]
    assert (EXTENSION / grammar["path"]).is_file()


def test_language_configuration():
    config = json.loads((EXTENSION / "language-configuration.json").read_text(encoding="utf-8"))
    assert config["comments"]["lineComment"] == "Note:"
    assert {"open": '"', "close": '"', "notIn": ["string"]} in config["autoClosingPairs"]
    increase = re.compile(config["indentationRules"]["increaseIndentPattern"])
    assert increase.match("    If x is 3:")
    assert increase.match("Part one:")
    assert not increase.match("    Let x be 3.")
    assert not increase.match("    Note: a list:")
    assert re.match(config["indentationRules"]["decreaseIndentPattern"], "        Otherwise:")
