"""Shared fixtures: one engine run per scenario/case, reused across tests."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def base():
    from models import engine
    return engine.run("Base", "4.0x")


@pytest.fixture(scope="session")
def matrix():
    from models import engine
    return engine.run_matrix()
