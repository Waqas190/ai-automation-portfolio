from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SAMPLES = ROOT / "samples" / "pdfs"
GROUND_TRUTH = ROOT / "samples" / "ground_truth"


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def sample_pdfs() -> Path:
    assert SAMPLES.exists(), "Run: python scripts/generate_samples.py"
    return SAMPLES


@pytest.fixture(scope="session")
def ground_truth_dir() -> Path:
    assert GROUND_TRUTH.exists(), "Run: python scripts/generate_samples.py"
    return GROUND_TRUTH
