"""The examples in docs/MANUAL.md, docs/TUTORIAL.md and README.md are tested.

Fenced blocks, by tag:

* ```gingerbread: must transpile without errors. A block is a complete program if a line at the top
  level starts with `This is the tale`, `Part ` or contains `unwrapped the gifts`. Any other block is a
  fragment: it is put inside `Part one:` of a program that unwraps the input `as lines called rows`.
  If the next block is ```input, the program is run on it; if the block after that is ```output,
  the printed text must match it exactly.
* ```gingerbread-error: a complete program that must fail. The next block (```text) holds the exact
  error, as `gb` prints it for `day01.gb`.
* ```python: must appear verbatim in the Python of the nearest ```gingerbread block above it.
* ```text, ```sh and others are not checked (use ```text for features that come later).

Tables whose header row is `| Gingerbread | Python |` are checked against the ```gingerbread blocks of
the same section (since the last heading): every `code` span in the first column must appear in one of
those blocks, and every `code` span in the second column in the Python they transpile to.

Also checked: every `gb ...` command shown in the manual is accepted by the real CLI, and template.gb
(what `gb new` copies) transpiles and runs. Every ```gingerbread block in docs/TUTORIAL.md must have its
```input and ```output, and README.md and the manual must link to the tutorial.
"""

import pathlib
import re
import shlex
from dataclasses import dataclass, field

import pytest

from gingerbread import cli
from gingerbread.errors import GingerbreadError
from test_golden import compile_on_python_311, run_python

REPO = pathlib.Path(__file__).resolve().parent.parent
MANUAL = REPO / "docs" / "MANUAL.md"
README = REPO / "README.md"
TUTORIAL = REPO / "docs" / "TUTORIAL.md"
DOCS = [MANUAL, README, TUTORIAL]

WRAPPER = "The elves unwrapped the gifts as lines called rows.\n\nPart one:\n"


@dataclass
class Block:
    doc: str
    line: int  # line of the opening fence
    tag: str
    text: str
    section: int  # index of the heading the block is under

    @property
    def where(self) -> str:
        return f"{self.doc}:{self.line}"


@dataclass
class Table:
    doc: str
    line: int
    section: int
    rows: list[tuple[int, list[str]]] = field(default_factory=list)  # (line, cells)


FENCE = re.compile(r"^```(\S*)\s*$")
HEADING = re.compile(r"^#{1,6} ")


def split_doc(path: pathlib.Path) -> tuple[list[Block], list[Table]]:
    blocks, tables = [], []
    section = 0
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        fence = FENCE.match(line)
        if fence:
            start = i
            i += 1
            body = []
            while not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            blocks.append(Block(path.name, start + 1, fence[1], "\n".join(body) + "\n", section))
        elif HEADING.match(line):
            section += 1
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1]):
            table = Table(path.name, i + 1, section)
            header = cells(line)
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                table.rows.append((i + 1, cells(lines[i])))
                i += 1
            if header[:2] == ["Gingerbread", "Python"]:
                tables.append(table)
            continue
        i += 1
    return blocks, tables


def cells(row: str) -> list[str]:
    parts = re.split(r"(?<!\\)\|", row.strip().strip("|"))
    return [part.strip().replace("\\|", "|") for part in parts]


def code_spans(cell: str) -> list[str]:
    return re.findall(r"`([^`]+)`", cell)


def is_complete(text: str) -> bool:
    top = [line for line in text.splitlines() if line and not line.startswith(" ")]
    return any(
        line.startswith(("This is the tale", "Part ")) or "unwrapped the gifts" in line for line in top
    )


def program(block: Block) -> str:
    if is_complete(block.text):
        return block.text
    return WRAPPER + "".join(f"    {line}\n" if line else "\n" for line in block.text.splitlines())


def transpile(source: str) -> str:
    return cli.transpile(source, "day01.gb")


ALL = {doc.name: split_doc(doc) for doc in DOCS}
BLOCKS = [block for blocks, _ in ALL.values() for block in blocks]
TABLES = [table for _, tables in ALL.values() for table in tables]
GB_BLOCKS = [b for b in BLOCKS if b.tag == "gingerbread"]
ERROR_BLOCKS = [b for b in BLOCKS if b.tag == "gingerbread-error"]


def following(block: Block, k: int = 1) -> Block | None:
    blocks = [b for b in BLOCKS if b.doc == block.doc]
    index = blocks.index(block) + k
    return blocks[index] if index < len(blocks) else None


def test_the_manual_has_examples():
    assert len([b for b in GB_BLOCKS if b.doc == MANUAL.name]) >= 20
    assert len(ERROR_BLOCKS) >= 5
    assert len(TABLES) >= 8
    assert any(b.doc == README.name for b in GB_BLOCKS)


def test_readme_links_to_the_manual():
    assert "docs/MANUAL.md" in README.read_text(encoding="utf-8")


def test_readme_and_manual_link_to_the_tutorial():
    assert "docs/TUTORIAL.md" in README.read_text(encoding="utf-8")
    assert "(TUTORIAL.md)" in MANUAL.read_text(encoding="utf-8")


def test_every_tutorial_program_shows_its_output():
    blocks = [b for b in GB_BLOCKS if b.doc == TUTORIAL.name]
    assert len(blocks) >= 20
    for block in blocks:
        given, expected = following(block), following(block, 2)
        assert given is not None and given.tag == "input", f"{block.where}: needs an ```input block after it"
        assert expected is not None and expected.tag == "output", f"{block.where}: needs an ```output block"


@pytest.mark.parametrize("block", GB_BLOCKS, ids=lambda b: b.where)
def test_gingerbread_block_transpiles(block, tmp_path):
    python = transpile(program(block))
    given = following(block)
    if given is None or given.tag != "input":
        return
    stdout = run_python(python, given.text, tmp_path)
    expected = following(block, 2)
    if expected is not None and expected.tag == "output":
        assert stdout == expected.text


@pytest.mark.parametrize("block", ERROR_BLOCKS, ids=lambda b: b.where)
def test_error_block_gives_the_documented_error(block):
    assert is_complete(block.text), "error examples must be complete programs, so line numbers are real"
    message = following(block)
    assert message is not None and message.tag == "text", "an error example needs a ```text block after it"
    with pytest.raises(GingerbreadError) as err:
        transpile(block.text)
    assert err.value.format("day01.gb") == message.text.strip()


@pytest.mark.parametrize("block", [b for b in BLOCKS if b.tag == "python"], ids=lambda b: b.where)
def test_python_block_is_what_gb_writes(block):
    above = [b for b in GB_BLOCKS if b.doc == block.doc and b.line < block.line]
    assert above, "a ```python block needs a ```gingerbread block above it"
    assert block.text in transpile(program(above[-1]))


@pytest.mark.parametrize("table", TABLES, ids=lambda t: f"{t.doc}:{t.line}")
def test_table_matches_its_examples(table):
    blocks = [b for b in GB_BLOCKS if b.doc == table.doc and b.section == table.section]
    assert blocks, "a | Gingerbread | Python | table needs a ```gingerbread block in its section"
    gingerbread = " ".join(" ".join(b.text.split()) for b in blocks)
    python = "\n".join(transpile(program(b)) for b in blocks)
    for line, row in table.rows:
        for span in code_spans(row[0]):
            assert " ".join(span.split()) in gingerbread, f"line {line}: `{span}` is not in the section's examples"
        for span in code_spans(row[1]):
            assert span in python, f"line {line}: `{span}` is not in the generated Python"


def test_examples_compile_on_python_311(tmp_path):
    files = []
    for k, block in enumerate(GB_BLOCKS):
        target = tmp_path / f"example{k}.py"
        target.write_text(transpile(program(block)), encoding="utf-8", newline="\n")
        files.append(target)
    compile_on_python_311(files)


GB_COMMAND = re.compile(r"`(gb [^`]+)`")


def test_documented_gb_commands_exist():
    parser = cli.build_parser()
    commands = set()
    for doc in DOCS:
        for match in GB_COMMAND.finditer(doc.read_text(encoding="utf-8")):
            commands.add(match[1].split("#")[0].strip())
    for blocks, _ in ALL.values():
        for block in blocks:
            if block.tag == "sh":
                for line in block.text.splitlines():
                    line = line.split("#")[0].strip()
                    if line.startswith("gb "):
                        commands.add(line)
    assert len(commands) >= 8
    NAMES = {"init", "new", *cli.COMMANDS}
    for command in sorted(commands):
        words = [w for w in shlex.split(command)[1:] if not (w.isupper() or w.startswith("["))]
        if len(words) == 1 and words[0] in NAMES:
            continue  # prose naming a command, like `gb new`
        try:
            parser.parse_args(words)
        except SystemExit:
            pytest.fail(f"`{command}` is not a valid gb command")


def test_template_transpiles_and_runs(tmp_path):
    source = (REPO / "gingerbread" / "template.gb").read_text(encoding="utf-8")
    source = re.sub(r"\bDAY\b", "1", re.sub(r"\bYEAR\b", "2026", source))
    stdout = run_python(transpile(source), "a\nb\nc\n", tmp_path)
    assert stdout == "part1: 3\npart2: 3\n"
