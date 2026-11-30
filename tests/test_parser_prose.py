"""Optional articles, `then`, narrators and verb forms (spec: Design principles 2-3, Ambiguity rules)."""

import pytest

import gingerbread.ast as A
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import LEMMAS, lex
from gingerbread.parser import parse

Z = {"line": 0, "sentence": ""}

NARRATORS = ["The elves", "Elves", "Santa", "The Historian", "Historian", "Rudolph", "They", "We"]

#: Each group: sentences that must give the identical AST (first = base). Article variants are written
#: out; `then`, narrators and verb forms are added by `variants()`. Article-less variants use reserved
#: heads only (or `sum of`): before an ordinary head word the article is required.
CORPUS = [
    ["Let n be the size of xs.", "Let n be size of xs."],
    ["Let c be a copy of xs.", "Let c be the copy of xs."],
    ["Let c be a deep copy of xs.", "Let c be the deep copy of xs."],
    ["Let s be xs as a stocking.", "Let s be xs as stocking.", "Let s be xs as the stocking."],
    ["Let x be the sum of y for each y in ys.", "Let x be sum of y for each y in ys."],
    ["Let p be the top-left of grid.", "Let p be a top-left of grid."],
    ["Let n be the length of xs.", "Let n be length of xs."],
    ["Let k be the 3 most common in counts.", "Let k be 3 most common in counts."],
    ["Let d be the four directions.", "Let d be four directions."],
    ["Let y be x to the power of 2.", "Let y be x to power of 2."],
    ["Let f be the first 2 of xs plus the last of xs.", "Let f be first 2 of xs plus last of xs."],
    ["Put x at the front of q.", "Put x at front of q.", "Put x at a front of q."],
    ["Put x into s with priority the size of x.", "Put x into s with priority size of x."],
    ["Take x from the front of q.", "Take x from front of q.", "Take the x from the front of q."],
    ["Take place from queue.", "Take a place from the queue."],
    ["Take x and p from w.", "Take the x and the p from w."],
    ["Remove the first of xs from s.", "Remove first of xs from s."],
    ["Count x in t."],
    ["Add ways to beam minus 1 in t."],
    ["Increase splits by 1."],
    ["Decrease x."],
    ["Multiply x by the size of xs.", "Multiply x by size of xs."],
    ["Unpack pair into a and b."],
    ["Swap a and b."],
    ["Show grid."],
    ["Whisper the first of xs, the last of xs.", "Whisper first of xs, last of xs."],
    ["Report the sum of xs.", "Report sum of xs."],
    ['Read s as "{a}-{b}".'],
    ["A stocking called seen.", "Stocking called seen.", "An stocking called seen."],
    ["Into a tally called t, put x.", "Into tally called t, put x.", "Into the tally called t, put x."],
    ["This is the tale of day 3, 2026.", "This is tale of day 3, 2026."],
    [
        "Unwrap the gifts as a floorplan called g.",
        "Unwrap gifts as floorplan called g.",
        "The elves unwrapped the gifts as a floorplan called g.",
    ],
    ["Santa receives a star for x.", "Santa receives star for x.", "Santa receives the star for x."],
    ["If the size of xs is 0:", "If size of xs is 0:"],
    ["For each x in the words of s:", "For each x in a words of s:"],
    ["For each x in the rest of xs:", "For each x in rest of xs:"],
    ["x is now the rest of xs.", "x is now rest of xs."],
    ["Stop."],
]


def verb_forms(verb: str) -> list[str]:
    return sorted(form for form, lemma in LEMMAS.items() if lemma == verb)


def variants(sentence: str) -> list[str]:
    """The sentence, with a leading `Then`, and (if it starts with a statement verb) with every
    narrator and every -s / past form of the verb."""
    out = [sentence]
    first, _, rest = sentence.partition(" ")
    verb = first.lower().rstrip(".")
    if LEMMAS.get(verb) == verb:
        for narrator in NARRATORS:
            for form in verb_forms(verb):
                tail = f" {rest}" if rest else first[len(verb):]
                out.append(f"{narrator} {form}{tail}")
    return out + [f"Then {s[0].lower()}{s[1:]}" for s in out]


def ast_of(sentence: str) -> A.Node:
    source = sentence + ("\n    Stop." if sentence.endswith(":") else "")
    program = parse(lex(source), check_unique=True)
    nodes = [*program.shared, *([program.header] if program.header else [])]
    (node,) = nodes
    return A.without_positions(node)


CASES = [(group[0], variant) for group in CORPUS for sentence in group for variant in variants(sentence)]


def test_corpus_is_big_enough():
    assert len(CORPUS) >= 30
    assert len(CASES) > 500


@pytest.mark.parametrize(("base", "variant"), CASES, ids=[v for _, v in CASES])
def test_articles_then_and_narrators_do_not_change_the_ast(base, variant):
    assert ast_of(variant) == ast_of(base)


# --- names that look like articles or narrators ------------------------------------------------------


def test_articles_are_names_in_name_slots():
    assert ast_of("Unpack pair into a and b.") == A.Unpack(A.Name("pair", **Z), ("a", "b"), **Z)
    assert ast_of("Swap a and b.") == A.Swap("a", "b", **Z)
    assert ast_of("Take a from q.") == A.Take("a", "q", **Z)
    assert ast_of("Let an be a plus 1.") == A.Let("an", A.BinOp("add", A.Name("a", **Z), A.Int(1, **Z), **Z), **Z)


def test_i_is_a_name_not_a_narrator():
    assert ast_of("Let i be i plus 1.") == A.Let("i", A.BinOp("add", A.Name("i", **Z), A.Int(1, **Z), **Z), **Z)
    assert ast_of("i is now 3.") == A.Reassign("i", A.Int(3, **Z), **Z)
    assert ast_of("I is now 3.") == A.Reassign("i", A.Int(3, **Z), **Z)


def error(source: str) -> GingerbreadError:
    with pytest.raises(GingerbreadError) as info:
        parse(lex(source), check_unique=True)
    return info.value


def test_we_is_reserved():
    err = error("We is now 3.")
    assert err.line == 1
    assert "reserved" in err.message


def test_only_santa_receives_stars():
    assert ast_of("Santa receives a star for x.") == A.Answer(A.Name("x", **Z), **Z)
    for narrator in ("The elves receive", "They received", "Rudolph receives"):
        err = error(f"{narrator} a star for x.")
        assert err.line == 1
        assert "only Santa" in err.message


def test_narrator_is_stripped_only_before_a_statement_verb():
    # `is` is not a statement verb: nothing is stripped, and `rudolph` is a reserved name
    assert "reserved" in error("Rudolph is now 3.").message


def test_verb_forms_need_a_narrator():
    assert "Increases" in error("Increases x by 1.").message


def test_a_recipe_name_cannot_start_with_a_narrator():
    """A narrator is reserved, so `To rudolph count from n:` is rejected at its header.

    This test used to show the unstripped parse winning for the call `Rudolph count from 3.`; a recipe
    name starting with a narrator was the only way to reach that, and recipe names may no longer use
    reserved words.
    """
    with pytest.raises(GingerbreadError) as info:
        parse(lex("To rudolph count from n:\n    Report n.\nRudolph count from 3.\n"))
    assert info.value.line == 1 and "'rudolph', which is a reserved word" in info.value.message


def test_stripped_error_is_reported_when_both_fail():
    err = error("The elves put x in s.")
    assert "into" in err.message


def test_then_is_skipped_before_otherwise():
    source = "If x:\n    Stop.\nThen otherwise:\n    Skip.\n"
    (if_stmt,) = parse(lex(source), check_unique=True).shared
    assert if_stmt.otherwise is not None
