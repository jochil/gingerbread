# Gingerbread

Gingerbread is a small prose-like language for Advent of Code that transpiles to readable Python.
You write `dayNN.gb` as short sentences; `gb` generates a plain `dayNN.py` next to it, with every
sentence kept as a comment, standard library only. New to it? Start with the step-by-step
**[tutorial](docs/TUTORIAL.md)**: 13 short lessons, from your first tale to a full puzzle.

```gingerbread
This is the tale of day 1, 2026.
The elves unwrapped the gifts as number lines called reports.

Part one:
    Santa receives a star for the sum of x for each x in the first of reports.
```

Quick start, in a repo with one folder per day (`YEAR/dayNN/`):

```sh
uv run gb new 2026 1             # folder, input and examples via aocd, day01.gb from template.gb
cd 2026/day01                    # then edit day01.gb
uv run gb run --example 1        # build day01.py and run it on input_example1
uv run gb watch --example 1      # rebuild and rerun on every save
uv run gb run                    # run on the real input
```

`gb new` downloads puzzles with [aocd](https://github.com/wimglenn/advent-of-code-data); install
the `aocd` extra for it.

Learn the language in **[docs/MANUAL.md](docs/MANUAL.md)**: quick start, a 10-minute tour, a cheat
sheet, a Python → Gingerbread phrasebook and the common errors. The full design is in
`docs/SPEC.md`; the transpiler lives in `gingerbread/` and its tests in `tests/` (run them with
`uv run pytest`).
