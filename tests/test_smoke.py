import subprocess
import sys

import gingerbread
from gingerbread.errors import GingerbreadError


def test_package_imports():
    assert gingerbread.__version__


def test_module_help(repo_root):
    result = subprocess.run([sys.executable, "-m", "gingerbread", "--help"], cwd=repo_root, capture_output=True, text=True)
    assert result.returncode == 0
    assert "build" in result.stdout and "run" in result.stdout


def test_error_format():
    err = GingerbreadError(line=12, message="no sentence form matches")
    assert err.format("day07.gb") == "day07.gb line 12: no sentence form matches"
