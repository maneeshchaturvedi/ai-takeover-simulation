"""Command line interface.

takeover-sim run      -c scenarios/steward.toml
takeover-sim compare  -c scenarios/steward.toml -c scenarios/warden.toml --seeds 20
takeover-sim sweep    -c scenarios/baseline.toml --vary ai.objective.human_welfare=0:1:5
takeover-sim params   [--markdown]
takeover-sim validate -c scenarios/steward.toml
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from takeover_sim import __version__
from takeover_sim.actors.llm import LLMError
from takeover_sim.config import (
    ConfigError,
    apply_overrides,
    config_from_dict,
    iter_params,
    load_raw,
)
from takeover_sim.engine import run_simulation, write_run
from takeover_sim.report import (
    compare_report_data,
    run_report_data,
    sweep_report_data,
    write_report,
)
from takeover_sim.sweep import (
    grid_jobs,
    parse_vary,
    run_jobs,
    scenario_jobs,
    seeds_from,
    write_results_csv,
)

MAX_COMPARE_SCENARIOS = 8  # one fixed colour per scenario; beyond this, use a sweep


def _raw(path: str | None, overrides: Sequence[str]) -> dict[str, Any]:
    return apply_overrides(load_raw(path) if path else {}, overrides)


def _default_workers() -> int:
    return os.cpu_count() or 1


def _headline(summary: dict[str, Any]) -> str:
    return (
        f"{summary['outcome_label']}: "
        f"excess deaths {summary['excess_mortality_pct']:.2f}% of humanity, "
        f"population {summary['population_end_bn']:.2f} bn, "
        f"welfare {summary['welfare_end']:.2f}, "
        f"freedom {100 * summary['autonomy_end']:.0f}%, "
        f"AI control {100 * summary['ai_control_end']:.0f}%"
    )


def cmd_run(args: argparse.Namespace) -> int:
    overrides = list(args.set)
    if args.seed is not None:
        overrides.append(f"run.seed={args.seed}")
    cfg = config_from_dict(_raw(args.config, overrides))
    result = run_simulation(cfg)
    out = Path(args.out) if args.out else Path("runs") / f"{cfg.run.name}-seed{cfg.run.seed}"
    write_run(result, out)
    report = write_report(run_report_data(result), out / "report.html")
    print(_headline(result.summary))
    sources = result.summary["decisions_by_source"]
    if set(sources) - {"rule", "scripted"}:
        print("decisions by source:", ", ".join(f"{k} {v}" for k, v in sources.items()))
    if sources.get("fallback"):
        print(
            f"warning: {sources['fallback']} LLM decisions fell back to the rule policy; "
            "see decisions.jsonl for the reasons",
            file=sys.stderr,
        )
    print(f"report: {report}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    if len(args.config) > MAX_COMPARE_SCENARIOS:
        raise ConfigError(
            f"compare takes at most {MAX_COMPARE_SCENARIOS} scenarios; "
            "use 'sweep' to explore more variations"
        )
    jobs = []
    descriptions: dict[str, str] = {}
    first = None
    for path in args.config:
        raw = _raw(path, args.set)
        cfg = config_from_dict(raw)
        if cfg.run.name in descriptions:
            raise ConfigError(f"two scenarios are both named '{cfg.run.name}' (set run.name)")
        if first is None:
            first = cfg
        elif (cfg.run.days, cfg.run.start_date) != (first.run.days, first.run.start_date):
            raise ConfigError(
                "scenarios being compared must share run.days and run.start_date "
                "(override them together with --set run.days=...)"
            )
        descriptions[cfg.run.name] = cfg.run.description
        jobs.extend(scenario_jobs(raw, cfg.run.name, seeds_from(raw, args.seeds)))
    assert first is not None
    results = run_jobs(jobs, args.workers)
    out = Path(args.out)
    write_results_csv(results, out / "results.csv")
    data = compare_report_data(results, descriptions, first.run.start_date, first.run.days)
    report = write_report(data, out / "report.html")
    for group in data["groups"]:
        outcomes = ", ".join(
            f"{data['outcomes'][k]['label']} {n}/{group['n']}" for k, n in group["outcomes"].items()
        )
        deaths = group["stats"]["excess_mortality_pct"]["p50"]
        print(f"{group['label']:<24} {outcomes}  (median excess deaths {deaths:.2f}%)")
    print(f"report: {report}")
    return 0


def cmd_sweep(args: argparse.Namespace) -> int:
    raw = _raw(args.config, args.set)
    cfg = config_from_dict(raw)
    vary: dict[str, list[Any]] = {}
    for spec in args.vary:
        path, values = parse_vary(spec)
        if path in vary:
            raise ConfigError(f"--vary lists '{path}' twice")
        vary[path] = values
    jobs = grid_jobs(raw, vary, seeds_from(raw, args.seeds))
    print(f"{len(jobs)} runs ({len(jobs) // args.seeds} grid cells x {args.seeds} seeds)...")
    results = run_jobs(jobs, args.workers)
    out = Path(args.out)
    csv_path = write_results_csv(results, out / "results.csv")
    data = sweep_report_data(results, list(vary), cfg.run.name, cfg.run.start_date, cfg.run.days)
    report = write_report(data, out / "report.html")
    print(f"results: {csv_path}")
    print(f"report: {report}")
    return 0


def params_markdown() -> str:
    lines = [
        "# Parameters",
        "",
        "Every tunable, generated from the code by `takeover-sim params --markdown`.",
        "Set any of them in a scenario file, or on the command line with",
        "`--set section.param=value`.",
        "",
        "| Parameter | Type | Default | Range | Meaning |",
        "|---|---|---|---|---|",
    ]
    for info in iter_params():
        if info.choices:
            allowed = ", ".join(f"`{c}`" if c else "(empty)" for c in info.choices)
        elif info.lo is not None or info.hi is not None:
            low = "" if info.lo is None else f"{info.lo:g}"
            high = "" if info.hi is None else f"{info.hi:g}"
            allowed = f"{low} to {high}" if low and high else (f">= {low}" if low else f"<= {high}")
        else:
            allowed = ""
        default = "[]" if info.default == () else repr(info.default).replace("'", '"')
        lines.append(f"| `{info.path}` | {info.type} | `{default}` | {allowed} | {info.doc} |")
    return "\n".join(lines) + "\n"


def cmd_params(args: argparse.Namespace) -> int:
    if args.markdown:
        sys.stdout.write(params_markdown())
        return 0
    for info in iter_params():
        default = [] if info.default == () else info.default
        print(f"{info.path} = {default!r}\n    {info.doc}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    cfg = config_from_dict(_raw(args.config, args.set))
    print(f"ok: scenario '{cfg.run.name}', {cfg.run.days} days, seed {cfg.run.seed}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    try:
        from takeover_sim.server import run_server
    except ImportError as exc:
        print(
            'error: web dependencies not installed. Run: pip install "takeover-sim[web]"',
            file=sys.stderr,
        )
        raise SystemExit(2) from exc
    url = f"http://{args.host}:{args.port}"
    print(f"Starting takeover-sim Situation Room on {url}")
    if getattr(args, "open_browser", False):
        import threading
        import time
        import webbrowser

        def _open() -> None:
            time.sleep(1.0)
            webbrowser.open(url)

        threading.Thread(target=_open, daemon=True).start()
    run_server(host=args.host, port=args.port, reload=getattr(args, "reload", False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="takeover-sim",
        description="Tuneable hybrid simulation of a world under AI control.",
    )
    parser.add_argument("--version", action="version", version=f"takeover-sim {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, multiple: bool = False) -> None:
        if multiple:
            p.add_argument(
                "-c",
                "--config",
                action="append",
                required=True,
                metavar="FILE",
                help="scenario file; repeat for each scenario to compare",
            )
        else:
            p.add_argument("-c", "--config", metavar="FILE", help="scenario file (TOML or JSON)")
        p.add_argument(
            "--set",
            action="append",
            default=[],
            metavar="PATH=VALUE",
            help="override a parameter, e.g. --set ai.objective.control=0.5 (repeatable)",
        )

    run = sub.add_parser("run", help="run one scenario once and write a report")
    common(run)
    run.add_argument("--seed", type=int, help="random seed (overrides run.seed)")
    run.add_argument("--out", metavar="DIR", help="output folder (default runs/<name>-seed<n>)")
    run.set_defaults(func=cmd_run)

    compare = sub.add_parser("compare", help="run several scenarios over many seeds")
    common(compare, multiple=True)
    compare.add_argument("--seeds", type=int, default=20, help="runs per scenario (default 20)")
    compare.add_argument("--workers", type=int, default=_default_workers(), help="processes")
    compare.add_argument("--out", metavar="DIR", default="runs/compare", help="output folder")
    compare.set_defaults(func=cmd_compare)

    sweep = sub.add_parser("sweep", help="vary parameters over a grid")
    common(sweep)
    sweep.add_argument(
        "--vary",
        action="append",
        required=True,
        metavar="PATH=VALUES",
        help="values as a,b,c or start:stop:count (repeat for a multi-parameter grid)",
    )
    sweep.add_argument("--seeds", type=int, default=10, help="runs per grid cell (default 10)")
    sweep.add_argument("--workers", type=int, default=_default_workers(), help="processes")
    sweep.add_argument("--out", metavar="DIR", default="runs/sweep", help="output folder")
    sweep.set_defaults(func=cmd_sweep)

    params = sub.add_parser("params", help="list every tunable parameter")
    params.add_argument("--markdown", action="store_true", help="emit docs/PARAMETERS.md")
    params.set_defaults(func=cmd_params)

    validate = sub.add_parser("validate", help="check a scenario file without running it")
    common(validate)
    validate.set_defaults(func=cmd_validate)

    serve = sub.add_parser("serve", help="launch the interactive FastAPI + web control room")
    serve.add_argument("--host", default="127.0.0.1", help="bind host (default 127.0.0.1)")
    serve.add_argument("--port", type=int, default=8000, help="bind port (default 8000)")
    serve.add_argument("--reload", action="store_true", help="auto-reload on code changes")
    serve.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="open the Situation Room automatically in your default browser",
    )
    serve.set_defaults(func=cmd_serve)

    play = sub.add_parser("play", help="launch the Crisis Situation Room and open your browser")
    play.add_argument("--host", default="127.0.0.1", help="bind host (default 127.0.0.1)")
    play.add_argument("--port", type=int, default=8000, help="bind port (default 8000)")
    play.set_defaults(func=cmd_serve, open_browser=True, reload=False)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (ConfigError, LLMError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
