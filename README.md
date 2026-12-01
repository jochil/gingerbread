# Gingerbread

Gingerbread is a small prose-like language for [Advent of Code](https://adventofcode.com) that
transpiles to readable Python. You write `dayNN.gb` as short sentences; `gb` generates a plain
`dayNN.py` next to it, with every sentence kept as a comment, standard library only. New to it?
Start with the step-by-step **[tutorial](docs/TUTORIAL.md)**: 13 short lessons, from your first tale
to a full puzzle.

Here is part one of 2025 day 1, where a safe's dial starts at 50 and you count how often a rotation
leaves it at 0:

```gingerbread
This is the tale of day 1, 2025.
The elves unwrapped the gifts as lines called rotations.

Part one:
    Let dial be 50.
    0 is called zeros.
    For each rotation in rotations:
        Let clicks be the number in rotation.
        If rotation starts with "L":
            dial is now (dial minus clicks) modulo 100.
        Otherwise:
            dial is now (dial plus clicks) modulo 100.
        If dial is 0:
            Increase zeros.
    Santa receives a star for zeros.
```

## Install

Gingerbread needs Python 3.11 or newer and has no dependencies. Install the `gb` command with
[uv](https://docs.astral.sh/uv/) (or `pipx`):

```sh
uv tool install "gingerbread[aocd] @ git+https://github.com/jochil/gingerbread"
```

The `[aocd]` extra adds [aocd](https://github.com/wimglenn/advent-of-code-data), which `gb new` uses
to download puzzle inputs. Leave it out if you save the input files yourself.

## Quick start

```sh
cd advent-of-code                # any folder for your solutions
gb init                          # writes gingerbread.toml and template.gb
gb new 2025 1                    # 2025/day01 with input and examples via aocd, day01.gb from template.gb
cd 2025/day01                    # then edit day01.gb
gb run --example 1               # build day01.py and run it on input_example1
gb watch --example 1             # rebuild and rerun on every save
gb run                           # run on the real input
```

Advent of Code asks you not to share your puzzle inputs: if your solutions folder is a git
repository, add `input` and `input_*` to its `.gitignore`.

Learn the language in **[docs/MANUAL.md](docs/MANUAL.md)**: quick start, a 10-minute tour, a cheat
sheet, a Python → Gingerbread phrasebook and the common errors. For `.gb` highlighting in VS Code,
see [editors/vscode-gingerbread](editors/vscode-gingerbread).

## Development

```sh
uv sync
uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to make a change, and [CHANGELOG.md](CHANGELOG.md) for
what's new.

The transpiler lives in `gingerbread/`, its tests in `tests/` (see [tests/README.md](tests/README.md)),
and the design notes in `docs/SPEC.md`.

## License

[MIT](LICENSE)
