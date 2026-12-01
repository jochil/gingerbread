# Contributing

Thanks for helping with Gingerbread! Bug reports, puzzles that Gingerbread can't express yet, and
pull requests are all welcome.

## Set up

You need [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/jochil/gingerbread
cd gingerbread
uv sync
uv run pytest
```

`uv run gb …` runs your working copy of `gb`. Run it inside a workspace made with `gb init`
(an empty folder anywhere is fine).

## How the code is laid out

`gingerbread/` holds the pipeline: `lexer.py` → `parser.py` (builds the AST in `ast.py`) →
`checker.py` (names, kinds, scopes) → `emit.py` and `helpers.py` (the Python). `cli.py` is the `gb`
command. [docs/SPEC.md](docs/SPEC.md) describes every rule, including the exact shape of the
generated Python.

## Making a change

* **Tests:** every change comes with tests, and `uv run pytest` must pass with nothing skipped. CI
  runs it on Linux, macOS and Windows with Python 3.11 to 3.13. See [tests/README.md](tests/README.md)
  for how to add a golden case (exact generated Python) or a port of a past puzzle.
* **Generated code:** it must stay readable, use only the standard library and compile on
  Python 3.11. If you change what `gb` writes, update the golden files in `tests/cases/`.
* **Docs:** a new or changed sentence form goes into [docs/MANUAL.md](docs/MANUAL.md) with a tested
  example: a ```gingerbread block, followed by ```input and ```output blocks if it reads input. A
  design decision goes into the Decisions table in `docs/SPEC.md`.
* **Language changes:** new sentence forms change the language for everyone, so please open an
  issue to discuss them before you write the code.
* **Commits:** use [conventional commits](https://www.conventionalcommits.org), such as
  `feat(parser): …`, `fix(checker): …` or `docs: …`.

## Advent of Code etiquette

Don't commit real puzzle inputs: Advent of Code asks people not to share them. Official example
inputs are fine in tests and docs. Describe puzzles in your own words instead of copying their
text.
