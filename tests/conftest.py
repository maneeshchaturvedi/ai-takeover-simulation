from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from takeover_sim.config import SimConfig, apply_overrides, config_from_dict

REPO = Path(__file__).resolve().parent.parent
SCENARIOS = REPO / "scenarios"


def make_config(*overrides: str, base: dict[str, Any] | None = None) -> SimConfig:
    """Defaults plus ``section.param=value`` overrides, with the LLM cache off."""
    raw = apply_overrides(base or {}, ["llm.cache_dir=''", *overrides])
    return config_from_dict(raw)


@pytest.fixture
def cfg() -> SimConfig:
    return make_config()
