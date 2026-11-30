"""Build syntaxes/gingerbread.tmLanguage.json from the Gingerbread vocabulary.

The keyword lists come from the language itself (`gingerbread.parser.RESERVED`, the kind words, the
directions, the corners, the narrators, the number words and the statement verb forms), so the grammar
cannot drift from the parser. `tests/test_vscode_grammar.py` checks that the committed JSON equals what
this script generates now.

    uv run python editors/vscode-gingerbread/generate.py          # rewrite the grammar
    uv run python editors/vscode-gingerbread/generate.py --check  # exit 1 if it is out of date

Standard library only (plus the gingerbread package from this repository).
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from gingerbread import ast as A  # noqa: E402
from gingerbread.lexer import LEMMAS, NUMBER_WORDS  # noqa: E402
from gingerbread.parser import KIND_WORDS, NARRATORS, RESERVED  # noqa: E402

GRAMMAR_PATH = HERE / "syntaxes" / "gingerbread.tmLanguage.json"

# Reserved words with a more specific scope than `keyword.other`. Each must be reserved
# (checked below), so a word dropped from the language fails generation instead of lingering here.
CONTROL_WORDS = frozenset("if otherwise while until repeat stop skip report for each every part".split())
OPERATOR_WORDS = frozenset("plus minus times divided exactly modulo power and or not".split())
CONSTANT_WORDS = frozenset("yes no nice naughty nothing".split())
ARTICLE_WORDS = frozenset({"the"})

KIND_NAMES = frozenset(KIND_WORDS) | {A.Kind.ROADS.value}
DIRECTION_NAMES = frozenset(A.DIRECTIONS)
CORNER_NAMES = frozenset(A.CORNERS)

#: A word boundary that treats inner hyphens as part of the word (`next-beams` is one name).
BEFORE = r"(?<![A-Za-z0-9-])"
AFTER = r"(?![A-Za-z0-9-])"
_WORD = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def words(group: frozenset[str] | set[str]) -> str:
    """A case-insensitive alternation of whole words, longest first (deterministic order)."""
    bad = sorted(w for w in group if not _WORD.fullmatch(w))
    if bad:
        raise ValueError(f"not plain words: {bad}")
    return "(?i:" + "|".join(sorted(group, key=lambda w: (-len(w), w))) + ")"


def whole(group: frozenset[str] | set[str]) -> str:
    return BEFORE + words(group) + AFTER


def categories() -> dict[str, frozenset[str]]:
    """Scope name -> words. Together they cover every reserved word except the narrators."""
    for name, group in [
        ("CONTROL_WORDS", CONTROL_WORDS),
        ("OPERATOR_WORDS", OPERATOR_WORDS),
        ("CONSTANT_WORDS", CONSTANT_WORDS),
        ("ARTICLE_WORDS", ARTICLE_WORDS),
    ]:
        missing = sorted(group - RESERVED)
        if missing:
            raise ValueError(f"{name} has words that are not reserved: {missing}")
    special = CONTROL_WORDS | OPERATOR_WORDS | CONSTANT_WORDS | ARTICLE_WORDS
    plain = RESERVED - special - KIND_NAMES - DIRECTION_NAMES - NARRATORS
    return {
        "keyword.control.gingerbread": CONTROL_WORDS,
        "keyword.operator.word.gingerbread": OPERATOR_WORDS,
        "constant.language.gingerbread": CONSTANT_WORDS,
        "keyword.other.article.gingerbread": ARTICLE_WORDS,
        "keyword.other.gingerbread": frozenset(plain),
    }


def build_grammar() -> dict:
    narrator = r"(?:(?i:the|a|an)\s+)?" + words(NARRATORS)
    patterns = {
        "note": {
            "comment": "`Note:` starts a note; lines indented further continue it.",
            "name": "comment.line.note.gingerbread",
            "begin": r"^(\s*)((?i:note))(:)",
            "beginCaptures": {"3": {"name": "punctuation.definition.comment.gingerbread"}},
            "end": r"^(?!\1\s+\S)",
        },
        "answer": {
            "comment": "The answer sentence: `Santa receives a star for X.`",
            "match": r"^\s*((?:(?i:the)\s+)?(?i:santa)\s+(?i:receives|received)\s+(?:(?i:a)\s+)?(?i:star)\s+(?i:for))"
            + AFTER,
            "captures": {"1": {"name": "keyword.control.answer.gingerbread"}},
        },
        "narrator": {
            "comment": "A narrator at the start of a sentence is decoration: dim it, keep the verb.",
            "match": r"^\s*(" + narrator + r")\s+(" + words(set(LEMMAS)) + ")" + AFTER,
            "captures": {
                "1": {"name": "comment.other.narrator.gingerbread"},
                "2": {"name": "keyword.other.verb.gingerbread"},
            },
        },
        "string": {
            "name": "string.quoted.double.gingerbread",
            "begin": '"',
            "beginCaptures": {"0": {"name": "punctuation.definition.string.begin.gingerbread"}},
            "end": '"|$',
            "endCaptures": {"0": {"name": "punctuation.definition.string.end.gingerbread"}},
            "patterns": [
                {"name": "constant.character.escape.gingerbread", "match": r'\\["n\\]'},
                {"name": "invalid.illegal.escape.gingerbread", "match": r"\\."},
                {
                    "comment": "A pattern placeholder: `{name}`, or `{_}` to match without binding.",
                    "name": "variable.other.placeholder.gingerbread",
                    "match": r"(\{)([a-z][a-z0-9]*(?:-[a-z0-9]+)*|_)(\})",
                    "captures": {
                        "1": {"name": "punctuation.definition.placeholder.begin.gingerbread"},
                        "3": {"name": "punctuation.definition.placeholder.end.gingerbread"},
                    },
                },
            ],
        },
        "number": {
            "patterns": [
                {"name": "constant.numeric.integer.gingerbread", "match": BEFORE + r"-?\d+(?:_\d+)*" + AFTER},
                {"name": "constant.numeric.word.gingerbread", "match": whole(set(NUMBER_WORDS))},
            ]
        },
        "kind": {"name": "storage.type.kind.gingerbread", "match": whole(KIND_NAMES)},
        "direction": {
            "patterns": [
                {"name": "constant.language.corner.gingerbread", "match": whole(CORNER_NAMES)},
                {"name": "constant.language.direction.gingerbread", "match": whole(DIRECTION_NAMES)},
            ]
        },
        "keyword": {"patterns": [{"name": scope, "match": whole(group)} for scope, group in categories().items()]},
        "operator": {
            "comment": "A `-` touching a letter or digit is part of a name or a negative number, not minus.",
            "name": "keyword.operator.symbol.gingerbread",
            "match": r"\*\*|==|!=|<=|>=|(?<![A-Za-z0-9])-(?![A-Za-z0-9])|[+*/%<>=]",
        },
        "punctuation": {
            "patterns": [
                {"name": "punctuation.separator.comma.gingerbread", "match": ","},
                {"name": "punctuation.terminator.sentence.gingerbread", "match": r"[.:]"},
            ]
        },
    }
    return {
        "$schema": "https://raw.githubusercontent.com/martinring/tmlanguage/master/tmlanguage.json",
        "comment": "Generated by editors/vscode-gingerbread/generate.py; do not edit by hand.",
        "name": "Gingerbread",
        "scopeName": "source.gingerbread",
        "fileTypes": ["gb"],
        "patterns": [{"include": f"#{key}"} for key in patterns],
        "repository": patterns,
    }


def render() -> str:
    return json.dumps(build_grammar(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        current = GRAMMAR_PATH.read_text(encoding="utf-8") if GRAMMAR_PATH.exists() else ""
        if current != text:
            print(f"{GRAMMAR_PATH} is out of date; run generate.py", file=sys.stderr)
            return 1
        return 0
    GRAMMAR_PATH.parent.mkdir(parents=True, exist_ok=True)
    GRAMMAR_PATH.write_text(text, encoding="utf-8")
    print(f"wrote {GRAMMAR_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
