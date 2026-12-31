"""Nothing git tracks may contain a real gateway key or a database."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def tracked():
    result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        pytest.skip("not a git checkout")
    return [name for name in result.stdout.split("\0") if name]


def test_no_gateway_key_is_committed(tracked):
    key = re.compile(rb"sk-smartllm-[A-Za-z0-9_-]{43}")
    files = [name for name in tracked if (ROOT / name).is_file()]
    assert [name for name in files if key.search((ROOT / name).read_bytes())] == []


def test_no_database_is_committed(tracked):
    assert [name for name in tracked if name.endswith((".db", ".sqlite", ".sqlite3"))] == []
