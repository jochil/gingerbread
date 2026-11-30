"""Gingerbread lexer: source text -> sentences of tokens (see docs/SPEC.md, Grammar reference -> Lexing).

Rules beyond the spec, decided here:

* Every line's indentation must be a multiple of 4 spaces, continuation lines included.
* A continuation line must be indented further than the sentence's *first* line (not necessarily
  further than the line just before it), and that line must not end in ``.`` or ``:``.
* A ``.`` or ``:`` that is not the last token of a sentence is an error (one sentence per line).
  Inside a string both are ordinary characters.
* A sentence (other than a note) that ends in neither ``.`` nor ``:`` is an error.
* ``-`` directly followed by a digit is part of a negative INT when it starts the sentence or follows
  whitespace, ``(``, ``[``, ``{``, ``,`` or another operator symbol. So ``x -1`` lexes as WORD ``x``,
  INT ``-1`` (which no sentence form accepts): symbolic minus needs spaces on both sides (``x - 1``).
  A symbolic ``-`` glued to the end of a word, number or bracket (``3-4``, ``(a)-1``) is an error.
* Strings know the escapes ``\\"``, ``\\n`` and ``\\\\``; any other escape is an error.
  A string cannot span lines, not even continuation lines.
* A line starting with ``Note:`` (any case) is a note; notes may have continuation lines too.
* Each join is recorded in ``Sentence.joins``, so the parser can hint at a forgotten ``:`` when a
  joined sentence does not parse.
* Block structure (an indent after ``:``, no unexpected indent) is left to the parser, which sees
  ``Sentence.indent``.
"""

import re
from dataclasses import dataclass, field

from gingerbread.errors import GingerbreadError

STRING, INT, WORD, SYMBOL, END, OPEN = "STRING", "INT", "WORD", "SYMBOL", "END", "OPEN"


@dataclass
class Token:
    kind: str  # STRING, INT, WORD, SYMBOL, END or OPEN
    value: str | int  # lowercased word, int, decoded string, or the symbol itself
    text: str  # original spelling: "One" for INT 1, the quoted source for a string
    line: int
    col: int  # 1-based


@dataclass
class Sentence:
    line: int  # first line of the sentence
    indent: int  # level (0, 1, 2 ...)
    text: str  # original text, leading indentation stripped, continuation lines joined with one space
    tokens: list[Token] = field(default_factory=list)  # empty for notes
    opens_block: bool = False  # ended with ':'
    is_note: bool = False
    note: str | None = None  # for notes: the text after "Note:"
    col: int = 1  # column of the first character
    # where continuation lines were joined: (line number, index in `tokens` of its first token)
    joins: list[tuple[int, int]] = field(default_factory=list)


NUMBER_WORDS = {
    word: n
    for n, word in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())
}

# Longest first, so "**" wins over "*" and "<=" over "<".
SYMBOLS = ["**", "<=", ">=", "==", "!=", "=", "(", ")", "[", "]", "{", "}", ",", "+", "-", "*", "/", "%", "<", ">"]
_CLOSERS = {")", "]", "}"}

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*")
_NUMBER = re.compile(r"-?\d+(?:_\d+)*")
_ESCAPES = {'"': '"', "n": "\n", "\\": "\\"}

# --- Lemmas -----------------------------------------------------------------

# Statement verbs that may follow a narrator in -s or past form. `unwrap` is included so that
# `unwraps`/`unwrapped` lemmatise to it; the unwrap sentence still has the word `unwrapped`
# in its tokens (the lexer changes nothing), so the parser can match the keyword directly.
STATEMENT_VERBS = (
    "put take remove increase decrease multiply unpack swap count add rotate join show whisper "
    "search report let read go unwrap"
).split()

_IRREGULAR_PAST = {
    "took": "take", "found": "find", "wrote": "write", "put": "put", "read": "read",
    "let": "let", "went": "go", "swapped": "swap", "unwrapped": "unwrap",
}


def _regular_forms(verb: str) -> list[str]:
    """The -s form, plus the -ed/-d form unless the past tense is irregular."""
    if verb.endswith("y"):  # multiply
        return [verb[:-1] + "ies", verb[:-1] + "ied"]
    present = verb + "es" if verb.endswith(("s", "sh", "ch", "x", "o")) else verb + "s"
    if verb in _IRREGULAR_PAST.values():
        return [present]
    return [present, verb + "d" if verb.endswith("e") else verb + "ed"]


def _build_lemmas() -> dict[str, str]:
    lemmas = {}
    for verb in STATEMENT_VERBS:
        lemmas[verb] = verb
        for form in _regular_forms(verb):
            lemmas[form] = verb
    lemmas.update(_IRREGULAR_PAST)
    return lemmas


LEMMAS: dict[str, str] = _build_lemmas()


def lemma(word: str) -> str | None:
    """The imperative of a statement verb form (`increases` -> `increase`), or None."""
    return LEMMAS.get(word.lower())


# --- Lines ------------------------------------------------------------------


def lex(source: str) -> list[Sentence]:
    """Split source into sentences: indentation, continuation lines, notes, tokens."""
    sentences: list[Sentence] = []
    last_text = ""  # previous physical (non-blank) line
    for number, raw in enumerate(source.splitlines(), start=1):
        line = raw.rstrip()
        if not line:
            continue
        text = line.lstrip(" ")
        spaces = len(line) - len(text)
        if text[0].isspace():
            raise GingerbreadError(line=number, message="indent with spaces, not tabs", column=spaces + 1)
        if spaces % 4:
            raise GingerbreadError(line=number, message=f"indentation must be a multiple of 4 spaces, found {spaces}", column=1)
        indent = spaces // 4
        if sentences and indent > sentences[-1].indent and not last_text.endswith((".", ":")):
            current = sentences[-1]  # continuation line
            current.text += " " + text
            if current.is_note:
                current.note += " " + text
            else:
                current.joins.append((number, len(current.tokens)))
                current.tokens += _tokenize(text, number, spaces + 1)
        else:
            if sentences:
                _finish(sentences[-1])
            sentences.append(_start(text, number, indent, spaces + 1))
        last_text = text
    if sentences:
        _finish(sentences[-1])
    return sentences


def _start(text: str, line: int, indent: int, col: int) -> Sentence:
    if text[:5].lower() == "note:":
        return Sentence(line, indent, text, is_note=True, note=text[5:].strip(), col=col)
    return Sentence(line, indent, text, _tokenize(text, line, col), col=col)


def _finish(sentence: Sentence) -> None:
    """Check the punctuation once all continuation lines are in."""
    if sentence.is_note:
        return
    *body, last = sentence.tokens
    for token in body:
        if token.kind in (END, OPEN):
            raise GingerbreadError(
                line=token.line, column=token.col,
                message=f"'{token.text}' in the middle of a sentence; write one sentence per line",
            )
    if last.kind not in (END, OPEN):
        raise GingerbreadError(line=last.line, column=last.col + len(last.text), message="a sentence must end with '.' or ':'")
    sentence.opens_block = last.kind == OPEN


# --- Tokens -----------------------------------------------------------------


def _tokenize(text: str, line: int, col0: int) -> list[Token]:
    """Tokens of one physical line; `col0` is the column of text[0]."""
    tokens: list[Token] = []

    def error(message: str, at: int) -> GingerbreadError:
        return GingerbreadError(line=line, message=message, column=col0 + at)

    def add(kind: str, value: str | int, start: int, end: int) -> int:
        tokens.append(Token(kind, value, text[start:end], line, col0 + start))
        return end

    i = 0
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch == '"':
            value, end = _string(text, i, error)
            i = add(STRING, value, i, end)
        elif ch.isdigit() or (ch == "-" and text[i + 1 : i + 2].isdigit() and _negative_ok(text, i, tokens)):
            end = _NUMBER.match(text, i).end()
            if end < len(text) and (text[end].isalnum() or text[end] == "_"):
                raise error(f"'{text[i:end + 1]}' is neither a number nor a name (names start with a letter)", i)
            i = add(INT, int(text[i:end]), i, end)
        elif ch.isalpha():
            end = _WORD.match(text, i).end()
            word = text[i:end].lower()
            i = add(INT, NUMBER_WORDS[word], i, end) if word in NUMBER_WORDS else add(WORD, word, i, end)
        elif ch == ".":
            i = add(END, ".", i, i + 1)
        elif ch == ":":
            i = add(OPEN, ":", i, i + 1)
        else:
            symbol = next((s for s in SYMBOLS if text.startswith(s, i)), None)
            if symbol is None:
                raise error(f"unexpected character '{ch}'", i)
            if symbol == "-" and i > 0 and (text[i - 1].isalnum() or text[i - 1] in _CLOSERS):
                raise error("put spaces around a minus ('a - b'); 'a-b' would be a name", i)
            i = add(SYMBOL, symbol, i, i + len(symbol))
    return tokens


def _negative_ok(text: str, i: int, tokens: list[Token]) -> bool:
    """May the '-' at text[i] start a negative literal?"""
    if i == 0 or text[i - 1].isspace():
        return True
    return bool(tokens) and tokens[-1].kind == SYMBOL and tokens[-1].value not in _CLOSERS


def _string(text: str, start: int, error) -> tuple[str, int]:
    """Decode the string literal at text[start]; return (value, index after the closing quote)."""
    out = []
    i = start + 1
    while i < len(text):
        ch = text[i]
        if ch == '"':
            return "".join(out), i + 1
        if ch == "\\":
            esc = text[i + 1 : i + 2]
            if esc not in _ESCAPES:
                raise error(f"unknown escape '\\{esc}' in a string (use \\\", \\n or \\\\)", i)
            out.append(_ESCAPES[esc])
            i += 2
        else:
            out.append(ch)
            i += 1
    raise error("string is not closed with '\"' on this line", start)
