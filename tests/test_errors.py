""""Did you mean" suggestions and error tests (spec: Design principle 9, Test strategy -> Error tests)."""

import re

import pytest

from gingerbread import cli, parser
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import WORD, Token, lemma, lex
from gingerbread.parser import FORM_TEMPLATES, STATEMENT_FORMS, SUGGESTION_CUTOFF, parse, suggest

HEADER = "The elves unwrapped the gifts as lines called rows.\n"


def parse_error(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        parse(lex(source))
    return info.value


def cli_error(source: str) -> GingerbreadError:
    """Through the whole pipeline (lex, parse, check), as `gb check` runs it."""
    with pytest.raises(GingerbreadError) as info:
        cli.check_only(source, "day07.gb")
    return info.value


# --- the template catalogue ------------------------------------------------------------------------


def test_every_statement_form_has_a_template():
    missing = [name for name in STATEMENT_FORMS if not FORM_TEMPLATES.get(name)]
    assert missing == []


def test_templates_are_keyed_by_statement_forms_only():
    assert set(FORM_TEMPLATES) == set(STATEMENT_FORMS)


def test_templates_are_unique():
    templates = [t for name in STATEMENT_FORMS for t in FORM_TEMPLATES[name]]
    assert len(templates) == len(set(templates))


SLOT_VALUES = {
    "NAME": "n",
    "X": "1",
    "KEY": "1",
    "VALUES": "xs",
    "COND": "yes",
    "N": "2",
    "KIND": "stocking",
    "FORMAT": "lines",
    "YEAR": "2026",
    "RECIPE": "recipe",
    "PATTERN": "{a}",
}


def instantiate(template: str) -> str:
    return re.sub(r"\b[A-Z]{2,}\b|\b[XN]\b", lambda m: SLOT_VALUES[m.group()], template)


def _form_tokens(sentence) -> list[Token]:
    """The tokens a statement form sees: without the final '.'/':' and with a narrator stripped (as
    `_Parser.sentence` does when a statement verb follows)."""
    toks = sentence.tokens[:-1]
    n = parser._narrator_length(toks)
    if n and lemma(toks[n].value):
        verb = toks[n]
        toks = [Token(WORD, lemma(verb.value), verb.text, verb.line, verb.col), *toks[n + 1 :]]
    return toks


@pytest.mark.parametrize(
    ("name", "template"),
    [(name, t) for name in STATEMENT_FORMS for t in FORM_TEMPLATES[name]],
    ids=[t for name in STATEMENT_FORMS for t in FORM_TEMPLATES[name]],
)
def test_template_matches_its_own_form(name, template):
    """Fill the slots in: the sentence must match the form the template belongs to, and only it."""
    (sentence,) = lex(instantiate(template))
    p = parser._Parser({(("recipe",), "of"): 1}, check_unique=True)
    ctx = parser._Ctx(sentence.line, sentence.text, sentence.opens_block, sentence.tokens[-1])
    getattr(p, "s_" + name)(parser._Cursor(_form_tokens(sentence), ctx))  # raises _Fail if not
    p.sentence(sentence)  # check_unique: no other form matches as well


def test_a_filled_in_template_suggests_its_template_first():
    for name in STATEMENT_FORMS:
        for template in FORM_TEMPLATES[name]:
            (sentence,) = lex(instantiate(template))
            assert suggest(sentence.tokens[:-1], sentence.opens_block)[0] == template


# --- wrong sentences ---------------------------------------------------------------------------------

#: (source, line of the bad sentence, a template that must be among the suggestions)
WRONG = [
    # the sentences the issue names
    ("Put x in q.\n", 1, "Put X into NAME."),
    ("Increase x with 1.\n", 1, "Increase NAME by X."),
    ("For each x of xs:\n    Stop.\n", 1, "For each NAME in VALUES:"),
    ("Santa gives a star for x.\n", 1, "Santa receives a star for X."),
    ("x is 3.\n", 1, "NAME is now X."),
    ("x is 3.\n", 1, "X is called NAME."),
    ("Take from q.\n", 1, "Take NAME from NAME."),
    ("If x:\n    Stop.\nOtherwise if:\n    Stop.\n", 3, "Otherwise if COND:"),
    # `Let x = 3.` stops in the lexer ('=' is no symbol); see test_let_with_equals_sign
    ("Let x == 3.\n", 1, "Let NAME be X."),
    ("Let x to 3.\n", 1, "Let NAME be X."),
    # more, mostly inside programs, so the line number is not 1
    (HEADER + "Part one:\n    Put beam in the queue.\n", 3, "Put X into NAME."),
    (HEADER + "Part one:\n    Rudolph increased x with 2.\n", 3, "Increase NAME by X."),
    (HEADER + "Part one:\n    Multiply x with 2.\n", 3, "Multiply NAME by X."),
    (HEADER + "A stocking named seen.\n", 2, "A KIND called NAME."),
    (HEADER + "Into a sack called s put 1.\n", 2, "Into a KIND called NAME, put X, X."),
    (HEADER + "Part one:\n    Remove x of s.\n", 3, "Remove X from NAME."),
    (HEADER + "Part one:\n    We took a place out of q.\n", 3, "Take NAME from NAME."),
    (HEADER + "Part one:\n    Repeat 3 time:\n        Stop.\n", 3, "Repeat N times:"),
    (HEADER + "Part one:\n    Repeat until x is stable:\n        Stop.\n", 3, "Repeat until NAME stops changing:"),
    (HEADER + "Part one:\n    For every x from 1 until 9:\n        Stop.\n", 3, "For every NAME from X to X:"),
    (HEADER + "Part one:\n    For every pair a, b in xs:\n        Stop.\n", 3, "For every pair NAME and NAME in VALUES:"),
    (HEADER + "Part one:\n    For x in rows:\n        Stop.\n", 3, "For each NAME in VALUES:"),
    (HEADER + "Part one:\n    If x > 3.\n", 3, "If COND:"),
    (HEADER + "Part one:\n    While:\n        Stop.\n", 3, "While COND:"),
    (HEADER + "Part one:\n    Unpack pair to a and b.\n", 3, "Unpack X into NAME and NAME."),
    (HEADER + "Part one:\n    Swap a with b.\n", 3, "Swap NAME and NAME."),
    (HEADER + "Part one:\n    Add 1 to x.\n", 3, "Add X to KEY in NAME."),
    (HEADER + "Part one:\n    Rotate xs 3.\n", 3, "Rotate NAME by X."),
    (HEADER + "Part one:\n    Join a with b in f.\n", 3, "Join X and X in NAME."),
    (HEADER + "Part one:\n    Read line as pattern.\n", 3, 'Read X as "PATTERN".'),
    (HEADER + "Part one:\n    Show.\n", 3, "Show NAME."),
    (HEADER + "Part one:\n    Whisper.\n", 3, "Whisper X."),
    (HEADER + "Part one:\n    Increase x by.\n", 3, "Increase NAME by X."),
    (HEADER + "Part three:\n    Stop.\n", 2, "Part N:"),
    (HEADER + "Part one:\n    Santa receive star.\n", 3, "Santa receives a star for X."),
    (HEADER + "Part one:\n    Then put x in q.\n", 3, "Put X into NAME."),
    (HEADER + "Part one:\n    For each x in rows:\n        If x is 1:\n            x is 3.\n", 5, "NAME is now X."),
]  # fmt: skip


@pytest.mark.parametrize(("source", "line", "template"), WRONG, ids=[f"{k}-{w[2]}" for k, w in enumerate(WRONG)])
def test_wrong_sentence_has_line_and_suggestion(source, line, template):
    err = parse_error(source)
    assert err.line == line
    assert template in err.suggestions
    assert 1 <= len(err.suggestions) <= 3
    assert err.format("day07.gb").startswith(f"day07.gb line {line}: ")


def test_at_least_20_wrong_sentences():
    assert len({w[0] for w in WRONG}) >= 20


def test_let_with_equals_sign():
    err = cli_error("Let x = 3.\n")
    assert err.line == 1
    assert "Let NAME be X." in err.suggestions


def test_let_with_equals_sign_is_still_a_line_error():
    err = cli_error(HEADER + "Let x = 3.\n")
    assert err.line == 2


def test_unknown_sentence_says_i_dont_understand():
    err = parse_error(HEADER + "Part one:\n    Let beam be 1.\n    The elves fly away.\n")
    assert err.line == 4
    assert err.message == 'I don\'t understand "The elves fly away."'


def test_sentence_without_known_words_gets_no_guess():
    err = parse_error("Frobnicate the gizmo.\n")
    assert err.message == 'I don\'t understand "Frobnicate the gizmo."'
    assert err.suggestions == []
    assert err.format("day07.gb") == 'day07.gb line 1: I don\'t understand "Frobnicate the gizmo."'


def test_specific_message_is_kept_and_gets_suggestions():
    err = parse_error("Put x in q.\n")
    assert "'into NAME' or 'at the front of NAME'" in err.message
    assert err.suggestions[0] == "Put X into NAME."


def test_suggestions_are_ranked_closest_first():
    (sentence,) = lex("Take from q.")
    assert suggest(sentence.tokens[:-1]) == [
        "Take NAME from NAME.",
        "Take NAME from the back of NAME.",
        "Take NAME and NAME from NAME.",
    ]


def test_suggestions_respect_the_cutoff_and_limit():
    import difflib

    templates, vocabulary = parser._template_index()
    (sentence,) = lex("Rotate xs 3.")
    words = parser._normalise(sentence.tokens[:-1], vocabulary)
    by_template = {t: w for t, w, _ in templates}
    found = suggest(sentence.tokens[:-1])
    assert len(found) <= 3
    for template in found:
        assert difflib.SequenceMatcher(None, words, by_template[template]).ratio() > SUGGESTION_CUTOFF
    assert len(suggest(sentence.tokens[:-1], limit=1)) == 1


def test_normalise_drops_articles_narrators_and_slots_names():
    _, vocabulary = parser._template_index()
    (sentence,) = lex("Then the elves took a place from the queue.")
    assert parser._normalise(sentence.tokens[:-1], vocabulary) == ("take", "_", "from", "_")
    (sentence,) = lex("Put (1, 2) plus 3 into a stocking.")  # words no template has count as names
    assert parser._normalise(sentence.tokens[:-1], vocabulary) == ("put", "_", "into", "<kind>")


# --- existing specific messages stay -----------------------------------------------------------------


def test_only_santa_receives_stars():
    err = parse_error(HEADER + "Part one:\n    Rudolph receives a star for 3.\n")
    assert err.line == 3
    assert "only Santa receives stars" in err.message
    assert "Santa receives a star for X." in err.suggestions


def test_glued_negative_number():
    err = parse_error(HEADER + "Part one:\n    Let y be x -1.\n")
    assert err.line == 3
    assert "'x - 1'" in err.message


def test_dangling_otherwise():
    err = parse_error(HEADER + "Part one:\n    Stop.\n    Otherwise:\n        Stop.\n")
    assert err.line == 4
    assert "'Otherwise' must follow an 'If' block" in err.message


def test_reserved_word_as_name():
    err = parse_error(HEADER + "Part one:\n    Let let be 1.\n")
    assert err.line == 3
    assert "reserved word" in err.message
    assert "Let NAME be X." in err.suggestions


# --- checker hints (checker.py; verified here through the CLI pipeline) -------------------------------


def test_checker_hint_unknown_kind():
    err = cli_error(HEADER + "Part one:\n    Let bag be the words of rows.\n    Put 1 into bag.\n")
    assert err.line == 4
    assert '"A stocking called bag."' in err.message


def test_checker_hint_is_now_before_definition():
    err = cli_error(HEADER + "Part one:\n    amount is now 3.\n")
    assert err.line == 3
    assert "use 'Let amount be …' first" in err.message


def test_checker_hint_plus_with_a_direction():
    err = cli_error(HEADER + "Part one:\n    Let p be (0, 0).\n    Let q be p plus north.\n")
    assert err.line == 4
    assert "'P moved D'" in err.message


# --- the message shape (errors.GingerbreadError.format) --------------------------------------------------


def test_format_without_suggestions():
    err = GingerbreadError(line=3, message="Part 1 appears twice")
    assert err.format("day07.gb") == "day07.gb line 3: Part 1 appears twice"


def test_format_with_one_suggestion():
    message = 'I don\'t understand "Put beam in the queue."'
    err = GingerbreadError(line=12, message=message, suggestions=["Put X into NAME."])
    assert err.format("day07.gb") == (
        'day07.gb line 12: I don\'t understand "Put beam in the queue." Did you mean: "Put X into NAME."?'
    )


def test_format_with_several_suggestions_one_per_line():
    err = GingerbreadError(line=12, message="expected 'in', found 'of'", suggestions=["A.", "B:", "C.", "D."])
    assert err.format("day07.gb") == (
        "day07.gb line 12: expected 'in', found 'of'. Did you mean:\n"
        '    "A."\n'
        '    "B:"\n'
        '    "C."'
    )


def test_cli_pipeline_error_shows_suggestions():
    source = HEADER + "Part one:\n    Put beam in the queue.\n"
    err = cli_error(source)
    text = err.format("day07.gb")
    assert text.startswith("day07.gb line 3: expected 'into NAME' or 'at the front of NAME' after the value")
    assert text.splitlines()[1] == '    "Put X into NAME."'


def test_santa_received_a_star_is_the_answer_sentence():
    from gingerbread import lexer, parser
    program = parser.parse(lexer.lex("Part one:\n    Santa received a star for 3.\n"))
    assert type(program.parts[0].body[0]).__name__ == "Answer"


def _suggestions(src):
    from gingerbread import cli
    from gingerbread.errors import GingerbreadError
    try:
        cli.transpile(src, "day01.gb")
    except GingerbreadError as err:
        return err.suggestions
    raise AssertionError("expected an error")


def test_no_recipe_templates_without_recipes():
    src = "The elves unwrapped the gifts as lines called rows.\n\nPart one:\n    Print the size of rows.\n"
    assert not any("RECIPE" in s for s in _suggestions(src))


def test_recipe_templates_offered_when_the_program_has_recipes():
    src = (
        "To double of n:\n    Report n times 2.\n\n"
        "Part one:\n    duble of 3.\n"
    )
    assert any("RECIPE" in s for s in _suggestions(src))


def test_habit_verbs_map_to_their_sentence_form():
    base = "The elves unwrapped the gifts as lines called rows.\n\nPart one:\n    "
    assert _suggestions(base + "Print the size of rows.\n")[0] == "Whisper X."
    assert _suggestions(base + "Set x to 3.\n")[0] == "Let NAME be X."


# --- a missing ':' at the end of a block opener ------------------------------------------

PART = HEADER + "\nPart one:\n"  # the program's lines 1-3


def _colon_hint(opener_line: int, continued_on: int) -> str:
    return f"this sentence continues on line {continued_on}; did you forget ':' at the end of line {opener_line}?"


def test_missing_colon_after_if_gives_the_colon_hint():
    err = parse_error(PART + "    Let x be 3.\n    If x is 3\n        Stop.\n")
    assert (err.line, err.message) == (5, _colon_hint(5, 6))
    assert err.column == len("    If x is 3") + 1  # where the ':' belongs
    assert err.suggestions == []


def test_missing_colon_after_for_each_gives_the_colon_hint():
    err = parse_error(PART + "    For each row in rows\n        Whisper row.\n")
    assert (err.line, err.message) == (4, _colon_hint(4, 5))


def test_missing_colon_after_while_gives_the_colon_hint():
    err = parse_error(PART + "    Let x be 0.\n    While x is less than 3\n        Increase x by 1.\n")
    assert (err.line, err.message) == (5, _colon_hint(5, 6))


def test_missing_colon_after_a_part_header_gives_the_colon_hint():
    err = parse_error(HEADER + "\nPart one\n    Whisper 3.\n")
    assert (err.line, err.message) == (3, _colon_hint(3, 4))


def test_colon_hint_names_the_first_continuation_line_and_comes_through_the_cli():
    err = cli_error(PART + "    If 1 is 1\n        Whisper 1,\n            2.\n")
    assert err.format("day07.gb") == "day07.gb line 4: " + _colon_hint(4, 5)


def test_legitimate_continuation_line_parses_without_a_hint():
    program = parse(lex(PART + "    Let x be 1 plus\n        2 plus 3.\n    Whisper x.\n"))
    let, whisper = program.parts[0].body
    assert let.sentence == "Let x be 1 plus 2 plus 3."
    assert type(whisper).__name__ == "Whisper"


def test_joined_sentence_failing_for_another_reason_gets_no_colon_hint():
    # `Let x be 3` + ':' is not a block opener, so the hint would mislead.
    err = parse_error(PART + "    Let x be 3\n        Stop.\n")
    assert "forget ':'" not in err.message
    # A real continuation line with a typo on it keeps the parser's own error.
    err = parse_error(PART + "    Let x be 1 plus\n        2 plus plus 3.\n")
    assert "forget ':'" not in err.message
