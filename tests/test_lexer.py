import pytest

from gingerbread.errors import GingerbreadError
from gingerbread.lexer import END, INT, LEMMAS, OPEN, STRING, SYMBOL, WORD, Token, lemma, lex


def tokens(source: str) -> list[tuple[str, object]]:
    """(kind, value) pairs of the only sentence in source."""
    [sentence] = lex(source)
    return [(t.kind, t.value) for t in sentence.tokens]


def lex_error(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        lex(source)
    return info.value


# --- Lines, indentation, continuation ---------------------------------------


def test_tab_indentation_reports_its_line():
    err = lex_error("If x is 1:\n\tStop.\n")
    assert err.line == 2
    assert "tab" in err.message


def test_three_space_indentation_reports_its_line():
    err = lex_error("Let x be 1.\n\nIf x is 1:\n   Stop.\n")
    assert err.line == 4
    assert "multiple of 4" in err.message


def test_indent_levels_and_block_openers():
    sentences = lex("If x is 1:\n    While yes:\n        Stop.\nSkip.\n")
    assert [s.indent for s in sentences] == [0, 1, 2, 0]
    assert [s.opens_block for s in sentences] == [True, True, False, False]


def test_blank_lines_are_dropped_and_lines_keep_their_numbers():
    sentences = lex("\nLet x be 1.\n   \n\nLet y be 2.\n")
    assert [s.line for s in sentences] == [2, 5]


def test_continuation_lines_join_with_one_space_and_keep_the_first_line():
    source = "Let x be\n        1 plus\n    2.\nStop.\n"
    first, second = lex(source)
    assert first.line == 1
    assert first.text == "Let x be 1 plus 2."
    assert [(t.kind, t.value) for t in first.tokens] == [
        (WORD, "let"), (WORD, "x"), (WORD, "be"), (INT, 1), (WORD, "plus"), (INT, 2), (END, "."),
    ]
    assert [t.line for t in first.tokens] == [1, 1, 1, 2, 2, 3, 3]
    assert second.line == 4


def test_continuation_joins_are_recorded_with_line_and_token_index():
    first, second = lex("Let x be\n        1 plus\n    2.\nStop.\n")
    assert first.joins == [(2, 3), (3, 5)]
    assert first.tokens[3].line == 2 and first.tokens[5].line == 3
    assert second.joins == []


def test_notes_record_no_joins():
    [note] = lex("Note: a long\n    remark.\n")
    assert note.joins == []


def test_deeper_line_after_a_full_stop_is_not_a_continuation():
    sentences = lex("Stop.\n    Skip.\n")
    assert [(s.text, s.indent) for s in sentences] == [("Stop.", 0), ("Skip.", 1)]


def test_sentence_text_strips_indentation():
    [_, sentence] = lex("Part one:\n    Santa receives a star for splits.\n")
    assert sentence.text == "Santa receives a star for splits."
    assert sentence.col == 5
    assert sentence.tokens[0].col == 5


def test_sentence_must_end_with_full_stop_or_colon():
    err = lex_error("Let x be 1\nStop.\n")
    assert err.line == 1


def test_full_stop_in_the_middle_is_an_error():
    err = lex_error("Stop. Skip.\n")
    assert err.line == 1 and err.column == 5


def test_colon_in_the_middle_is_an_error():
    err = lex_error("If x: stop.\n")
    assert err.line == 1 and err.column == 5


# --- Notes ------------------------------------------------------------------


def test_note_line_becomes_a_note_sentence():
    [note] = lex('Note: anything here. Even "unclosed or: odd - stuff\n')
    assert note.is_note
    assert note.text == 'Note: anything here. Even "unclosed or: odd - stuff'
    assert note.note == 'anything here. Even "unclosed or: odd - stuff'
    assert note.tokens == []


def test_note_keeps_its_indent_and_line():
    [_, note] = lex("Part one:\n    Note: count splits.\n")
    assert (note.is_note, note.indent, note.line, note.note) == (True, 1, 2, "count splits.")


# --- Tokens -----------------------------------------------------------------


def test_hyphenated_name_is_one_word():
    assert tokens("Put beam into next-beams.") == [
        (WORD, "put"), (WORD, "beam"), (WORD, "into"), (WORD, "next-beams"), (END, "."),
    ]


def test_spaced_minus_is_three_tokens_and_glued_minus_is_a_name():
    assert tokens("Let c be a - b.")[3:6] == [(WORD, "a"), (SYMBOL, "-"), (WORD, "b")]
    assert tokens("Let c be a-b.")[3:5] == [(WORD, "a-b"), (END, ".")]


def test_corner_and_diagonal_words_are_single_words():
    assert tokens("Let p be the top-left of grid moved north-east.")[4] == (WORD, "top-left")
    assert tokens("Let p be the top-left of grid moved north-east.")[-2] == (WORD, "north-east")


def test_minus_glued_to_a_number_is_an_error():
    assert "spaces around a minus" in lex_error("Let x be 3-4.\n").message


def test_words_are_lowercased_and_keep_their_spelling():
    [sentence] = lex("Santa receives a star for Splits.")
    santa, *_, splits, _ = sentence.tokens
    assert (santa.value, santa.text) == ("santa", "Santa")
    assert (splits.value, splits.text, splits.col) == ("splits", "Splits", 27)


def test_string_with_escaped_quotes_and_full_stop_then_end():
    [sentence] = lex(r'Whisper "say \"hi\"." and "a\nb".')
    kinds = [(t.kind, t.value) for t in sentence.tokens]
    assert kinds == [(WORD, "whisper"), (STRING, 'say "hi".'), (WORD, "and"), (STRING, "a\nb"), (END, ".")]
    assert sentence.tokens[1].text == r'"say \"hi\"."'


def test_pattern_with_colon_and_braces_is_string_content():
    assert tokens('If s matches "{name}: {a}-{b}":') == [
        (WORD, "if"), (WORD, "s"), (WORD, "matches"), (STRING, "{name}: {a}-{b}"), (OPEN, ":"),
    ]


def test_unclosed_string_is_an_error():
    err = lex_error('Whisper "oops.\n')
    assert err.line == 1 and err.column == 9


def test_part_one_header():
    [sentence] = lex("Part one:")
    assert [(t.kind, t.value) for t in sentence.tokens] == [(WORD, "part"), (INT, 1), (OPEN, ":")]
    assert sentence.tokens[1].text == "one"
    assert sentence.opens_block


def test_number_words_become_ints():
    assert tokens("Let n be zero plus Twelve plus the eight neighbors.") == [
        (WORD, "let"), (WORD, "n"), (WORD, "be"), (INT, 0), (WORD, "plus"), (INT, 12), (WORD, "plus"),
        (WORD, "the"), (INT, 8), (WORD, "neighbors"), (END, "."),
    ]


def test_integers_with_underscores():
    assert tokens("Let n be 1_000_000.")[3] == (INT, 1_000_000)


def test_negative_literals_in_tuples_and_lists():
    assert tokens("Let d be (-1, 0).")[3:9] == [
        (SYMBOL, "("), (INT, -1), (SYMBOL, ","), (INT, 0), (SYMBOL, ")"), (END, "."),
    ]
    assert tokens("Let d be [-3, 4].")[4] == (INT, -3)
    assert tokens("Let d be (0, -1).")[6] == (INT, -1)
    assert tokens("Let d be -3.")[3] == (INT, -3)
    assert tokens("Let d be 2*-3.")[3:6] == [(INT, 2), (SYMBOL, "*"), (INT, -3)]


def test_minus_one_after_a_name_is_a_negative_literal_not_subtraction():
    # Documented choice: symbolic minus needs spaces, so `x -1` is two operands (a parse error later).
    assert tokens("Let d be x -1.")[3:5] == [(WORD, "x"), (INT, -1)]
    assert tokens("Let d be x - 1.")[3:6] == [(WORD, "x"), (SYMBOL, "-"), (INT, 1)]


def test_unary_minus_before_a_name_is_a_symbol():
    assert tokens("Let d be -x.")[3:5] == [(SYMBOL, "-"), (WORD, "x")]


def test_all_symbols():
    source = "Let x be ( ) [ ] { } , + - * / % ** < > <= >= == != 1."
    symbols = [t.value for t in lex(source)[0].tokens if t.kind == SYMBOL]
    assert symbols == "( ) [ ] { } , + - * / % ** < > <= >= == !=".split()


def test_unknown_character_is_an_error_with_column():
    err = lex_error("Let x be 1 ; 2.\n")
    assert (err.line, err.column) == (1, 12)


def test_number_glued_to_letters_is_an_error():
    assert lex_error("Let x be 3x.\n").line == 1


def test_lexer_drops_nothing():
    assert [v for _, v in tokens("Then the elves took a place from the queue.")] == [
        "then", "the", "elves", "took", "a", "place", "from", "the", "queue", ".",
    ]


def test_token_line_and_column():
    [_, sentence] = lex("Part one:\n    Let x be 10.\n")
    assert sentence.tokens[3] == Token(INT, 10, "10", 2, 14)


# --- Lemmas -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("form", "verb"),
    [
        ("increases", "increase"), ("increased", "increase"), ("took", "take"), ("puts", "put"),
        ("put", "put"), ("read", "read"), ("found", "find"), ("wrote", "write"), ("let", "let"),
        ("swapped", "swap"), ("unwrapped", "unwrap"), ("unwraps", "unwrap"), ("multiplies", "multiply"),
        ("multiplied", "multiply"), ("searches", "search"), ("goes", "go"), ("removed", "remove"),
        ("counted", "count"), ("whispers", "whisper"), ("reports", "report"), ("takes", "take"),
    ],
)
def test_lemmas(form, verb):
    assert LEMMAS[form] == verb
    assert lemma(form) == verb


def test_lemma_of_unknown_word_is_none():
    assert lemma("receives") is None
    assert lemma("puted") is None
    assert lemma("splits") is None


def test_lemma_ignores_case():
    assert lemma("Increases") == "increase"


# --- Example 1 from the spec ------------------------------------------------

EXAMPLE_1 = """\
This is the tale of day 7, 2025.
The elves unwrapped the gifts as lines called rows.
The position of "S" in the first of rows is called start.

Part one:
    A stocking called beams holds start.
    0 is called splits.
    For each row in rows:
        A stocking called next-beams.
        For each beam in beams:
            If row at beam is "^":
                Increase splits by 1.
                Put beam minus 1 into next-beams.
                Put beam plus 1 into next-beams.
            Otherwise:
                Put beam into next-beams.
        beams is now next-beams.
    Santa receives a star for splits.

Part two:
    A tally called timelines holds start.
    For each row in rows:
        A tally called next-timelines.
        For each beam and ways in timelines:
            If row at beam is "^":
                Add ways to beam minus 1 in next-timelines.
                Add ways to beam plus 1 in next-timelines.
            Otherwise:
                Add ways to beam in next-timelines.
        timelines is now next-timelines.
    Santa receives a star for the total of timelines.
"""


def test_example_1_structure():
    sentences = lex(EXAMPLE_1)
    assert len(sentences) == 29
    assert [s.line for s in sentences] == [1, 2, 3, *range(5, 19), *range(20, 32)]
    assert [s.indent for s in sentences] == [
        0, 0, 0,
        0, 1, 1, 1, 2, 2, 3, 4, 4, 4, 3, 4, 2, 1,
        0, 1, 1, 2, 2, 3, 4, 4, 3, 4, 2, 1,
    ]
    assert [s.line for s in sentences if s.opens_block] == [5, 8, 10, 11, 15, 20, 22, 24, 25, 28]
    assert not any(s.is_note for s in sentences)
    assert sentences[16].text == "Santa receives a star for splits."


def test_example_1_token_streams():
    by_line = {s.line: [(t.kind, t.value) for t in s.tokens] for s in lex(EXAMPLE_1)}
    assert by_line[1] == [
        (WORD, "this"), (WORD, "is"), (WORD, "the"), (WORD, "tale"), (WORD, "of"), (WORD, "day"),
        (INT, 7), (SYMBOL, ","), (INT, 2025), (END, "."),
    ]
    assert by_line[3][2:4] == [(WORD, "of"), (STRING, "S")]
    assert by_line[5] == [(WORD, "part"), (INT, 1), (OPEN, ":")]
    assert by_line[11] == [
        (WORD, "if"), (WORD, "row"), (WORD, "at"), (WORD, "beam"), (WORD, "is"), (STRING, "^"), (OPEN, ":"),
    ]
    assert by_line[13] == [
        (WORD, "put"), (WORD, "beam"), (WORD, "minus"), (INT, 1), (WORD, "into"), (WORD, "next-beams"), (END, "."),
    ]
    assert by_line[20] == [(WORD, "part"), (INT, 2), (OPEN, ":")]
