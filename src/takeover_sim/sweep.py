"""Many runs at once: Monte Carlo over seeds, scenario comparison, parameter grids.

A single run is one draw from one set of assumptions. The questions worth
asking - "how robust is this outcome?", "which assumption flips it?" - need
batches. Everything here is a thin, deterministic layer over ``run_simulation``.
"""

from __future__ import annotations

import csv
import itertools
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from takeover_sim.config import ACTOR_NAMES, ConfigError, config_from_dict, parse_value, set_path
from takeover_sim.engine import run_simulation

# Time series kept from every run for the charts (field of WorldState or property).
SERIES_FIELDS: tuple[str, ...] = (
    "population",
    "excess_mortality",
    "food_adequacy",
    "welfare",
    "autonomy",
    "ai_control",
    "ai_capability",
    "compute_share",
    "trust",
    "unrest",
    "resistance",
    "conflict",
)

# Summary numbers aggregated across seeds.
STAT_FIELDS: tuple[str, ...] = (
    "population_end_bn",
    "population_vs_baseline_pct",
    "excess_deaths_bn",
    "excess_mortality_pct",
    "welfare_end",
    "welfare_min",
    "autonomy_end",
    "ai_control_end",
    "ai_capability_end",
    "compute_share_end",
    "trust_end",
    "conflict_peak",
    "days_short_of_food",
)

MAX_GRID_CELLS = 10_000


@dataclass(frozen=True)
class Job:
    """One run to perform: a raw config mapping plus bookkeeping labels."""

    group: str
    raw: Mapping[str, Any]
    seed: int
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class JobResult:
    group: str
    seed: int
    params: Mapping[str, Any]
    summary: Mapping[str, Any]
    series: Mapping[str, list[float]]


# ------------------------------------------------------------------ grid parsing


def parse_vary(spec: str) -> tuple[str, list[Any]]:
    """Parse ``path=a,b,c`` or ``path=start:stop:count`` into (path, values)."""
    path, sep, raw = spec.partition("=")
    path, raw = path.strip(), raw.strip()
    if not sep or not path or not raw:
        raise ConfigError(f"--vary '{spec}' must look like section.param=v1,v2 or =start:stop:n")
    if ":" in raw and "," not in raw:
        parts = raw.split(":")
        try:
            start, stop, count = float(parts[0]), float(parts[1]), int(parts[2])
            if len(parts) != 3 or count < 2:
                raise ValueError
        except (ValueError, IndexError):
            raise ConfigError(
                f"--vary '{spec}': a range is start:stop:count with count of 2 or more"
            ) from None
        width = (stop - start) / (count - 1)
        return path, [round(start + i * width, 10) for i in range(count)]
    values = [parse_value(item.strip()) for item in raw.split(",") if item.strip()]
    if not values:
        raise ConfigError(f"--vary '{spec}' lists no values")
    return path, values


def expand_grid(vary: Mapping[str, Sequence[Any]]) -> list[dict[str, Any]]:
    """Cartesian product of the varied parameters; one dict per grid cell."""
    if not vary:
        return [{}]
    cells = 1
    for values in vary.values():
        cells *= len(values)
    if cells > MAX_GRID_CELLS:
        raise ConfigError(f"grid has {cells} cells; the limit is {MAX_GRID_CELLS}")
    names = list(vary)
    return [dict(zip(names, combo, strict=True)) for combo in itertools.product(*vary.values())]


def cell_label(params: Mapping[str, Any]) -> str:
    if not params:
        return "base"
    return ", ".join(
        f"{path.rsplit('.', 1)[-1]}={value:g}"
        if isinstance(value, float)
        else f"{path.rsplit('.', 1)[-1]}={value}"
        for path, value in params.items()
    )


def _with(raw: Mapping[str, Any], changes: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = json.loads(json.dumps(raw))
    for path, value in changes.items():
        set_path(out, path, value)
    return out


def seeds_from(raw: Mapping[str, Any], count: int) -> list[int]:
    if count < 1:
        raise ConfigError("the number of seeds must be at least 1")
    base = config_from_dict(raw).run.seed
    return [base + i for i in range(count)]


def scenario_jobs(raw: Mapping[str, Any], group: str, seeds: Iterable[int]) -> list[Job]:
    return [Job(group, raw, seed) for seed in seeds]


def grid_jobs(
    raw: Mapping[str, Any], vary: Mapping[str, Sequence[Any]], seeds: Sequence[int]
) -> list[Job]:
    jobs: list[Job] = []
    for params in expand_grid(vary):
        cell = _with(raw, params)
        config_from_dict(cell)  # fail fast on a bad grid value, before running anything
        jobs.extend(Job(cell_label(params), cell, seed, params) for seed in seeds)
    return jobs


# ----------------------------------------------------------------------- running


def run_job(job: Job) -> JobResult:
    raw = _with(job.raw, {"run.seed": job.seed})
    result = run_simulation(config_from_dict(raw))
    series = {name: [float(getattr(s, name)) for s in result.history] for name in SERIES_FIELDS}
    return JobResult(job.group, job.seed, dict(job.params), result.summary, series)


def _uses_llm(job: Job) -> bool:
    return any(job.raw.get(a, {}).get("policy") == "llm" for a in ACTOR_NAMES)


def run_jobs(jobs: Sequence[Job], workers: int = 1) -> list[JobResult]:
    """Run jobs, in parallel when asked. Results keep the order of ``jobs``.

    Runs with LLM actors are always sequential, to respect provider rate limits.
    """
    if workers <= 1 or len(jobs) <= 1 or any(_uses_llm(job) for job in jobs):
        return [run_job(job) for job in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(run_job, jobs, chunksize=max(1, len(jobs) // (workers * 4))))


# ------------------------------------------------------------------- aggregation


def percentile(sorted_values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile of pre-sorted data, q in [0, 1]."""
    if not sorted_values:
        raise ValueError("no data")
    position = q * (len(sorted_values) - 1)
    low = int(position)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)


def spread(values: Iterable[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "mean": sum(ordered) / len(ordered),
        "p10": percentile(ordered, 0.10),
        "p50": percentile(ordered, 0.50),
        "p90": percentile(ordered, 0.90),
        "min": ordered[0],
        "max": ordered[-1],
    }


def aggregate(results: Sequence[JobResult]) -> list[dict[str, Any]]:
    """Collapse runs into one record per group, preserving first-seen group order."""
    grouped: dict[str, list[JobResult]] = {}
    for result in results:
        grouped.setdefault(result.group, []).append(result)

    records: list[dict[str, Any]] = []
    for group, runs in grouped.items():
        outcomes = Counter(str(r.summary["outcome"]) for r in runs)
        series: dict[str, dict[str, list[float]]] = {}
        for name in SERIES_FIELDS:
            columns = [sorted(day) for day in zip(*(r.series[name] for r in runs), strict=True)]
            bands = {"p50": [percentile(c, 0.5) for c in columns]}
            if len(runs) > 1:
                bands["p10"] = [percentile(c, 0.1) for c in columns]
                bands["p90"] = [percentile(c, 0.9) for c in columns]
            series[name] = bands
        records.append(
            {
                "label": group,
                "params": dict(runs[0].params),
                "n": len(runs),
                "outcomes": dict(outcomes.most_common()),
                "stats": {
                    name: spread(float(r.summary[name]) for r in runs) for name in STAT_FIELDS
                },
                "series": series,
            }
        )
    return records


def write_results_csv(results: Sequence[JobResult], path: str | Path) -> Path:
    """One row per run: group, seed, varied parameters and every summary number."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    param_names = sorted({name for r in results for name in r.params})
    summary_names = [
        name for name, value in results[0].summary.items() if not isinstance(value, (dict, list))
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["group", "seed", *param_names, *summary_names])
        for r in results:
            writer.writerow(
                [r.group, r.seed]
                + [r.params.get(name, "") for name in param_names]
                + [r.summary.get(name, "") for name in summary_names]
            )
    return path
