"""Command line interface: `gb build|run|check|show`."""

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gb", description="Gingerbread: prose for Advent of Code, transpiled to Python.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("build", "transpile dayNN.gb to dayNN.py"),
        ("run", "build, then run dayNN.py"),
        ("check", "parse and check only"),
        ("show", "print the generated Python without writing it"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("year", nargs="?", type=int)
        cmd.add_argument("day", nargs="?", type=int)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(f"gb {args.command}: not implemented yet", file=sys.stderr)
    return 2
