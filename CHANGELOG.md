# Changelog

All notable changes to Gingerbread. Versions follow [semantic versioning](https://semver.org);
before 1.0, a minor version may change the language.

## 0.1.0 (2026-12-01)

The first public release.

* **Language:** tales with shared setup and two parts; numbers, strings, lists and the collections
  (stocking, ledger, tally, sack, chimney, workshop, span, garland, family, map of roads); recipes with
  `remembering`; string patterns (`matches`, `Read … as`, `every match of`); floorplans and
  directions; the `Search` block (shortest and cheapest way, every reachable state, every way, with an
  optional remembered path); combinatoric loops, loops over states with cycle skipping, binary search
  and polygons.
* **Generated Python:** readable, standard library only, runs on Python 3.11 or newer. Each sentence
  is kept as a `# [Ln]` comment, and a hash header protects hand edits.
* **The `gb` command:** `init`, `new` (downloads puzzles with aocd), `build`, `run` (crashes point to
  the `.gb` line; `--pypy` runs on PyPy), `check`, `show`, `watch`, and `--version`.
* **Docs:** a 13-lesson [tutorial](docs/TUTORIAL.md) and the [manual](docs/MANUAL.md), with every
  example tested.
* **Editors:** syntax highlighting for VS Code in `editors/vscode-gingerbread/`.
