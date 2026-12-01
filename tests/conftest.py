import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture
def repo_root() -> pathlib.Path:
    return ROOT


class _UnixNewlines:
    """capfd, but readouterr() turns "\r\n" into "\n" (see the capfd fixture below)."""

    def __init__(self, capfd):
        self._capfd = capfd

    def readouterr(self):
        result = self._capfd.readouterr()
        return type(result)(result.out.replace("\r\n", "\n"), result.err.replace("\r\n", "\n"))

    def __getattr__(self, name):
        return getattr(self._capfd, name)


@pytest.fixture
def capfd(capfd):
    """On Windows a child Python writes "\r\n" to its text-mode stdout. That is right there, so the
    tests compare captured output with "\n" line endings on every platform."""
    return _UnixNewlines(capfd) if os.name == "nt" else capfd
