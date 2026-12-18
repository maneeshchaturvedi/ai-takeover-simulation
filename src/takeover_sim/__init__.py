"""Hybrid simulation of a world under AI control.

A deterministic numeric kernel owns the world state; strategic actors (rule-based
or LLM-driven) only choose from constrained action menus. See docs/MODEL.md.
"""

from takeover_sim.config import SimConfig, load_config
from takeover_sim.engine import RunResult, run_simulation

__all__ = ["RunResult", "SimConfig", "load_config", "run_simulation"]
__version__ = "0.2.0"
