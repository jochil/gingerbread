# Gingerbread for VS Code

Syntax highlighting for Gingerbread (`.gb` files). The extension has no code and needs no build
step: it is a TextMate grammar plus a language configuration.

## Install

Symlink the folder into your extensions directory and restart VS Code:

```sh
ln -s "$PWD/editors/vscode-gingerbread" ~/.vscode/extensions/gingerbread
```

For VSCodium the directory is `~/.vscode-oss/extensions/`.

Or package it as a `.vsix` and install that (optional; this needs Node.js):

```sh
cd editors/vscode-gingerbread
npx @vscode/vsce package --no-dependencies --allow-missing-repository --skip-license
code --install-extension gingerbread-0.1.0.vsix
```

`--no-dependencies` matters: the extension has no `node_modules`, and without the flag `vsce`
writes a `.vsix` that holds none of the extension's files. The other two flags skip the questions
about the missing repository field and LICENSE file. `.vscodeignore` keeps `generate.py` out of
the package.

## What gets highlighted

* **Keywords.** Every reserved word of the language. Control words (`If`, `Otherwise`, `While`,
  `Until`, `Repeat`, `For each`, `Stop`, `Skip`, `Report`, `Part`) have their own scope, and so do
  the operator words (`plus`, `minus`, `times`, `divided`, `and`, `or`, `not`, …), the constants
  (`yes`, `no`, `nice`, `naughty`, `nothing`) and the article `the`. Ordinary names, including
  hyphenated ones like `next-beams`, are not coloured.
* **Kind names:** `list`, `sack`, `chimney`, `workshop`, `stocking`, `ledger`, `tally`,
  `floorplan`, `garland`, `family`, `roads`, `span`.
* **Directions and corners:** `north` … `north-west`, and `top-left` … `bottom-right`.
* **Strings**, with escapes (`\"`, `\n`, `\\`), unknown escapes marked as errors, and pattern
  placeholders such as `{name}` and `{_}` in their own scope.
* **Numbers** (`42`, `1_000`, `-1`) and **number words** (`zero` … `twelve`).
* **Notes.** A line starting with `Note:` is a comment, including its continuation lines (lines
  indented further).
* **Narrators.** `The elves`, `Santa`, `the Historian`, `Rudolph`, `They` and `We` at the start of
  a sentence are dimmed like a comment, and the verb after them (`took`, `puts`, `unwrapped`, …) is
  a keyword.
* **The answer sentence.** `Santa receives a star for` is highlighted as one keyword.
* Symbolic operators (`+`, `-`, `*`, `/`, `%`, `**`, `==`, `!=`, `<`, `<=`, `>`, `>=`), commas and the
  sentence-ending `.` and `:`.

The editor settings: `Note:` is the line comment (Toggle Line Comment adds or removes it), brackets
and quotes close automatically, a new line after a line ending in `:` is indented, `Otherwise:`
outdents, folding follows indentation, and `.gb` files use 4 spaces per indent level (the lexer
requires multiples of 4).

## Changing the grammar

Do not edit `syntaxes/gingerbread.tmLanguage.json` by hand. It is generated from the parser's
reserved words, kind names and directions:

```sh
uv run python editors/vscode-gingerbread/generate.py
```

`tests/test_vscode_grammar.py` fails when the committed grammar differs from what the script
generates, so a change to the language's vocabulary must be followed by a regeneration.
