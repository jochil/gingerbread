"""Gingerbread parser: the lexer's sentences -> `ast.Program` (see docs/SPEC.md, Grammar reference).

A hand-written, line-oriented recursive-descent parser in two passes:

1. `_collect_recipes` reads every top-level recipe header (`To WORDS prep params:`), so a recipe may be
   called before it is defined.
2. `_Parser` parses everything. Each sentence is tried against the statement forms in the fixed
   priority order `STATEMENT_FORMS`; the first form that matches the whole sentence wins. With
   `parse(..., check_unique=True)` every form is tried and more than one match is an AssertionError
   (the "exactly one parse" property the grammar tests run on every positive sentence).

Expressions use precedence climbing over the 10 levels of the spec; multi-word operators
(`is at least`, `divided exactly by`, `paired with` ...) are matched as one operator.

How a sentence is matched (spec: Design principles 2-3, Ambiguity rules):

* A leading `then` is always skipped.
* A narrator (`the elves`, `santa`, `the historian`, `rudolph`, `they`, `we`) is stripped only when a
  statement verb follows; that verb is then mapped through `lexer.LEMMAS` (`took` -> `take`). If the
  stripped sentence matches no form but the unstripped one does, the unstripped parse wins.
* Articles (`the`, `a`, `an`) are skipped only at the ART spots of the EBNF and inside fixed phrases
  (`the size of`, `a copy of`, `at the front of`, `a star` ...). In a NAME slot `a` and `an` are names.
* A form that does not match raises `_Fail` with the token position it reached. If no form matches,
  the failure that got furthest becomes the `GingerbreadError` (ties: the earlier form wins). Its
  `suggestions` are the closest templates of `FORM_TEMPLATES` (see `suggest`, spec: Design principle 9).
"""

from __future__ import annotations

import difflib
import functools
from collections.abc import Callable
from dataclasses import dataclass, replace

from gingerbread import ast as A
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import INT, OPEN, STRING, SYMBOL, WORD, Sentence, Token, lemma, lex

# --- vocabulary ----------------------------------------------------------------------------------

ARTICLES = frozenset({"the", "a", "an"})

#: Narrator words; each may be preceded by an article ("the elves", "elves", "the historian").
NARRATORS = frozenset({"elves", "historian", "santa", "rudolph", "they", "we"})

KIND_WORDS: dict[str, A.Kind] = {k.value: k for k in A.Kind if k not in (A.Kind.UNKNOWN, A.Kind.ROADS)}

#: Spec, Grammar reference -> Reserved words (the explicit list), plus the kind names, the direction
#: constants and the narrator words. Decision: `the` is reserved too (it is never a name); `a`, `an`
#: and `i` are ordinary names.
RESERVED = (
    frozenset(
        (
            "is called now let be not in and or plus minus times divided exactly by modulo to power of at "
            "from with for each every where if otherwise while until repeat stop skip report put into take "
            "remove increase decrease multiply unpack swap search starting go costs only avoiding guessing "
            "remembering part santa receives star whisper show yes no nice naughty nothing it count add "
            "rotate join holds default priority front back top total size first last rest turned left right "
            "around items length match matches read as below down the"
        ).split()
    )
    | frozenset(KIND_WORDS)
    | {"roads"}
    | A.DIRECTIONS
    | NARRATORS
)

_COMPARE_SYMBOLS = {"==": "eq", "!=": "ne", "<": "lt", ">": "gt", "<=": "le", ">=": "ge"}
_BOOLS = {"yes": True, "nice": True, "no": False, "naughty": False}


# --- cursor --------------------------------------------------------------------------------------


class _Fail(Exception):
    """A form does not match. `pos` is how far it got (-1: its first words did not match)."""

    def __init__(self, pos: int, message: str, token: Token | None = None):
        super().__init__(message)
        self.pos = pos
        self.message = message
        self.token = token


@dataclass
class _Ctx:
    """The sentence being parsed: positions for the nodes, and whether it ends in ':'."""

    line: int
    sentence: str
    opens_block: bool
    last: Token  # the final '.' or ':' (for error columns at the end of the sentence)

    @property
    def pos(self) -> dict:
        return {"line": self.line, "sentence": self.sentence}


class _Cursor:
    """Position in the tokens of one sentence (without its final '.'/':'), limited to [i, end)."""

    def __init__(self, toks: list[Token], ctx: _Ctx, i: int = 0, end: int | None = None):
        self.toks = toks
        self.ctx = ctx
        self.i = i
        self.end = len(toks) if end is None else end

    @property
    def pos(self) -> dict:
        return self.ctx.pos

    def peek(self, k: int = 0) -> Token | None:
        j = self.i + k
        return self.toks[j] if 0 <= j < self.end else None

    def word(self, k: int = 0) -> str | None:
        t = self.peek(k)
        return t.value if t is not None and t.kind == WORD else None

    def sym(self, symbol: str, k: int = 0) -> bool:
        t = self.peek(k)
        return t is not None and t.kind == SYMBOL and t.value == symbol

    def at(self, *words: str, k: int = 0) -> bool:
        return all(self.word(k + n) == w for n, w in enumerate(words))

    def accept(self, *words: str) -> bool:
        if self.at(*words):
            self.i += len(words)
            return True
        return False

    def accept_sym(self, symbol: str) -> bool:
        if self.sym(symbol):
            self.i += 1
            return True
        return False

    def accept_article(self) -> bool:
        if self.word() in ARTICLES:
            self.i += 1
            return True
        return False

    def at_end(self) -> bool:
        return self.i >= self.end

    def found(self) -> str:
        t = self.peek()
        return "the end of the sentence" if t is None else f"'{t.text}'"

    def fail(self, message: str):
        raise _Fail(self.i, message, self.peek())

    def need(self, *words: str) -> None:
        """The words that identify a form: if they are missing, the form does not apply at all."""
        if not self.accept(*words):
            raise _Fail(-1, "")

    def expect(self, *words: str, after: str = "") -> None:
        if not self.accept(*words):
            where = f" {after}" if after else ""
            self.fail(f"expected '{' '.join(words)}'{where}, found {self.found()}")

    def expect_sym(self, symbol: str, after: str = "") -> None:
        if not self.accept_sym(symbol):
            where = f" {after}" if after else ""
            self.fail(f"expected '{symbol}'{where}, found {self.found()}")

    def sub(self, end: int) -> _Cursor:
        return _Cursor(self.toks, self.ctx, self.i, end)

    def find(self, *words: str) -> int | None:
        """Index of the first occurrence of the word sequence outside brackets, from here on."""
        depth = 0
        for j in range(self.i, self.end):
            t = self.toks[j]
            if t.kind == SYMBOL and t.value in "([{":
                depth += 1
            elif t.kind == SYMBOL and t.value in ")]}":
                depth -= 1
            elif depth == 0 and self.at(*words, k=j - self.i):
                return j
        return None


@dataclass
class _Opener:
    """A sentence ending in ':' that matched a block form; `build` makes the node from the block."""

    tag: str  # "if", "otherwise_if", "otherwise", "part", "recipe" or "block"
    build: Callable[[tuple], A.Node]


@dataclass(frozen=True)
class _RecipeHeader:
    words: tuple[str, ...]
    prep: str
    params: tuple[A.Param, ...]
    remembering: bool


# --- public API ----------------------------------------------------------------------------------


def parse(sentences: list[Sentence], *, check_unique: bool = False) -> A.Program:
    """Parse the lexer's sentences into a Program. Raises GingerbreadError on the first problem.

    `check_unique` (debug): try every statement form on every sentence and raise AssertionError if
    more than one matches.
    """
    recipes = _collect_recipes(sentences)
    return _Parser(recipes, check_unique).program(sentences)


def _collect_recipes(sentences: list[Sentence]) -> dict[tuple[tuple[str, ...], str], int]:
    """Pass 1: every top-level recipe header -> number of parameters, keyed by (name words, prep).

    Headers that do not parse are skipped here; pass 2 reports them. A header whose name breaks a
    rule of `recipe_name_problem` is an error at once, so it is reported at its own line even when
    a call comes first.
    """
    found: dict[tuple[tuple[str, ...], str], int] = {}
    parser = _Parser({}, False)
    for s in sentences:
        if s.indent or s.is_note or not s.opens_block or s.tokens[0].value != "to":
            continue
        c = _Cursor(s.tokens[:-1], _Ctx(s.line, s.text, True, s.tokens[-1]))
        try:
            header = parser.recipe_header(c)
        except _Fail:
            continue
        problem = recipe_name_problem(header.words, header.prep)
        if problem is not None:
            err = _error(s.line, problem, s.tokens[1])
            new = suggest_recipe_name(header.words, header.prep)
            if new is not None:
                rest = s.text.split()[1 + len(header.words) :]
                err.suggestions = [" ".join(["To", *new, *rest])]
            raise err
        found[(header.words, header.prep)] = len(header.params)
    return found


# --- recipe names (spec: Usage manual -> Recipes) ------------------------------------------------

#: Reserved words a recipe name may still use. `count` only starts `Count X in NAME.` (`in` is never a
#: recipe preposition) and the value form `the count of` (rule 2 rejects a name `count` before
#: `of`); `holds` only follows `called NAME` in a create sentence. Both are in the spec's and the
#: manual's own recipe names (`count paths from`, `winning holds for`).
RECIPE_NAME_RESERVED_OK = frozenset({"count", "holds"})


def _forbidden_name_word(word: str) -> str | None:
    """Why `word` cannot be part of a recipe name (rule 1), or None."""
    if word in ARTICLES:
        return "an article"
    if word in KIND_WORDS or word == "roads":
        return "a kind word"
    if word in A.DIRECTIONS:
        return "a direction"
    if word in A.CORNERS:
        return "a corner"
    if word in RESERVED and word not in RECIPE_NAME_RESERVED_OK:
        return "a reserved word"
    return None


def _clashing_head(words: tuple[str, ...], prep: str) -> tuple[str, ...] | None:
    """The value-form head that `WORDS prep` equals, starts, or starts with (rule 2), or None.

    The heads are VALUE_HEADS plus the kind phrase `map of roads`.
    """
    call = (*words, prep)
    heads = [head for head, _ in VALUE_HEADS] + [("map", "of", "roads")]
    clashes = [head for head in heads if head[: len(call)] == call[: len(head)]]
    return call if call in clashes else next(iter(clashes), None)  # the equal head first


def recipe_name_problem(words: tuple[str, ...], prep: str) -> str | None:
    """The rule a recipe name `WORDS prep` breaks, as an error message, or None.

    1. No word of the name is an article, a kind word, a direction, a corner or a reserved word
       (except RECIPE_NAME_RESERVED_OK).
    2. `WORDS prep` and a value-form head (VALUE_HEADS) may not start the same way: either the call
       would hide the value form (`sum of xs`, `size of xs`) or the two would differ only by `the`
       (`height of xs` vs `the height of xs`).
    """
    name = " ".join(words)
    for w in words:
        why = _forbidden_name_word(w)
        if why is not None:
            return f"the recipe name '{name}' uses '{w}', which is {why}; a recipe name needs other words"
    head = _clashing_head(words, prep)
    if head is None:
        return None
    form = " ".join(head)
    if head in ARTICLE_OPTIONAL_HEADS or head == ("map", "of", "roads"):
        effect = f"a call '{name} {prep} …' would hide the value form '{form} …'"
    else:
        effect = f"'{name} {prep} …' and the value form 'the {form} …' would differ only by 'the'"
    return f"the recipe name '{name} {prep}' clashes with the value form '{form}': {effect}; choose another name"


#: Replacements the name suggestion tries for a kind word.
_KIND_SYNONYMS = {"span": "range", "list": "row", "sack": "bag", "ledger": "book", "tally": "counts"}


def suggest_recipe_name(words: tuple[str, ...], prep: str) -> tuple[str, ...] | None:
    """A name close to `words` that `recipe_name_problem` accepts, or None.

    Tried in order: kind words swapped for a synonym, the name without its forbidden words, `find`
    before that, and every forbidden word (articles dropped) prefixed with `my-` (`my-north of p`).
    """
    kept = tuple(w for w in words if _forbidden_name_word(w) is None)
    prefixed = tuple(w if _forbidden_name_word(w) is None else f"my-{w}" for w in words if w not in ARTICLES)
    candidates = [
        tuple(_KIND_SYNONYMS.get(w, w) for w in words),
        kept,
        ("find", *kept) if kept else (),
        prefixed,
    ]
    for new in candidates:
        if new and new != words and recipe_name_problem(new, prep) is None:
            return new
    return None


def _error(line: int, message: str, token: Token | None = None) -> GingerbreadError:
    return GingerbreadError(line=line, message=message, column=token.col if token else None)


# --- the parser ----------------------------------------------------------------------------------


class _Parser:
    def __init__(self, recipes: dict[tuple[tuple[str, ...], str], int], check_unique: bool):
        # longest recipe name first, so the longest known name wins
        self.recipes = sorted(recipes.items(), key=lambda item: -len(item[0][0]))
        self.check_unique = check_unique
        self.in_next_states = False  # inside a `The next states are:` block: `Go to` is allowed

    # --- program and blocks ----------------------------------------------------------------------

    def program(self, sentences: list[Sentence]) -> A.Program:
        header: A.Header | None = None
        shared: list[A.Stmt] = []
        recipes: list[A.Recipe] = []
        parts: list[A.Part] = []
        seen_statement = False
        i = 0
        while i < len(sentences):
            s = sentences[i]
            if s.indent != 0:
                raise _error(s.line, "this line is indented, but no sentence ending in ':' comes before it")
            node, i = self.statement(sentences, i, 0)
            if isinstance(node, A.Header):
                if seen_statement or header is not None:
                    raise _error(s.line, "'This is the tale of day N, YEAR.' must be the first sentence")
                header = node
                continue
            if not isinstance(node, A.Note):
                seen_statement = True
            if isinstance(node, A.Part):
                if any(p.number == node.number for p in parts):
                    raise _error(s.line, f"there is already a part {node.number}")
                parts.append(node)
            elif isinstance(node, A.Recipe):
                recipes.append(node)
            else:
                if isinstance(node, A.Unwrap) and any(isinstance(x, A.Unwrap) for x in shared):
                    raise _error(s.line, "the gifts are already unwrapped; unwrap them only once")
                shared.append(node)
        return A.Program(header, tuple(shared), tuple(recipes), tuple(parts), line=1, sentence="")

    def block(self, sentences: list[Sentence], i: int, indent: int) -> tuple[tuple[A.Stmt, ...], int]:
        """The statements at `indent`, starting at sentences[i], up to the first shallower line."""
        body: list[A.Stmt] = []
        while i < len(sentences) and sentences[i].indent >= indent:
            s = sentences[i]
            if s.indent > indent:
                raise _error(s.line, "this line is indented further than the block it is in")
            node, i = self.statement(sentences, i, indent)
            if isinstance(node, (A.Header, A.Part, A.Recipe, A.Unwrap)):
                what = {
                    A.Header: "The header 'This is the tale …'",
                    A.Part: "A part",
                    A.Recipe: "A recipe ('To …:')",
                    A.Unwrap: "Unwrapping the gifts",
                }[type(node)]
                raise _error(s.line, f"{what} belongs at the top level, not inside a block")
            body.append(node)
        return tuple(body), i

    def statement(self, sentences: list[Sentence], i: int, indent: int) -> tuple[A.Node, int]:
        """Parse sentences[i] (with its block, and for `If` the `Otherwise` branches that follow)."""
        s = sentences[i]
        if s.is_note:
            return A.Note(s.note or "", line=s.line, sentence=s.text), i + 1
        result = self.sentence(s)
        if isinstance(result, A.GoTo) and not self.in_next_states:
            raise _error(s.line, "'Go to …' only belongs inside a 'The next states are:' block of a Search")
        if isinstance(result, A.SearchState):
            raise _error(s.line, "'A state is …' is only valid as the first line of a Search block")
        if type(result) in _SEARCH_ORDER or (isinstance(result, _Opener) and result.tag == "next_states"):
            label = _search_label(result)
            raise _error(s.line, f"{label} only belongs directly inside a 'Search … called NAME:' block")
        if not isinstance(result, _Opener):
            return result, i + 1
        if result.tag in ("otherwise", "otherwise_if"):
            raise _error(s.line, "'Otherwise' must follow an 'If' block at the same indentation")
        if result.tag == "search":
            return self.search_body(sentences, i, indent, result)
        body, i = self.body(sentences, i, indent)
        if result.tag != "if":
            return result.build(body), i
        branches = [result.build(body)]
        otherwise = None
        while otherwise is None and i < len(sentences) and sentences[i].indent == indent:
            nxt = sentences[i]
            if nxt.is_note or not _starts_with_otherwise(nxt):
                break
            more = self.sentence(nxt)
            body, i = self.body(sentences, i, indent)
            if more.tag == "otherwise":
                otherwise = more.build(body)
            else:
                branches.append(more.build(body))
        first = branches[0]
        return A.If(tuple(branches), otherwise, line=first.line, sentence=first.sentence), i

    def body(self, sentences: list[Sentence], i: int, indent: int) -> tuple[tuple[A.Stmt, ...], int]:
        """The block after the opener sentences[i]."""
        s = sentences[i]
        j = i + 1
        if j >= len(sentences) or sentences[j].indent <= indent:
            raise _error(s.line, "a sentence ending in ':' must be followed by a block indented 4 more spaces")
        if sentences[j].indent > indent + 1:
            raise _error(sentences[j].line, "this block is indented too far (use 4 more spaces than the line above)")
        return self.block(sentences, j, indent + 1)

    def search_body(self, sentences: list[Sentence], i: int, indent: int, opener: _Opener) -> tuple[A.Search, int]:
        """The body of the Search opener sentences[i]: only the search sub-sentences, in the fixed
        order of `_SEARCH_ORDER`, each at most once except `Starting from`; `Note:` lines anywhere."""
        s = sentences[i]
        j = i + 1
        if j >= len(sentences) or sentences[j].indent <= indent:
            raise _error(s.line, "a sentence ending in ':' must be followed by a block indented 4 more spaces")
        inner = indent + 1
        parts: dict[str, object] = {}
        starts: list[A.SearchStart] = []
        notes: list[A.Note] = []
        last = -1  # position in _SEARCH_ORDER of the last sub-sentence
        first = True
        while j < len(sentences) and sentences[j].indent >= inner:
            sub = sentences[j]
            if sub.indent > inner:
                raise _error(sub.line, "this line is indented further than the block it is in")
            if sub.is_note:
                notes.append(A.Note(sub.note or "", line=sub.line, sentence=sub.text))
                j += 1
                continue
            result = self.sentence(sub)
            key = "next_states" if isinstance(result, _Opener) and result.tag == "next_states" else type(result)
            if key not in _SEARCH_ORDER:
                if isinstance(result, A.GoTo):
                    raise _error(sub.line, "'Go to …' only belongs inside the 'The next states are:' block")
                raise _error(
                    sub.line,
                    "only the search sentences (A state is, Starting from, The next states are, Every step "
                    "costs, Only where, Avoiding, Stop when, Guessing by, Remembering the path) can stand "
                    "directly inside a Search block",
                )
            order = _SEARCH_ORDER[key]
            label = _search_label(result)
            if key is A.SearchState and not first:
                raise _error(sub.line, "'A state is …' must be the first line of the Search block")
            if order < last:
                raise _error(
                    sub.line,
                    f"{label} is out of order; a Search block lists its sentences in this order: A state is, "
                    "Starting from, The next states are, Every step costs, Only where, Avoiding, Stop when, "
                    "Guessing by, Remembering the path",
                )
            if order == last and key is not A.SearchStart:
                raise _error(sub.line, f"a Search block has only one {label}")
            last = order
            first = False
            if key == "next_states":
                outer, self.in_next_states = self.in_next_states, True
                try:
                    body, j = self.body(sentences, j, inner)
                finally:
                    self.in_next_states = outer
                parts["next_states"] = result.build(body)
                continue
            j += 1
            if key is A.SearchStart:
                starts.append(result)
            else:
                parts[_SEARCH_FIELDS[key]] = result
        if not starts:
            raise _error(s.line, "a Search needs at least one 'Starting from …' line")
        search = opener.build(())
        return replace(search, starts=tuple(starts), notes=tuple(notes), **parts), j

    # --- one sentence: then, narrators, forms ----------------------------------------------------

    def sentence(self, s: Sentence) -> A.Node | _Opener:
        try:
            return self.joined_sentence(s)
        except GingerbreadError:
            hint = self.colon_hint(s)
            if hint is None:
                raise
            raise hint from None

    def colon_hint(self, s: Sentence) -> GingerbreadError | None:
        """A block opener without its ':' (`If x is 3` above an indented `Stop.`) makes the lexer join
        the deeper line as a continuation line. If the failed sentence `s` has such a join and its
        first physical line parses as a block opener once a ':' is added, return the error that says
        so; otherwise None."""
        if not s.joins:
            return None
        joined_at, k = s.joins[0]
        head = s.tokens[:k]
        last = head[-1]
        colon = Token(OPEN, ":", ":", last.line, last.col + len(last.text))
        text = " ".join(t.text for t in head) + ":"
        try:
            opener = self.joined_sentence(Sentence(s.line, s.indent, text, [*head, colon], opens_block=True, col=s.col))
        except GingerbreadError:
            return None
        if not isinstance(opener, _Opener):
            return None
        message = f"this sentence continues on line {joined_at}; did you forget ':' at the end of line {s.line}?"
        return GingerbreadError(line=s.line, message=message, column=colon.col)

    def joined_sentence(self, s: Sentence) -> A.Node | _Opener:
        """Parse one sentence (continuation lines already joined by the lexer)."""
        toks = s.tokens[:-1]
        ctx = _Ctx(s.line, s.text, s.opens_block, s.tokens[-1])
        if toks and toks[0].kind == WORD and toks[0].value == "then":
            toks = toks[1:]
        n = _narrator_length(toks)
        if n and n < len(toks) and toks[n].kind == WORD and lemma(toks[n].value):
            verb = toks[n]
            stripped = [Token(WORD, lemma(verb.value), verb.text, verb.line, verb.col), *toks[n + 1 :]]
            try:
                return self.forms(stripped, ctx)
            except GingerbreadError as stripped_error:
                try:
                    return self.forms(toks, ctx)
                except GingerbreadError:
                    raise stripped_error from None
        return self.forms(toks, ctx)

    def forms(self, toks: list[Token], ctx: _Ctx) -> A.Node | _Opener:
        """Try the statement forms in priority order on the whole sentence."""
        failures: list[_Fail] = []
        matches: list[tuple[str, A.Node | _Opener]] = []
        for name in STATEMENT_FORMS:
            c = _Cursor(toks, ctx)
            try:
                node = getattr(self, "s_" + name)(c)
            except _Fail as failure:
                failures.append(failure)
                continue
            if not self.check_unique:
                return node
            matches.append((name, node))
        if matches:
            assert len(matches) == 1, f"line {ctx.line}: {ctx.sentence!r} matches {[m[0] for m in matches]}"
            return matches[0][1]
        best = max(failures, key=lambda f: f.pos)
        if not toks:
            raise _error(ctx.line, "this sentence is empty", ctx.last)
        if best.pos < 0:
            err = _error(ctx.line, f'I don\'t understand "{ctx.sentence}"', toks[0])
        else:
            err = _error(ctx.line, best.message, best.token or ctx.last)
        err.suggestions = suggest(toks, ctx.opens_block, has_recipes=bool(self.recipes))
        raise err

    # --- shared pieces ---------------------------------------------------------------------------

    def unexpected(self, c: _Cursor):
        """Fail on a token that no rule expects here."""
        if c.at("for", "each"):
            c.fail(
                "a generator needs parentheses, e.g. '(EXPR for each NAME in VALUES)', unless it is "
                "'the sum|product|least|greatest|list|set of EXPR for each NAME in VALUES'"
            )
        prev = c.word(-1)
        if prev is not None and c.word(-2) not in ARTICLES:
            for words, _ in VALUE_HEADS:
                if len(words) > 1 and words[0] == prev and words not in ARTICLE_OPTIONAL_HEADS and c.at(*words[1:]):
                    c.fail(
                        f"unexpected {c.found()} here: '{prev}' is read as a name; "
                        f"for the value form write 'the {' '.join(words)} …'"
                    )
        c.fail(f"unexpected {c.found()} here")

    def end(self, c: _Cursor) -> None:
        """The form is complete: nothing may follow, and the sentence must end with '.'."""
        if not c.at_end():
            self.unexpected(c)
        if c.ctx.opens_block:
            raise _Fail(c.end, "this sentence does not open a block; end it with '.' instead of ':'", c.ctx.last)

    def open(self, c: _Cursor) -> None:
        """The form is complete and opens a block: it must end with ':'."""
        if not c.at_end():
            self.unexpected(c)
        if not c.ctx.opens_block:
            raise _Fail(c.end, "this sentence opens a block; end it with ':' and indent the lines below", c.ctx.last)

    def name(self, c: _Cursor) -> str:
        """A NAME slot (articles `a`/`an` are ordinary names here)."""
        t = c.peek()
        if t is None or t.kind != WORD:
            c.fail(f"expected a name, found {c.found()}")
        if t.value in RESERVED:
            c.fail(f"'{t.text}' is a reserved word and cannot be a name")
        c.i += 1
        return t.value

    def article_name(self, c: _Cursor) -> str:
        """A NAME slot of Take, where the spec's own example has articles ("took a place from the
        queue"). An article is skipped only when a name follows it, so `Take a from q.` binds `a`."""
        nxt = c.word(1)
        if c.word() in ARTICLES and nxt is not None and nxt not in RESERVED:
            c.i += 1
        return self.name(c)

    def names(self, c: _Cursor) -> tuple[str, ...]:
        """`NAME {, NAME} [and NAME]`"""
        result = [self.name(c)]
        while c.accept_sym(","):
            result.append(self.name(c))
        if c.accept("and"):
            result.append(self.name(c))
        return tuple(result)

    def loop_names(self, c: _Cursor) -> tuple[str, ...]:
        """`NAME [and NAME]` (loop and generator variables)."""
        first = self.name(c)
        if c.accept("and"):
            return first, self.name(c)
        return (first,)

    def whole(self, c: _Cursor, end: int, parse: Callable[[_Cursor], A.Expr]) -> A.Expr:
        """Parse tokens [c.i, end) completely with `parse`; continue after them."""
        sub = c.sub(end)
        node = parse(sub)
        if not sub.at_end():
            self.unexpected(sub)
        c.i = end
        return node

    def exprlist(self, c: _Cursor) -> tuple[A.Expr, ...]:
        """`EXPR {, EXPR}`"""
        items = [self.expr(c)]
        while c.accept_sym(","):
            items.append(self.expr(c))
        return tuple(items)

    def int_value(self, c: _Cursor, what: str) -> int:
        t = c.peek()
        if t is None or t.kind != INT:
            c.fail(f"expected {what}, found {c.found()}")
        c.i += 1
        return t.value

    def string_value(self, c: _Cursor, what: str) -> str:
        t = c.peek()
        if t is None or t.kind != STRING:
            c.fail(f"expected {what} in double quotes, found {c.found()}")
        c.i += 1
        return t.value

    def kind_follows(self, c: _Cursor, k: int = 0) -> bool:
        """Does `[ART] KIND` start at c.i + k?"""
        if c.word(k) in ARTICLES:
            k += 1
        return c.word(k) in KIND_WORDS or c.at("map", "of", "roads", k=k)

    def kind(self, c: _Cursor) -> A.Kind:
        """`[ART] KIND` (`list`, `stocking`, … or `map of roads`)."""
        c.accept_article()
        if c.accept("map", "of", "roads"):
            return A.Kind.ROADS
        w = c.word()
        if w not in KIND_WORDS:
            c.fail(f"expected a kind (list, stocking, ledger, tally, …), found {c.found()}")
        c.i += 1
        return KIND_WORDS[w]

    def format(self, c: _Cursor) -> A.Format:
        """`text | lines | blocks | numbers | number lines | [ART] floorplan`"""
        if c.accept("number", "lines"):
            return A.Format.NUMBER_LINES
        for f in (A.Format.TEXT, A.Format.LINES, A.Format.BLOCKS, A.Format.NUMBERS):
            if c.accept(f.value):
                return f
        start = c.i
        c.accept_article()
        if c.accept("floorplan"):
            return A.Format.FLOORPLAN
        c.i = start
        c.fail(f"expected a format (text, lines, blocks, numbers, number lines or a floorplan), found {c.found()}")

    def recipe_header(self, c: _Cursor) -> _RecipeHeader:
        """`to WORD {WORD} prep param {, param} [and param] [, remembering]` (without the ':')."""
        c.need("to")
        words = []
        while c.peek() is not None and c.peek().kind == WORD and c.word() not in A.PREPOSITIONS:
            words.append(c.word())
            c.i += 1
        if not words or c.word() not in A.PREPOSITIONS:
            c.fail(
                "a recipe header looks like 'To NAME WORDS from PARAM and PARAM:' "
                "(the preposition is from, with, of, for or on)"
            )
        prep = c.word()
        c.i += 1
        params = [self.param(c)]
        while not (c.sym(",") and c.word(1) == "remembering"):
            if c.accept_sym(","):
                params.append(self.param(c))
            elif c.accept("and"):
                params.append(self.param(c))
                break
            else:
                break
        remembering = False
        if c.sym(",") and c.word(1) == "remembering":
            c.i += 2
            remembering = True
        return _RecipeHeader(tuple(words), prep, tuple(params), remembering)

    def param(self, c: _Cursor) -> A.Param:
        name = self.name(c)
        kind = self.kind(c) if c.accept("as") else None
        return A.Param(name, kind, **c.pos)

    # --- expressions: levels 1-9 -----------------------------------------------------------------

    def expr(self, c: _Cursor) -> A.Expr:
        """Level 1: `A if COND, otherwise B`."""
        then = self.or_(c)
        if not c.accept("if"):
            return then
        cond = self.or_(c)
        if not (c.sym(",") and c.word(1) == "otherwise"):
            c.fail(f"expected ', otherwise' after the condition of 'A if COND, otherwise B', found {c.found()}")
        c.i += 2
        return A.Conditional(then, cond, self.expr(c), **c.pos)

    def or_(self, c: _Cursor) -> A.Expr:
        left = self.and_(c)
        while c.accept("or"):
            left = A.BinOp("or", left, self.and_(c), **c.pos)
        return left

    def and_(self, c: _Cursor) -> A.Expr:
        left = self.not_(c)
        while c.accept("and"):
            left = A.BinOp("and", left, self.not_(c), **c.pos)
        return left

    def not_(self, c: _Cursor) -> A.Expr:
        if c.accept("not"):
            return A.UnaryOp("not", self.not_(c), **c.pos)
        return self.comparison(c)

    def comparison(self, c: _Cursor) -> A.Expr:
        """Level 5. One comparison; `is called` / `is now` belong to the statement."""
        left = self.sum_(c)
        p = c.pos
        if c.word() == "and":
            related = self.related(c, left)
            if related is not None:
                return related
        if c.word() == "is" and c.word(1) not in ("called", "now"):
            c.i += 1
            if c.accept("not", "in"):
                return A.BinOp("not_in", left, self.sum_(c), **p)
            if c.accept("not", "inside"):
                return A.UnaryOp("not", A.Inside(left, self.sum_(c), **p), **p)
            if c.accept("not", "empty"):
                return A.UnaryOp("not_empty", left, **p)
            if c.accept("not"):
                return A.BinOp("ne", left, self.sum_(c), **p)
            if c.accept("less", "than"):
                return A.BinOp("lt", left, self.sum_(c), **p)
            if c.accept("more", "than") or c.accept("greater", "than"):
                return A.BinOp("gt", left, self.sum_(c), **p)
            if c.accept("at", "least"):
                return A.BinOp("ge", left, self.sum_(c), **p)
            if c.accept("at", "most"):
                return A.BinOp("le", left, self.sum_(c), **p)
            if c.accept("in"):
                return A.BinOp("in", left, self.sum_(c), **p)
            if c.accept("empty"):
                return A.UnaryOp("empty", left, **p)
            if c.accept("between"):
                low = self.sum_(c)
                c.expect("and", after="in 'is between A and B'")
                return A.Between(left, low, self.sum_(c), **p)
            if c.accept("inside"):
                return A.Inside(left, self.sum_(c), **p)
            if c.accept("within"):
                return A.BinOp("within", left, self.sum_(c), **p)
            return A.BinOp("eq", left, self.sum_(c), **p)
        t = c.peek()
        if t is not None and t.kind == SYMBOL and t.value in _COMPARE_SYMBOLS:
            c.i += 1
            return A.BinOp(_COMPARE_SYMBOLS[t.value], left, self.sum_(c), **p)
        if c.accept("starts", "with"):
            return A.StringOp("starts_with", (left, self.sum_(c)), **p)
        if c.accept("ends", "with"):
            return A.StringOp("ends_with", (left, self.sum_(c)), **p)
        if c.accept("contains"):
            return A.StringOp("contains", (left, self.sum_(c)), **p)
        if c.accept("matches"):
            pattern = self.string_value(c, "a pattern")
            return A.Matches(left, pattern, _pattern_names(pattern), **p)
        if c.accept("shows"):
            char = self.atom(c)
            c.expect("at", after="in 'GRID shows X at PLACE'")
            return A.GridShows(left, char, self.sum_(c), **p)
        return left

    def related(self, c: _Cursor, first: A.Expr) -> A.Related | None:
        """`A and B are related in F` (family), tried before `and` is read as boolean (Ambiguity rules).

        Returns None, with the cursor unchanged, when the words after `and B` are not `are related in`.
        """
        start = c.i
        c.i += 1
        try:
            second = self.sum_(c)
        except _Fail:
            second = None
        if second is not None and c.accept("are", "related", "in"):
            return A.Related(first, second, self.sum_(c), **c.pos)
        c.i = start
        return None

    def sum_(self, c: _Cursor) -> A.Expr:
        """Level 6: plus, minus."""
        left = self.product(c)
        while True:
            self.no_glued_negative(c)
            if c.accept("plus") or c.accept_sym("+"):
                op = "add"
            elif c.accept("minus") or c.accept_sym("-"):
                op = "sub"
            else:
                return left
            left = A.BinOp(op, left, self.product(c), **c.pos)

    def no_glued_negative(self, c: _Cursor) -> None:
        """`x -1` lexes as a name and a negative number: always a mistake for `x - 1`."""
        t = c.peek()
        if t is not None and t.kind == INT and t.text.startswith("-") and c.i > 0:
            before = c.toks[c.i - 1].text
            raise _error(
                c.ctx.line,
                f"'{before} {t.text}' has a number right after a value; to subtract, write "
                f"'{before} - {t.text[1:]}' with spaces around the minus",
                t,
            )

    def product(self, c: _Cursor) -> A.Expr:
        """Level 7: times, divided by (floor), divided exactly by, modulo."""
        left = self.power(c)
        while True:
            if c.accept("times") or c.accept_sym("*"):
                op = "mul"
            elif c.accept("divided", "exactly", "by"):
                op = "truediv"
            elif c.accept("divided", "by") or c.accept_sym("/"):
                op = "floordiv"
            elif c.accept("modulo") or c.accept_sym("%"):
                op = "mod"
            else:
                return left
            left = A.BinOp(op, left, self.power(c), **c.pos)

    def power(self, c: _Cursor) -> A.Expr:
        """Level 8: `to the power of`, `**` (right-associative)."""
        base = self.unary(c)
        if c.accept("to", "the", "power", "of") or c.accept("to", "power", "of") or c.accept_sym("**"):
            return A.BinOp("pow", base, self.power(c), **c.pos)
        return base

    def unary(self, c: _Cursor) -> A.Expr:
        """Level 9: `negative X`, `-X`."""
        if c.accept("negative") or c.accept_sym("-"):
            return A.UnaryOp("neg", self.unary(c), **c.pos)
        return self.postfix(c)

    # --- expressions: level 10 -------------------------------------------------------------------

    def postfix(self, c: _Cursor) -> A.Expr:
        """Level 10: an atom followed by postfix forms, left to right. Their operands are atoms."""
        left = self.atom(c)
        p = c.pos
        while True:
            if c.word() == "at":
                if _at_front_or_back(c):  # `at the front of NAME` belongs to Put
                    return left
                c.i += 1
                left = A.Index(left, self.atom(c), **p)
            elif c.accept("moved"):
                direction = self.atom(c)
                count = self.atom(c) if c.accept("by") else None
                left = A.Moved(left, direction, count, **p)
            elif c.accept("turned"):
                way = c.word()
                if way not in A.TURN_WAYS:
                    c.fail(f"expected 'left', 'right' or 'around' after 'turned', found {c.found()}")
                c.i += 1
                left = A.Turned(left, way, **p)
            elif c.accept("sorted"):
                key = self.sum_(c) if c.accept("by") else None
                left = A.Sorted(left, key, c.accept("descending"), **p)
            elif c.accept("reversed"):
                left = A.Reversed(left, **p)
            elif c.accept("flipped"):
                left = A.Flipped(left, **p)
            elif c.accept("merged"):
                left = A.Merged(left, **p)
            elif c.accept("trimmed"):
                left = A.StringOp("trim", (left,), **p)
            elif c.accept("paired", "with"):
                left = A.PairedWith(left, self.atom(c), **p)
            elif c.accept("without", "item"):
                left = A.WithoutItem(left, self.atom(c), **p)
            elif c.accept("without"):
                left = A.BinOp("difference", left, self.atom(c), **p)
            elif c.accept("shared", "with"):
                left = A.BinOp("intersect", left, self.atom(c), **p)
            elif c.accept("joined", "with"):
                left = A.BinOp("union", left, self.atom(c), **p)
            elif c.accept("joined", "by"):
                left = A.StringOp("join", (left, self.atom(c)), **p)
            elif c.accept("split", "by"):
                left = A.StringOp("split", (left, self.atom(c)), **p)
            elif c.accept("read", "as"):
                left = A.ReadAsFormat(left, self.format(c), **p)
            elif c.word() == "as" and self.kind_follows(c, 1):
                c.i += 1
                left = A.AsKind(left, self.kind(c), **p)
            elif c.word() == "with" and (replaced := self.try_replace(c, left)) is not None:
                left = replaced
            else:
                return left

    def try_replace(self, c: _Cursor, subject: A.Expr) -> A.Expr | None:
        """`S with OLD replaced by NEW`; anything else after `with` is not ours (rewind)."""
        start = c.i
        c.i += 1
        try:
            old = self.atom(c)
        except _Fail:
            c.i = start
            return None
        if not c.accept("replaced", "by"):
            c.i = start
            return None
        return A.StringOp("replace", (subject, old, self.atom(c)), **c.pos)

    def atom(self, c: _Cursor) -> A.Expr:
        t = c.peek()
        p = c.pos
        if t is None:
            c.fail("expected a value, but the sentence ends here")
        if t.kind == INT:
            node = self.value_form(c)
            if node is not None:
                return node
            c.i += 1
            return A.Int(t.value, **p)
        if t.kind == STRING:
            c.i += 1
            return A.Str(t.value, **p)
        if t.kind == SYMBOL and t.value == "(":
            return self.parenthesized(c)
        if t.kind == SYMBOL and t.value == "[":
            c.i += 1
            return A.List(self.items_until(c, "]"), **p)
        if t.kind == WORD:
            if t.value not in ARTICLES:
                call = self.call(c)
                if call is not None:
                    return call
            node = self.value_form(c)
            if node is not None:
                return node
            w = t.value
            if w in _BOOLS:
                c.i += 1
                return A.Bool(_BOOLS[w], **p)
            if w == "nothing":
                c.i += 1
                return A.Nothing(**p)
            if w == "it":
                c.i += 1
                return A.It(**p)
            if w in A.DIRECTIONS:
                c.i += 1
                return A.Direction(w, **p)
            if w not in RESERVED:
                c.i += 1
                return A.Name(w, **p)
            c.fail(f"expected a value, found '{t.text}' (a reserved word)")
        c.fail(f"expected a value, found '{t.text}'")

    def items_until(self, c: _Cursor, closer: str) -> tuple[A.Expr, ...]:
        """`EXPR {, EXPR} [,]` up to and including `closer`."""
        items: list[A.Expr] = []
        while not c.accept_sym(closer):
            items.append(self.expr(c))
            if not c.accept_sym(","):
                c.expect_sym(closer, after="or ','")
                break
        return tuple(items)

    def parenthesized(self, c: _Cursor) -> A.Expr:
        """`(EXPR)`, a tuple `(A, B)`, `()`, or a generator `(EXPR for each X in XS [where C])`."""
        p = c.pos
        c.i += 1
        if c.accept_sym(")"):
            return A.Tuple((), **p)
        first = self.expr(c)
        if c.accept("for", "each"):
            # Decision: a parenthesized generator has no aggregate word; it becomes agg "list".
            node = self.generator_rest(c, "list", first)
            c.expect_sym(")", after="to close the generator")
            return node
        if c.accept_sym(")"):
            return first
        if not c.accept_sym(","):
            c.fail(f"expected ')' or ',', found {c.found()}")
        return A.Tuple((first, *self.items_until(c, ")")), **p)

    def generator_rest(self, c: _Cursor, agg: str, element: A.Expr) -> A.Generator:
        """After `for each`: `X [and Y] in XS [where COND]`."""
        names = self.loop_names(c)
        c.expect("in", after="after 'for each NAME'")
        iterable = self.sum_(c)
        where = self.or_(c) if c.accept("where") else None
        return A.Generator(agg, element, names, iterable, where, **c.pos)

    def call(self, c: _Cursor) -> A.Call | None:
        """`WORDS prep ARG, ARG and ARG` for a known recipe (longest name first); args at level 6.

        The recipe's parameter count (from pass 1) decides how many `,`/`and` belong to the call.
        """
        for (words, prep), arity in self.recipes:
            if not c.at(*words, prep):
                continue
            c.i += len(words) + 1
            name = " ".join(words)
            args = [self.sum_(c)]
            while len(args) < arity:
                if not (c.accept_sym(",") or c.accept("and")):
                    c.fail(f"'{name} {prep}' needs {arity} values, separated by ',' and 'and'")
                args.append(self.sum_(c))
            return A.Call(name, prep, tuple(args), **c.pos)
        return None

    # --- expressions: value forms ----------------------------------------------------------------

    def value_form(self, c: _Cursor) -> A.Expr | None:
        """A value form at c (optionally after an article), or None without consuming anything."""
        start = c.i
        article = c.word() in ARTICLES
        if article:
            c.i += 1
        handler = self.value_head(c, article)
        if handler is None:
            c.i = start
            return None
        return handler(c)

    def value_head(self, c: _Cursor, article: bool = True) -> Callable[[_Cursor], A.Expr] | None:
        """Find the value form starting at c; consume its head words and return its handler.

        Without an `article` before it, only heads in ARTICLE_OPTIONAL_HEADS match: an ordinary head
        word could be a name (`the first height of rows`; spec: Decisions, "Article before a value form").
        """
        t = c.peek()
        if t is None:
            return None
        if (t.kind == INT or (t.kind == WORD and t.value not in RESERVED)) and c.at("most", "common", "in", k=1):
            c.i += 4
            count = A.Int(t.value, **c.pos) if t.kind == INT else A.Name(t.value, **c.pos)
            return lambda c: A.MostCommon(count, self.operand(c), **c.pos)
        if t.kind == INT:
            if t.value == 4 and c.at("directions", k=1):
                c.i += 2
                return lambda c: A.Directions(False, **c.pos)
            if t.value == 8 and c.at("neighbors", "of", k=1):
                c.i += 3
                return lambda c: self.neighbors(c, eight=True)
            return None
        for words, handler in VALUE_HEADS:
            if c.at(*words) and (article or words in ARTICLE_OPTIONAL_HEADS) and self.head_ok(c, words):
                c.i += len(words)
                return lambda c, handler=handler: handler(self, c)
        return None

    def head_ok(self, c: _Cursor, words: tuple[str, ...]) -> bool:
        """Extra lookahead for heads whose first word may also be a name."""
        k = len(words)
        if words in (("any",), ("every",)):
            return c.word(k) is not None and c.word(k) not in RESERVED and c.word(k + 1) in ("in", "and")
        if words == ("smallest",):
            return c.word(k) is not None and c.word(k + 1) == "from"
        return True

    def operand(self, c: _Cursor) -> A.Expr:
        """The operand of `the X of E`: postfix level (spec: Value forms)."""
        return self.postfix(c)

    def aggregate(self, c: _Cursor, func: str) -> A.Expr:
        """`the AGG of E [by KEY]` or the generator `the AGG of EXPR for each X in XS [where C]`."""
        p = c.pos
        for_each = _generator_split(c)
        if for_each is not None:
            element = self.whole(c, for_each, self.expr)
            c.i += 2
            return self.generator_rest(c, func, element)
        if func not in A.AGGREGATE_FUNCS:
            c.fail(f"'the {func} of' needs 'for each': the {func} of EXPR for each NAME in VALUES")
        operand = self.operand(c)
        key = None
        if func in ("least", "greatest") and c.accept("by"):
            key = self.sum_(c)
        return A.Aggregate(func, operand, key, **p)

    def first_last(self, c: _Cursor, cls: type) -> A.Expr:
        p = c.pos
        if c.accept("of"):
            return cls(self.operand(c), **p)
        count = self.sum_(c)
        c.expect("of", after=f"in 'the {cls.__name__.lower()} N of VALUES'")
        return cls(self.operand(c), count, **p)

    def math2(self, c: _Cursor, func: str) -> A.Expr:
        """`the gcd of A [and B]`, `the lcm of …`"""
        first = self.operand(c)
        if c.accept("and"):
            return A.MathFunc(func, (first, self.operand(c)), **c.pos)
        return A.MathFunc(func, (first,), **c.pos)

    def two(self, c: _Cursor, make: Callable[..., A.Expr], middle: str) -> A.Expr:
        """`HEAD A MIDDLE B` with both operands at postfix level."""
        first = self.operand(c)
        c.expect(middle)
        return make(first, self.operand(c), **c.pos)

    def quantified(self, c: _Cursor, make: Callable[..., A.Expr]) -> A.Expr:
        """`X [and Y] in XS where COND` (the count of / any / every)."""
        names = self.loop_names(c)
        c.expect("in")
        iterable = self.sum_(c)
        c.expect("where")
        return make(names, iterable, self.or_(c), **c.pos)

    def how_many(self, c: _Cursor) -> A.Expr:
        item = self.sum_(c)
        c.expect("in", after="in 'how many X in VALUES'")
        return A.HowMany(item, self.operand(c), **c.pos)

    def items_of(self, c: _Cursor) -> A.Expr:
        start = self.sum_(c)
        c.expect("to", after="in 'items I to J of VALUES'")
        stop = self.sum_(c)
        c.expect("of", after="in 'items I to J of VALUES'")
        return A.Items(self.operand(c), start, stop, **c.pos)

    def windows(self, c: _Cursor) -> A.Expr:
        size = self.sum_(c)
        c.expect("in", after="in 'the windows of N in VALUES'")
        return A.Windows(size, self.operand(c), **c.pos)

    def neighbors(self, c: _Cursor, eight: bool) -> A.Expr:
        place = self.operand(c)
        c.expect("in", after="in 'the neighbors of PLACE in GRID'")
        return A.Neighbors(place, self.operand(c), eight, **c.pos)

    def place_where(self, c: _Cursor) -> A.Expr:
        grid = self.operand(c)
        c.expect("shows", after="in 'the place where GRID shows X'")
        return A.PlaceWhere(grid, self.sum_(c), **c.pos)

    def places_in(self, c: _Cursor) -> A.Expr:
        grid = self.operand(c)
        char = self.sum_(c) if c.accept("showing") else None
        return A.GridPlaces(grid, char, **c.pos)

    def road_length(self, c: _Cursor) -> A.Expr:
        source = self.operand(c)
        c.expect("to")
        dest = self.operand(c)
        c.expect("in")
        return A.RoadLength(source, dest, self.operand(c), **c.pos)

    def topo_order(self, c: _Cursor) -> A.Expr:
        roads = self.operand(c)
        c.expect("by", "dependencies")
        return A.TopoOrder(roads, **c.pos)

    def smallest(self, c: _Cursor) -> A.Expr:
        name = self.name(c)
        c.expect("from")
        low = self.sum_(c)
        c.expect("to")
        high = self.sum_(c)
        c.expect("where")
        return A.SmallestWhere(name, low, high, self.or_(c), **c.pos)

    def every_match(self, c: _Cursor) -> A.Expr:
        pattern = self.string_value(c, "a pattern")
        c.expect("in")
        return A.EveryMatch(pattern, self.operand(c), _pattern_names(pattern), **c.pos)

    def position(self, c: _Cursor) -> A.Expr:
        item = self.operand(c)
        c.expect("in", after="in 'the position of X in S'")
        return A.StringOp("position", (item, self.operand(c)), **c.pos)

    # --- statement forms (tried in the order of STATEMENT_FORMS) ---------------------------------

# --- program-level forms ---------------------------------------------------------------------

    def s_header(self, c: _Cursor) -> A.Header:
        """`This is [the] tale of day N, YEAR.`"""
        c.need("this", "is")
        c.accept_article()
        c.need("tale")
        c.expect("of", "day", after="in 'This is the tale of day N, YEAR.'")
        day = self.int_value(c, "the day number")
        c.expect_sym(",", after="between the day and the year")
        year = self.int_value(c, "the year")
        self.end(c)
        return A.Header(day, year, **c.pos)

    def s_unwrap(self, c: _Cursor) -> A.Unwrap:
        """`[NARR] unwrapped [the] gifts as FORMAT called NAME.` (after a narrator the verb is `unwrap`)"""
        if c.word() not in ("unwrap", "unwrapped"):
            _no_match()
        c.i += 1
        c.accept_article()
        c.expect("gifts", after="in 'The elves unwrapped the gifts as FORMAT called NAME.'")
        c.expect("as", after="after 'the gifts'")
        fmt = self.format(c)
        c.expect("called", after="after the format")
        name = self.name(c)
        self.end(c)
        return A.Unwrap(fmt, name, **c.pos)

    def s_part(self, c: _Cursor) -> _Opener:
        """`Part INT:` (one/two are INT already), INT is 1 or 2."""
        c.need("part")
        start = c.i
        number = self.int_value(c, "'one' or 'two'")
        if number not in (1, 2):
            c.i = start
            c.fail("there are only Part one and Part two")
        self.open(c)
        p = c.pos
        return _Opener("part", lambda body: A.Part(number, body, **p))

    def s_recipe(self, c: _Cursor) -> _Opener:
        """`To WORDS prep params[, remembering]:`"""
        h = self.recipe_header(c)
        self.open(c)
        p = c.pos
        return _Opener("recipe", lambda body: A.Recipe(h.words, h.prep, h.params, h.remembering, body, **p))

    # --- variables -------------------------------------------------------------------------------

    def s_let(self, c: _Cursor) -> A.Stmt:
        """`Let NAME be EXPR.` (`… be EXPR as a KIND.` gives Let(value=AsKind), see ast.py)"""
        c.need("let")
        name = self.name(c)
        c.expect("be", after="after 'Let NAME'")
        value = self.expr(c)
        self.end(c)
        return A.Let(name, value, **c.pos)

    def s_reassign(self, c: _Cursor) -> A.Stmt:
        """`NAME is now EXPR.` / `POSTFIX at SUM is now EXPR.` (IndexAssign)"""
        k = c.find("is", "now")
        if k is None or k == c.i:
            _no_match()
        if k - c.i == 1:
            name = self.name(c)
            c.i = k + 2
            value = self.expr(c)
            self.end(c)
            return A.Reassign(name, value, **c.pos)
        # TARGET at KEY: try each `at` outside brackets, the last one first
        ats = [j for j in range(c.i, k) if c.toks[j].kind == WORD and c.toks[j].value == "at"]
        start = c.i
        for j in reversed(ats):
            c.i = start
            try:
                target = self.whole(c, j, self.postfix)
                c.i = j + 1
                key = self.whole(c, k, self.sum_)
            except _Fail:
                continue
            c.i = k + 2
            value = self.expr(c)
            self.end(c)
            return A.IndexAssign(target, key, value, **c.pos)
        c.i = start
        if not ats:
            self.name(c)
            c.fail("only a name or 'VALUES at KEY' can be changed with 'is now'")
        self.whole(c, k, self.postfix)  # reports the problem in the target
        c.fail("only a name or 'VALUES at KEY' can be changed with 'is now'")

    def s_assign(self, c: _Cursor) -> A.Stmt:
        """`EXPR is called NAME.`"""
        if not (c.end - c.i >= 3 and c.at("is", "called", k=c.end - c.i - 3)):
            _no_match()
        value = self.whole(c, c.end - 3, self.expr)
        c.i += 2
        name = self.name(c)
        self.end(c)
        return A.Assign(value, name, **c.pos)

    def s_update(self, c: _Cursor) -> A.Stmt:
        """`Increase/Decrease TARGET [by EXPR].` / `Multiply TARGET by EXPR.`"""
        op = c.word()
        if op not in A.UPDATE_OPS:
            _no_match()
        c.i += 1
        start = c.i
        target = self.postfix(c)
        if not isinstance(target, (A.Name, A.Index)):
            c.i = start
            c.fail(f"only a name or 'VALUES at KEY' can be {op}d")
        amount = None
        if op == "multiply":
            c.expect("by", after="in 'Multiply NAME by VALUE'")
            amount = self.expr(c)
        elif c.accept("by"):
            amount = self.expr(c)
        self.end(c)
        return A.Update(op, target, amount, **c.pos)

    def s_unpack(self, c: _Cursor) -> A.Stmt:
        """`Unpack EXPR into NAME, NAME and NAME.`"""
        c.need("unpack")
        value = self.expr(c)
        c.expect("into", after="in 'Unpack VALUE into NAME and NAME'")
        names = self.names(c)
        self.end(c)
        return A.Unpack(value, names, **c.pos)

    def s_swap(self, c: _Cursor) -> A.Stmt:
        """`Swap NAME and NAME.`"""
        c.need("swap")
        first = self.name(c)
        c.expect("and", after="in 'Swap NAME and NAME'")
        second = self.name(c)
        self.end(c)
        return A.Swap(first, second, **c.pos)

    # --- collections -----------------------------------------------------------------------------

    def s_create(self, c: _Cursor) -> A.Stmt:
        """`[A] KIND called NAME [with default EXPR] [holds EXPR, EXPR [with priority EXPR]].`"""
        if not self.kind_follows(c) or not c.at("called", k=self._kind_length(c)):
            _no_match()
        kind = self.kind(c)
        c.i += 1
        name = self.name(c)
        default = self.expr(c) if c.accept("with", "default") else None
        items: tuple[A.Expr, ...] = ()
        priority = None
        if c.accept("holds"):
            items = self.exprlist(c)
            if c.accept("with", "priority"):
                priority = self.expr(c)
        self.end(c)
        return A.Create(kind, name, default, items, priority, **c.pos)

    def _kind_length(self, c: _Cursor) -> int:
        """Number of tokens of the `[ART] KIND` at c (kind_follows must hold)."""
        k = 1 if c.word() in ARTICLES else 0
        return k + (3 if c.at("map", "of", "roads", k=k) else 1)

    def s_create_into(self, c: _Cursor) -> A.Stmt:
        """`Into [a] KIND called NAME, put EXPR, EXPR.`"""
        c.need("into")
        kind = self.kind(c)
        c.expect("called", after="after the kind")
        name = self.name(c)
        c.expect_sym(",", after="after the name")
        c.expect("put")
        items = self.exprlist(c)
        self.end(c)
        return A.Create(kind, name, items=items, **c.pos)

    def s_put(self, c: _Cursor) -> A.Stmt:
        """`Put SUM into NAME [with priority EXPR].` / `Put SUM at [the] front of NAME.`"""
        c.need("put")
        value = self.sum_(c)
        if c.accept("into"):
            target = self.name(c)
            priority = self.expr(c) if c.accept("with", "priority") else None
            self.end(c)
            return A.Put(value, target, "back", priority, **c.pos)
        if c.word() == "at" and _at_front_or_back(c):
            c.i += 1
            c.accept_article()
            if c.word() == "back":
                c.fail("'Put X into NAME.' already puts at the back; only 'at the front of' is spelled out")
            c.i += 2
            target = self.name(c)
            self.end(c)
            return A.Put(value, target, "front", **c.pos)
        c.fail(f"expected 'into NAME' or 'at the front of NAME' after the value, found {c.found()}")

    def s_take(self, c: _Cursor) -> A.Stmt:
        """`Take NAME [and NAME] from [[the] front|back of] NAME.`"""
        c.need("take")
        name = self.article_name(c)
        priority_name = self.article_name(c) if c.accept("and") else None
        c.expect("from", after="in 'Take NAME from NAME'")
        end = "natural"
        k = 1 if c.word() in ARTICLES else 0
        if c.word(k) in ("front", "back") and c.word(k + 1) == "of":
            end = c.word(k)
            c.i += k + 2
        source = self.article_name(c)
        self.end(c)
        return A.Take(name, source, end, priority_name, **c.pos)

    def s_remove(self, c: _Cursor) -> A.Stmt:
        """`Remove EXPR from NAME.`"""
        c.need("remove")
        value = self.expr(c)
        c.expect("from", after="in 'Remove VALUE from NAME'")
        source = self.name(c)
        self.end(c)
        return A.Remove(value, source, **c.pos)

    def s_count(self, c: _Cursor) -> A.Stmt:
        """`Count EXPR in NAME.`"""
        c.need("count")
        value = self.expr(c)
        c.expect("in", after="in 'Count VALUE in NAME'")
        target = self.name(c)
        self.end(c)
        return A.Count(value, target, **c.pos)

    def s_add_road(self, c: _Cursor) -> A.Stmt:
        """`Add [a] road from A to B [of length N] [both ways] to NAME.`"""
        c.need("add")
        c.accept_article()
        c.need("road", "from")
        source = self.sum_(c)
        c.expect("to")
        dest = self.sum_(c)
        length = self.sum_(c) if c.accept("of", "length") else None
        both = c.accept("both", "ways")
        c.expect("to", after="before the name of the map of roads")
        roads = self.name(c)
        self.end(c)
        return A.AddRoad(source, dest, roads, length, both, **c.pos)

    def s_add_to(self, c: _Cursor) -> A.Stmt:
        """`Add EXPR to EXPR in NAME.`"""
        c.need("add")
        amount = self.expr(c)
        c.expect("to", after="in 'Add AMOUNT to KEY in NAME'")
        key = self.expr(c)
        c.expect("in", after="in 'Add AMOUNT to KEY in NAME'")
        target = self.name(c)
        self.end(c)
        return A.AddTo(amount, key, target, **c.pos)

    def s_rotate(self, c: _Cursor) -> A.Stmt:
        """`Rotate NAME by EXPR.`"""
        c.need("rotate")
        target = self.name(c)
        c.expect("by")
        amount = self.expr(c)
        self.end(c)
        return A.Rotate(target, amount, **c.pos)

    def s_join(self, c: _Cursor) -> A.Stmt:
        """`Join A and B in NAME.`"""
        c.need("join")
        first = self.sum_(c)
        c.expect("and")
        second = self.sum_(c)
        c.expect("in")
        family = self.name(c)
        self.end(c)
        return A.Join(first, second, family, **c.pos)

    def s_read_as(self, c: _Cursor) -> A.Stmt:
        """`Read EXPR as "PATTERN".`"""
        c.need("read")
        source = self.expr(c)
        c.expect("as", after="in 'Read VALUE as \"PATTERN\"'")
        pattern = self.string_value(c, "a pattern")
        self.end(c)
        return A.ReadAs(source, pattern, _pattern_names(pattern), **c.pos)

    # --- control flow ----------------------------------------------------------------------------

    def _block_form(self, c: _Cursor, tag: str, make: Callable[[tuple], A.Node]) -> _Opener:
        self.open(c)
        return _Opener(tag, make)

    def s_if(self, c: _Cursor) -> _Opener:
        c.need("if")
        cond = self.expr(c)
        p = c.pos
        return self._block_form(c, "if", lambda body: A.IfBranch(cond, body, **p))

    def s_otherwise_if(self, c: _Cursor) -> _Opener:
        c.need("otherwise", "if")
        cond = self.expr(c)
        p = c.pos
        return self._block_form(c, "otherwise_if", lambda body: A.IfBranch(cond, body, **p))

    def s_otherwise(self, c: _Cursor) -> _Opener:
        c.need("otherwise")
        if c.word() == "if":
            _no_match()  # that is `Otherwise if`
        p = c.pos
        return self._block_form(c, "otherwise", lambda body: A.Otherwise(body, **p))

    def s_while(self, c: _Cursor) -> _Opener:
        """`While COND:` / `Until COND:`"""
        negate = c.word() == "until"
        if c.word() not in ("while", "until"):
            _no_match()
        c.i += 1
        cond = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.While(cond, body, negate, **p))

    def s_for_each_match(self, c: _Cursor) -> _Opener:
        """`For each match of "PATTERN" in EXPR:`"""
        c.need("for", "each", "match", "of")
        pattern = self.string_value(c, "a pattern")
        c.expect("in")
        source = self.expr(c)
        p = c.pos
        names = _pattern_names(pattern)
        return self._block_form(c, "block", lambda body: A.ForEachMatch(pattern, source, names, body, **p))

    def s_for_each(self, c: _Cursor) -> _Opener:
        """`For each X in XS:` / `For each X and Y in XS:` / `For each X at I in XS:`"""
        c.need("for", "each")
        names = (self.name(c),)
        index_name = None
        if c.accept("and"):
            names += (self.name(c),)
        elif c.accept("at"):
            index_name = self.name(c)
        c.expect("in", after="in 'For each NAME in VALUES'")
        iterable = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.ForEach(names, iterable, body, index_name, **p))

    def s_for_every_from(self, c: _Cursor) -> _Opener:
        """`For every X from A to B:` / `For every X from A down to B:`"""
        c.need("for", "every")
        name = self.name(c)
        c.need("from")
        start = self.expr(c)
        descending = c.accept("down")
        c.expect("to", after="in 'For every NAME from A to B'")
        stop = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.ForFromTo(name, start, stop, body, descending, **p))

    def s_for_every_below(self, c: _Cursor) -> _Opener:
        """`For every X below N:`"""
        c.need("for", "every")
        name = self.name(c)
        c.need("below")
        limit = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.ForBelow(name, limit, body, **p))

    def s_for_every_pair(self, c: _Cursor) -> _Opener:
        """`For every pair A and B in XS:`"""
        c.need("for", "every", "pair")
        first = self.name(c)
        c.need("and")
        second = self.name(c)
        c.expect("in")
        source = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.ForPairs((first, second), source, body, **p))

    def _for_every_sized(self, c: _Cursor, word: str, joiner: str, cls: type) -> _Opener:
        """`For every group G of N in XS:` / `window W of N in XS` / `choice C of N from XS`"""
        c.need("for", "every", word)
        name = self.name(c)
        c.need("of")
        size = self.sum_(c)
        c.expect(joiner)
        source = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: cls(name, size, source, body, **p))

    def s_for_every_group(self, c: _Cursor) -> _Opener:
        return self._for_every_sized(c, "group", "in", A.ForGroups)

    def s_for_every_window(self, c: _Cursor) -> _Opener:
        return self._for_every_sized(c, "window", "in", A.ForWindows)

    def s_for_every_choice_of(self, c: _Cursor) -> _Opener:
        return self._for_every_sized(c, "choice", "from", A.ForChoices)

    def s_for_every_order(self, c: _Cursor) -> _Opener:
        """`For every order O of XS:`"""
        c.need("for", "every", "order")
        name = self.name(c)
        c.need("of")
        source = self.expr(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.ForOrders(name, source, body, **p))

    def s_for_every_choice_from(self, c: _Cursor) -> _Opener:
        """`For every choice A from XS and B from YS:`"""
        c.need("for", "every", "choice")
        names = [self.name(c)]
        c.need("from")
        sources = [self.sum_(c)]
        while c.accept("and"):
            names.append(self.name(c))
            c.expect("from")
            sources.append(self.sum_(c))
        if len(names) < 2:
            c.fail("expected 'and NAME from VALUES' (a choice from one list is 'choice C of N from XS')")
        p = c.pos
        return self._block_form(c, "block", lambda body: A.ForProduct(tuple(names), tuple(sources), body, **p))

    def s_repeat_forever(self, c: _Cursor) -> _Opener:
        c.need("repeat", "forever")
        p = c.pos
        return self._block_form(c, "block", lambda body: A.Repeat(None, body, **p))

    def s_repeat_until_stable(self, c: _Cursor) -> _Opener:
        """`Repeat until NAME stops changing:`"""
        c.need("repeat", "until")
        name = self.name(c)
        c.expect("stops", "changing")
        p = c.pos
        return self._block_form(c, "block", lambda body: A.RepeatUntilStable(name, body, **p))

    def s_repeat_times(self, c: _Cursor) -> _Opener:
        """`Repeat N times:`"""
        c.need("repeat")
        if c.word(c.end - c.i - 1) != "times" or c.word() in ("forever", "until"):
            _no_match()
        count = self.whole(c, c.end - 1, self.expr)
        c.i += 1
        p = c.pos
        return self._block_form(c, "block", lambda body: A.Repeat(count, body, **p))

    def s_repeat_skipping(self, c: _Cursor) -> _Opener:
        """`Repeat N times, skipping cycles in NAME:`"""
        c.need("repeat")
        k = c.find("times")
        if k is None or not (c.sym(",", k=k + 1 - c.i) and c.at("skipping", "cycles", "in", k=k + 2 - c.i)):
            _no_match()
        count = self.whole(c, k, self.expr)
        c.i += 5
        name = self.name(c)
        p = c.pos
        return self._block_form(c, "block", lambda body: A.RepeatSkippingCycles(count, name, body, **p))

    # --- search ----------------------------------------------------------------------------------
    # The sub-sentences parse anywhere as sentences; where they may stand (directly inside a Search
    # block, in the fixed order; `Go to` only inside `The next states are:`) is checked by
    # `statement` and `search_body`.

    def s_search(self, c: _Cursor) -> _Opener:
        """`Search POSTFIX for GOAL-KIND[,] called NAME:` (the body is read by `search_body`)."""
        c.need("search")
        space = self.postfix(c)
        c.expect("for", after="in 'Search SPACE for the shortest way, called NAME:'")
        goal = self.goal_kind(c)
        c.accept_sym(",")
        c.expect("called", after="after the goal of the search")
        name = self.name(c)
        p = c.pos
        return self._block_form(c, "search", lambda body: A.Search(space, goal, name, **p))

    def goal_kind(self, c: _Cursor) -> A.GoalKind:
        """`[ART] shortest way | [ART] cheapest way | every reachable state | every way`"""
        if c.accept("every", "reachable", "state"):
            return A.GoalKind.EVERY_REACHABLE
        if c.accept("every", "way"):
            return A.GoalKind.EVERY_WAY
        start = c.i
        c.accept_article()
        if c.accept("shortest", "way"):
            return A.GoalKind.SHORTEST
        if c.accept("cheapest", "way"):
            return A.GoalKind.CHEAPEST
        c.i = start
        c.fail(
            "expected the goal of the search: 'the shortest way', 'the cheapest way', "
            f"'every reachable state' or 'every way', found {c.found()}"
        )

    def s_search_state(self, c: _Cursor) -> A.Stmt:
        """`A state is [ART] NAME {, [ART] NAME} [and [ART] NAME].`"""
        c.accept_article()
        c.need("state", "is")
        fields = [self.article_name(c)]
        while c.accept_sym(","):
            fields.append(self.article_name(c))
        if c.accept("and"):
            fields.append(self.article_name(c))
        self.end(c)
        return A.SearchState(tuple(fields), **c.pos)

    def s_search_start(self, c: _Cursor) -> A.Node:
        """`Starting from EXPR {, EXPR}.`"""
        c.need("starting", "from")
        values = self.exprlist(c)
        self.end(c)
        return A.SearchStart(values, **c.pos)

    def s_search_next_states(self, c: _Cursor) -> _Opener:
        """`[ART] next states are:` (its block may contain `Go to …`)."""
        c.accept_article()
        c.need("next", "states", "are")
        p = c.pos
        return self._block_form(c, "next_states", lambda body: A.SearchNextStates(body, **p))

    def s_go_to(self, c: _Cursor) -> A.Stmt:
        """`[NARR] go to EXPR {, EXPR}.`"""
        c.need("go", "to")
        values = self.exprlist(c)
        self.end(c)
        return A.GoTo(values, **c.pos)

    def s_search_cost(self, c: _Cursor) -> A.Node:
        """`Every step costs EXPR.`"""
        c.need("every", "step", "costs")
        value = self.expr(c)
        self.end(c)
        return A.SearchCost(value, **c.pos)

    def s_search_only_where(self, c: _Cursor) -> A.Node:
        """`Only where COND.`"""
        c.need("only", "where")
        cond = self.expr(c)
        self.end(c)
        return A.SearchOnlyWhere(cond, **c.pos)

    def s_search_avoiding(self, c: _Cursor) -> A.Node:
        """`Avoiding "TEXT".`"""
        c.need("avoiding")
        text = self.string_value(c, "the character to avoid")
        self.end(c)
        return A.SearchAvoiding(text, **c.pos)

    def s_search_stop_when(self, c: _Cursor) -> A.Node:
        """`Stop when COND.`"""
        c.need("stop", "when")
        cond = self.expr(c)
        self.end(c)
        return A.SearchStopWhen(cond, **c.pos)

    def s_search_guess(self, c: _Cursor) -> A.Node:
        """`Guessing by EXPR.`"""
        c.need("guessing", "by")
        value = self.expr(c)
        self.end(c)
        return A.SearchGuess(value, **c.pos)

    def s_search_remember_path(self, c: _Cursor) -> A.Node:
        """`Remembering [ART] path.`"""
        c.need("remembering")
        c.accept_article()
        c.expect("path", after="in 'Remembering the path.'")
        self.end(c)
        return A.SearchRememberPath(**c.pos)

    def s_shortest_way(self, c: _Cursor) -> A.Stmt:
        """`[ART] shortest way through POSTFIX from SUM to SUM[, avoiding "TEXT"][,] is called NAME.`

        The Search short form; tried before the generic `Assign`.
        """
        c.accept_article()
        c.need("shortest", "way", "through")
        grid = self.postfix(c)
        c.expect("from", after="in 'The shortest way through GRID from P to Q, is called NAME.'")
        start = self.sum_(c)
        c.expect("to", after="in 'The shortest way through GRID from P to Q, is called NAME.'")
        goal = self.sum_(c)
        avoiding = None
        if c.sym(",") and c.word(1) == "avoiding":
            c.i += 2
            avoiding = self.string_value(c, "the character to avoid")
        c.accept_sym(",")
        c.expect("is", "called", after="in 'The shortest way through GRID from P to Q, is called NAME.'")
        name = self.name(c)
        self.end(c)
        return A.ShortestWay(grid, start, goal, name, avoiding, **c.pos)

    # --- simple statements -----------------------------------------------------------------------

    def s_answer(self, c: _Cursor) -> A.Stmt:
        """`Santa receives [a] star for EXPR.` (the narrator must be Santa)"""
        n = _narrator_length(c.toks[c.i :])
        if n and c.word(n) in ("receive", "receives", "received") and c.word(n - 1) != "santa":
            raise _Fail(c.end, "only Santa receives stars: write 'Santa receives a star for VALUE.'", c.peek())
        c.need("santa")
        if not (c.accept("receives") or c.accept("received")):
            raise _Fail(-1, "")
        c.accept_article()
        c.expect("star", "for", after="in 'Santa receives a star for VALUE'")
        value = self.expr(c)
        self.end(c)
        return A.Answer(value, **c.pos)

    def s_report(self, c: _Cursor) -> A.Stmt:
        """`Report [EXPR].`"""
        c.need("report")
        value = None if c.at_end() else self.expr(c)
        self.end(c)
        return A.Report(value, **c.pos)

    def s_whisper(self, c: _Cursor) -> A.Stmt:
        """`[NARR] whisper EXPR[, EXPR].`"""
        c.need("whisper")
        values = self.exprlist(c)
        self.end(c)
        return A.Whisper(values, **c.pos)

    def s_show(self, c: _Cursor) -> A.Stmt:
        c.need("show")
        name = self.name(c)
        self.end(c)
        return A.Show(name, **c.pos)

    def s_stop(self, c: _Cursor) -> A.Stmt:
        c.need("stop")
        self.end(c)
        return A.Stop(**c.pos)

    def s_skip(self, c: _Cursor) -> A.Stmt:
        c.need("skip")
        self.end(c)
        return A.Skip(**c.pos)

    def s_call(self, c: _Cursor) -> A.Stmt:
        """`WORDS prep ARGS.` for a known recipe."""
        call = self.call(c)
        if call is None:
            _no_match()
        self.end(c)
        return A.ExprStmt(call, **c.pos)


#: The fixed priority order of statement forms (method `s_<name>` of `_Parser`); first match wins.
#: Forms that start with a keyword come first; the forms without one (assign, call) come last.
STATEMENT_FORMS: list[str] = [
    "header",
    "unwrap",
    "part",
    "recipe",
    "let",
    "reassign",
    "update",
    "unpack",
    "swap",
    "create",
    "create_into",
    "put",
    "take",
    "remove",
    "count",
    "add_road",
    "add_to",
    "rotate",
    "join",
    "read_as",
    "if",
    "otherwise_if",
    "otherwise",
    "while",
    "for_each_match",
    "for_each",
    "for_every_from",
    "for_every_below",
    "for_every_pair",
    "for_every_group",
    "for_every_window",
    "for_every_order",
    "for_every_choice_of",
    "for_every_choice_from",
    "repeat_forever",
    "repeat_until_stable",
    "repeat_times",
    "repeat_skipping",
    "search",
    "search_state",
    "search_start",
    "search_next_states",
    "go_to",
    "search_cost",
    "search_only_where",
    "search_avoiding",
    "search_stop_when",
    "search_guess",
    "search_remember_path",
    "answer",
    "report",
    "whisper",
    "show",
    "stop",
    "skip",
    "shortest_way",  # before assign: `The shortest way … is called NAME.` is no Assign
    "assign",
    "call",
]

#: "Did you mean" templates, keyed by the names of STATEMENT_FORMS (a test asserts every form has
#: at least one, and that each template matches its own form when its slots are filled in).
#: Slots are upper-case words: NAME (a name), X (any value), VALUES (a list, set …), COND (a
#: condition), N (a number), KEY, KIND, FORMAT, YEAR, RECIPE (a recipe's words), "PATTERN".
FORM_TEMPLATES: dict[str, tuple[str, ...]] = {
    "header": ("This is the tale of day N, YEAR.",),
    "unwrap": ("The elves unwrapped the gifts as FORMAT called NAME.",),
    "part": ("Part N:",),
    "recipe": ("To RECIPE of NAME:", "To RECIPE with NAME and NAME:"),
    "let": ("Let NAME be X.",),
    "reassign": ("NAME is now X.", "NAME at KEY is now X."),
    "update": ("Increase NAME by X.", "Decrease NAME by X.", "Multiply NAME by X.", "Increase NAME."),
    "unpack": ("Unpack X into NAME and NAME.",),
    "swap": ("Swap NAME and NAME.",),
    "create": ("A KIND called NAME.", "A KIND called NAME holds X, X.", "A KIND called NAME with default X."),
    "create_into": ("Into a KIND called NAME, put X, X.",),
    "put": ("Put X into NAME.", "Put X at the front of NAME.", "Put X into NAME with priority X."),
    "take": ("Take NAME from NAME.", "Take NAME from the back of NAME.", "Take NAME and NAME from NAME."),
    "remove": ("Remove X from NAME.",),
    "count": ("Count X in NAME.",),
    "add_road": ("Add a road from X to X to NAME.", "Add a road from X to X of length N to NAME."),
    "add_to": ("Add X to KEY in NAME.",),
    "rotate": ("Rotate NAME by X.",),
    "join": ("Join X and X in NAME.",),
    "read_as": ('Read X as "PATTERN".',),
    "if": ("If COND:",),
    "otherwise_if": ("Otherwise if COND:",),
    "otherwise": ("Otherwise:",),
    "while": ("While COND:", "Until COND:"),
    "for_each_match": ('For each match of "PATTERN" in X:',),
    "for_each": (
        "For each NAME in VALUES:",
        "For each NAME and NAME in VALUES:",
        "For each NAME at NAME in VALUES:",
    ),
    "for_every_from": ("For every NAME from X to X:", "For every NAME from X down to X:"),
    "for_every_below": ("For every NAME below X:",),
    "for_every_pair": ("For every pair NAME and NAME in VALUES:",),
    "for_every_group": ("For every group NAME of N in VALUES:",),
    "for_every_window": ("For every window NAME of N in VALUES:",),
    "for_every_order": ("For every order NAME of VALUES:",),
    "for_every_choice_of": ("For every choice NAME of N from VALUES:",),
    "for_every_choice_from": ("For every choice NAME from VALUES and NAME from VALUES:",),
    "repeat_forever": ("Repeat forever:",),
    "repeat_until_stable": ("Repeat until NAME stops changing:",),
    "repeat_times": ("Repeat N times:",),
    "repeat_skipping": ("Repeat N times, skipping cycles in NAME:",),
    "search": (
        "Search NAME for the shortest way, called NAME:",
        "Search NAME for the cheapest way, called NAME:",
        "Search NAME for every reachable state, called NAME:",
        "Search NAME for every way, called NAME:",
    ),
    "search_state": ("A state is NAME, NAME and NAME.",),
    "search_start": ("Starting from X, X.",),
    "search_next_states": ("The next states are:",),
    "go_to": ("Go to X, X.",),
    "search_cost": ("Every step costs X.",),
    "search_only_where": ("Only where COND.",),
    "search_avoiding": ('Avoiding "#".',),
    "search_stop_when": ("Stop when COND.",),
    "search_guess": ("Guessing by X.",),
    "search_remember_path": ("Remembering the path.",),
    "answer": ("Santa receives a star for X.",),
    "report": ("Report X.", "Report."),
    "whisper": ("Whisper X.",),
    "show": ("Show NAME.",),
    "stop": ("Stop.",),
    "skip": ("Skip.",),
    "shortest_way": (
        "The shortest way through NAME from X to X, is called NAME.",
        'The shortest way through NAME from X to X, avoiding "#", is called NAME.',
    ),
    "assign": ("X is called NAME.",),
    "call": ("RECIPE of X.",),
}

_SLOT = "_"
#: `receive` is no statement verb (no lemma), but `Santa receive a star` should still look like the answer.
_RECEIVES = {"receive": "receives", "received": "receives"}
_KIND = "<kind>"  # a kind name stays recognisable: `A stocking named seen.` is close to `A KIND called NAME.`
#: Only suggest templates at least this similar (difflib ratio on the normalised word sequences).
SUGGESTION_CUTOFF = 0.4


def _normalise(toks: list[Token], vocabulary: frozenset[str] | None = None) -> tuple[str, ...]:
    """A sentence as comparable words: lowercase, without `then`, narrator and articles; the narrator's
    verb in its lemma form; names, literals, symbols and kind names replaced by one slot word (runs of
    slots collapse into one). With a `vocabulary`, every word outside it counts as a name. In templates
    (vocabulary None) the upper-case words are the slots."""
    toks = list(toks)
    if toks and toks[0].kind == WORD and toks[0].value == "then":
        toks = toks[1:]
    n = _narrator_length(toks)
    if n and n < len(toks):
        verb = toks[n]
        toks = toks[n:]
        verb_lemma = (lemma(verb.value) or _RECEIVES.get(verb.value)) if verb.kind == WORD else None
        if verb_lemma:
            toks[0] = Token(WORD, verb_lemma, verb.text, verb.line, verb.col)
    words: list[str] = []
    for t in toks:
        if t.kind == WORD and t.value in ARTICLES:
            continue
        if t.kind == WORD and (t.value in KIND_WORDS or (vocabulary is None and t.text == "KIND")):
            word = _KIND
        elif t.kind != WORD:
            word = _SLOT
        elif vocabulary is None:
            word = _SLOT if t.text.isupper() else t.value
        else:
            word = t.value if t.value in vocabulary else _SLOT
        if not (word == _SLOT and words and words[-1] == _SLOT):
            words.append(word)
    return tuple(words)


@functools.cache
def _template_index() -> tuple[list[tuple[str, tuple[str, ...], bool]], frozenset[str]]:
    """(template, normalised words, opens a block) for every template in STATEMENT_FORMS order, and
    the vocabulary: every literal word of the templates."""
    index = []
    for name in STATEMENT_FORMS:
        for template in FORM_TEMPLATES[name]:
            (sentence,) = lex(template)
            index.append((template, _normalise(sentence.tokens[:-1]), sentence.opens_block))
    vocabulary = frozenset(w for _, words, _ in index for w in words if w != _SLOT)
    return index, vocabulary


#: Words people reach for out of habit, mapped to the sentence form they mean (first word only).
SUGGESTION_SYNONYMS = {"print": "whisper", "say": "whisper", "output": "whisper", "set": "let", "return": "report"}


def suggest(toks: list[Token], opens_block: bool = False, limit: int = 3, has_recipes: bool = True) -> list[str]:
    """The `limit` templates closest to a sentence that matched no form (spec: Design principle 9).

    Ranked by difflib.SequenceMatcher on the normalised word sequences; only ratios above
    SUGGESTION_CUTOFF count. A template that starts with the sentence's first word (its verb, usually)
    ranks 0.1 higher. Ties go to the template whose ending ('.' or ':') matches the sentence, then to
    the earlier form in STATEMENT_FORMS. A sentence without a single word of the templates
    (`Frobnicate the gizmo.`) gets no suggestions: any match would be a guess.
    """
    templates, vocabulary = _template_index()
    toks = list(toks)
    if toks and toks[0].kind == WORD and toks[0].value in SUGGESTION_SYNONYMS:
        first = toks[0]
        toks[0] = Token(WORD, SUGGESTION_SYNONYMS[first.value], first.text, first.line, first.col)
    words = _normalise(toks, vocabulary)
    if all(w == _SLOT for w in words):
        return []
    scored = []
    for order, (template, template_words, opens) in enumerate(templates):
        if not has_recipes and "RECIPE" in template:
            continue  # a program without recipes never needs a recipe template
        ratio = difflib.SequenceMatcher(None, words, template_words, autojunk=False).ratio()
        if ratio > SUGGESTION_CUTOFF:
            bonus = 0.1 if words[0] != _SLOT and words[0] == template_words[0] else 0.0
            scored.append((-(ratio + bonus), opens != opens_block, order, template))
    return [template for *_, template in sorted(scored)[:limit]]


def _op(cls: type, *fixed) -> Callable[[_Parser, _Cursor], A.Expr]:
    """Handler for `the X of E`: cls(*fixed, operand)."""
    return lambda s, c: cls(*fixed, s.operand(c), **c.pos)


def _wrap1(cls: type, *fixed) -> Callable[[_Parser, _Cursor], A.Expr]:
    """Handler for `the X of E` whose node takes the operand inside a tuple: cls(*fixed, (operand,))."""
    return lambda s, c: cls(*fixed, (s.operand(c),), **c.pos)


#: Value forms: (head words, handler(parser, cursor)) in match order (longer heads first where they
#: share words). An article before the head is optional only for ARTICLE_OPTIONAL_HEADS.
VALUE_HEADS: list[tuple[tuple[str, ...], Callable[[_Parser, _Cursor], A.Expr]]] = [
    (("square", "root", "of"), _wrap1(A.MathFunc, "sqrt")),
    (("deep", "copy", "of"), lambda s, c: A.Copy(s.operand(c), True, **c.pos)),
    (("copy", "of"), lambda s, c: A.Copy(s.operand(c), **c.pos)),
    (("number", "of", "groups", "in"), _op(A.GroupCount)),
    (("number", "of"), _op(A.Conversion, "number_of")),  # after `number of groups in`: the longer head wins
    (("number", "in"), _op(A.Conversion, "number_in")),
    (("numbers", "in"), _op(A.Conversion, "numbers_in")),
    (("whole", "numbers", "in"), _op(A.Conversion, "whole_numbers_in")),
    (("length", "of", "road", "from"), lambda s, c: s.road_length(c)),
    (("length", "of"), _op(A.SpanLength)),
    (("inner", "points", "of", "polygon"), _op(A.PolygonInnerPoints)),
    (("area", "of", "polygon"), _op(A.PolygonArea)),
    (("first",), lambda s, c: s.first_last(c, A.First)),
    (("last",), lambda s, c: s.first_last(c, A.Last)),
    *(((agg, "of"), lambda s, c, agg=agg: s.aggregate(c, agg)) for agg in sorted(A.GENERATOR_AGGS)),
    (("size", "of"), _op(A.Size)),
    (("rest", "of"), _op(A.Rest)),
    (("top", "of"), _op(A.Top)),
    (("total", "of"), _op(A.Total)),
    (("keys", "of"), _op(A.Keys)),
    (("values", "of"), _op(A.Values)),
    (("words", "of"), _wrap1(A.StringOp, "words")),
    (("characters", "of"), _wrap1(A.StringOp, "characters")),
    (("digits", "of"), _op(A.Conversion, "digits")),
    (("digit", "of"), _op(A.Conversion, "digit")),
    (("text", "of"), _op(A.Conversion, "text")),
    (("absolute", "of"), _wrap1(A.MathFunc, "absolute")),
    (("sign", "of"), _wrap1(A.MathFunc, "sign")),
    (("gcd", "of"), lambda s, c: s.math2(c, "gcd")),
    (("lcm", "of"), lambda s, c: s.math2(c, "lcm")),
    (("distance", "from"), lambda s, c: s.two(c, lambda a, b, **p: A.MathFunc("distance", (a, b), **p), "to")),
    (("position", "of"), lambda s, c: s.position(c)),
    (("windows", "of"), lambda s, c: s.windows(c)),
    (("count", "of"), lambda s, c: s.quantified(c, A.CountWhere)),
    (("how", "many"), lambda s, c: s.how_many(c)),
    (("any",), lambda s, c: s.quantified(c, lambda *a, **p: A.AnyAll("any", *a, **p))),
    (("every", "direction"), lambda s, c: A.Directions(True, **c.pos)),
    (("every", "match", "of"), lambda s, c: s.every_match(c)),
    (("every",), lambda s, c: s.quantified(c, lambda *a, **p: A.AnyAll("every", *a, **p))),
    (("items",), lambda s, c: s.items_of(c)),
    (("height", "of"), _op(A.Height)),
    (("width", "of"), _op(A.Width)),
    (("columns", "of"), _op(A.Columns)),
    *(((corner, "of"), _op(A.Corner, corner)) for corner in sorted(A.CORNERS)),
    (("direction", "called"), lambda s, c: A.DirectionCalled(s.atom(c), **c.pos)),
    (("place", "where"), lambda s, c: s.place_where(c)),
    (("places", "in"), lambda s, c: s.places_in(c)),
    (("places", "of"), _op(A.RoadPlaces)),
    (("neighbors", "of"), lambda s, c: s.neighbors(c, eight=False)),
    (("span", "from"), lambda s, c: s.two(c, A.SpanRange, "to")),
    (("overlap", "of"), lambda s, c: s.two(c, A.Overlap, "and")),
    (("groups", "of"), _op(A.Groups)),
    (("roads", "from"), lambda s, c: s.two(c, A.RoadsFrom, "in")),
    (("order", "of"), lambda s, c: s.topo_order(c)),
    (("smallest",), lambda s, c: s.smallest(c)),
    (("path", "of"), lambda s, c: A.PathOf(s.name(c), **c.pos)),
]


#: Heads that match without an article although their first word is not reserved:
#: * `how many X in xs` and `any X in xs where …`: the spec writes them without an article, and their
#:   head cannot be mistaken for a name (`how` needs `many`; `any` needs `NAME in|and`, see head_ok).
#: * `sum of`: the spec decision names it with the reserved heads, and `Report sum of xs.` is common
#:   prose. `sum` itself stays a name, so a name `sum` directly before `of` still reads as this form;
#:   write `the sum` for the aggregate and avoid naming a value `sum`. A recipe `sum of` would hide
#:   this form, so `recipe_name_problem` rejects it (a recipe `sum with` is fine).
_ARTICLE_FREE_HEADS = frozenset({("how", "many"), ("any",), ("sum", "of")})

#: Heads that match without an article before them (spec: Decisions, "Article before a value form"):
#: every head whose first word is reserved (so it is never a name), and the exceptions above. Every
#: other head (`height of`, `values of`, `position of`, …) needs `the` (or `a`/`an`), because its first
#: word is an ordinary name: `the first height of rows`, `items 0 to height of rows`.
ARTICLE_OPTIONAL_HEADS = frozenset(words for words, _ in VALUE_HEADS if words[0] in RESERVED) | _ARTICLE_FREE_HEADS


# --- helpers -------------------------------------------------------------------------------------


def _no_match():
    """The sentence is not of this form at all (its identifying words are missing)."""
    raise _Fail(-1, "")


def _narrator_length(toks: list[Token]) -> int:
    """Number of tokens of a leading narrator (`[ART] NARRATOR`), or 0."""
    k = 1 if toks and toks[0].kind == WORD and toks[0].value in ARTICLES else 0
    if len(toks) > k and toks[k].kind == WORD and toks[k].value in NARRATORS:
        return k + 1
    return 0


#: The search sub-sentences in their fixed order (spec: Grammar reference, `searchbody`).
_SEARCH_ORDER: dict[object, int] = {
    A.SearchState: 0,
    A.SearchStart: 1,
    "next_states": 2,
    A.SearchCost: 3,
    A.SearchOnlyWhere: 4,
    A.SearchAvoiding: 5,
    A.SearchStopWhen: 6,
    A.SearchGuess: 7,
    A.SearchRememberPath: 8,
}
#: Sub-sentence node -> its field of `ast.Search` (SearchStart goes into `starts`).
_SEARCH_FIELDS: dict[type, str] = {
    A.SearchState: "state",
    A.SearchCost: "cost",
    A.SearchOnlyWhere: "only_where",
    A.SearchAvoiding: "avoiding",
    A.SearchStopWhen: "stop_when",
    A.SearchGuess: "guess",
    A.SearchRememberPath: "remember_path",
}
_SEARCH_LABELS: dict[object, str] = {
    A.SearchState: "'A state is …'",
    A.SearchStart: "'Starting from …'",
    "next_states": "'The next states are:'",
    A.SearchCost: "'Every step costs …'",
    A.SearchOnlyWhere: "'Only where …'",
    A.SearchAvoiding: "'Avoiding …'",
    A.SearchStopWhen: "'Stop when …'",
    A.SearchGuess: "'Guessing by …'",
    A.SearchRememberPath: "'Remembering the path.'",
}


def _search_label(result: object) -> str:
    """How an error message names a search sub-sentence (node or `next_states` opener)."""
    key = "next_states" if isinstance(result, _Opener) else type(result)
    return _SEARCH_LABELS[key]


def _starts_with_otherwise(s: Sentence) -> bool:
    words = [t.value for t in s.tokens[:2] if t.kind == WORD]
    return bool(words) and (words[0] == "otherwise" or words[:2] == ["then", "otherwise"])


def _at_front_or_back(c: _Cursor) -> bool:
    """Is c at `at [the] front|back of` (the fixed phrase of Put, tried before indexing)?"""
    k = 2 if c.word(1) in ARTICLES else 1
    return c.word(k) in ("front", "back") and c.word(k + 1) == "of"


def _generator_split(c: _Cursor) -> int | None:
    """Index of the `for each` that makes `the AGG of …` a generator, or None.

    Scans the current expression only: it stops at a ',', 'if' or closing bracket outside brackets.
    """
    depth = 0
    for j in range(c.i, c.end):
        t = c.toks[j]
        if t.kind == SYMBOL and t.value in "([{":
            depth += 1
        elif t.kind == SYMBOL and t.value in ")]}":
            depth -= 1
            if depth < 0:
                return None
        elif depth == 0 and t.kind == SYMBOL and t.value == ",":
            return None
        elif depth == 0 and t.kind == WORD and t.value == "if":
            return None
        elif depth == 0 and t.kind == WORD and t.value == "for" and c.at("each", k=j + 1 - c.i):
            return j
    return None


def _pattern_names(pattern: str) -> tuple[str, ...]:
    """Every `{name}` placeholder of a pattern, in order (`_` included)."""
    names = []
    i = 0
    while (start := pattern.find("{", i)) != -1:
        stop = pattern.find("}", start)
        if stop == -1:
            break
        names.append(pattern[start + 1 : stop].strip())
        i = stop + 1
    return tuple(names)
