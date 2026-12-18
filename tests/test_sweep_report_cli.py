from __future__ import annotations

import csv
import json
import re

import pytest
from conftest import REPO, SCENARIOS

from takeover_sim.cli import main, params_markdown
from takeover_sim.config import ConfigError
from takeover_sim.report import compare_report_data, render
from takeover_sim.sweep import (
    SERIES_FIELDS,
    aggregate,
    expand_grid,
    grid_jobs,
    parse_vary,
    percentile,
    run_jobs,
    scenario_jobs,
    spread,
)

SHORT = {"run": {"days": 14, "name": "short"}, "llm": {"cache_dir": ""}}


def test_parse_vary_lists_and_ranges():
    assert parse_vary("a.b=0,0.5,1") == ("a.b", [0, 0.5, 1])
    assert parse_vary("a.b=0:1:5") == ("a.b", [0.0, 0.25, 0.5, 0.75, 1.0])
    assert parse_vary("ai.policy=rule,scripted") == ("ai.policy", ["rule", "scripted"])
    assert parse_vary(" a.b = 3 ") == ("a.b", [3])


@pytest.mark.parametrize("bad", ["a.b", "a.b=", "=1,2", "a.b=0:1", "a.b=0:1:1", "a.b=x:y:z"])
def test_parse_vary_rejects_malformed_specs(bad):
    with pytest.raises(ConfigError):
        parse_vary(bad)


def test_grid_is_the_cartesian_product():
    grid = expand_grid({"x": [1, 2, 3], "y": ["a", "b"]})
    assert len(grid) == 6
    assert grid[0] == {"x": 1, "y": "a"} and grid[-1] == {"x": 3, "y": "b"}
    assert expand_grid({}) == [{}]
    with pytest.raises(ConfigError, match="limit"):
        expand_grid({"x": list(range(200)), "y": list(range(200))})


def test_a_bad_grid_value_fails_before_any_run_starts():
    with pytest.raises(ConfigError, match="above the maximum"):
        grid_jobs(SHORT, {"world.ai_control": [0.5, 1.5]}, [1])
    with pytest.raises(ConfigError, match="unknown parameter"):
        grid_jobs(SHORT, {"world.ai_controll": [0.5]}, [1])


def test_percentiles_and_spread():
    data = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert percentile(data, 0.0) == 1.0
    assert percentile(data, 0.5) == 3.0
    assert percentile(data, 1.0) == 5.0
    assert percentile(data, 0.1) == pytest.approx(1.4)
    assert percentile([7.0], 0.9) == 7.0
    assert spread([3.0, 1.0, 2.0]) == pytest.approx(
        {"mean": 2.0, "p10": 1.2, "p50": 2.0, "p90": 2.8, "min": 1.0, "max": 3.0}
    )


def test_parallel_and_sequential_runs_agree_and_keep_order():
    jobs = grid_jobs(SHORT, {"world.ai_control": [0.2, 0.9]}, [1, 2])
    sequential = run_jobs(jobs, workers=1)
    parallel = run_jobs(jobs, workers=2)
    assert [(r.group, r.seed) for r in sequential] == [(j.group, j.seed) for j in jobs]
    assert [(r.group, r.seed, r.summary) for r in parallel] == [
        (r.group, r.seed, r.summary) for r in sequential
    ]


def test_aggregate_groups_runs_and_builds_bands():
    results = run_jobs(scenario_jobs(SHORT, "short", [1, 2, 3]))
    (group,) = aggregate(results)
    assert group["n"] == 3
    assert sum(group["outcomes"].values()) == 3
    assert set(group["series"]) == set(SERIES_FIELDS)
    bands = group["series"]["population"]
    assert len(bands["p50"]) == 15
    assert all(
        lo <= mid <= hi
        for lo, mid, hi in zip(bands["p10"], bands["p50"], bands["p90"], strict=True)
    )
    single = aggregate(results[:1])[0]
    assert "p10" not in single["series"]["population"]


def embedded_data(html: str) -> dict:
    match = re.search(
        r'<script id="report-data" type="application/json">(.*?)</script>', html, re.S
    )
    assert match, "report data block not found"
    return json.loads(match.group(1).replace("<\\/", "</"))


def test_report_embeds_valid_data_and_cannot_be_broken_by_hostile_labels():
    hostile = "</script><script>alert(1)</script>"
    raw = {"run": {"days": 7, "name": hostile}, "llm": {"cache_dir": ""}}
    results = run_jobs(scenario_jobs(raw, hostile, [1]))
    data = compare_report_data(results, {hostile: "desc & <b>"}, "2027-01-01", 7, title=hostile)
    html = render(data)
    assert html.count("</script>") == 2  # the data block and the renderer, nothing injected
    assert "<title>&lt;/script&gt;" in html
    back = embedded_data(html)
    assert back["groups"][0]["label"] == hostile
    assert back["kind"] == "compare"
    assert "__DATA__" not in html and "__TITLE__" not in html


# ----------------------------------------------------------------------------- cli


def test_cli_run_writes_a_full_record(tmp_path, capsys):
    out = tmp_path / "run"
    code = main(
        [
            "run",
            "-c",
            str(SCENARIOS / "steward.toml"),
            "--set",
            "run.days=21",
            "--seed",
            "5",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    assert {p.name for p in out.iterdir()} == {
        "timeseries.csv",
        "decisions.jsonl",
        "events.jsonl",
        "summary.json",
        "config.resolved.json",
        "report.html",
    }
    assert json.loads((out / "summary.json").read_text())["seed"] == 5
    data = embedded_data((out / "report.html").read_text())
    assert data["kind"] == "run" and len(data["run"]["decisions"]) == 12
    assert "report:" in capsys.readouterr().out


def test_cli_compare(tmp_path, capsys):
    out = tmp_path / "cmp"
    code = main(
        [
            "compare",
            "-c",
            str(SCENARIOS / "steward.toml"),
            "-c",
            str(SCENARIOS / "warden.toml"),
            "--set",
            "run.days=14",
            "--seeds",
            "2",
            "--workers",
            "1",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    with (out / "results.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert [(r["group"], r["seed"]) for r in rows] == [
        ("steward", "1"),
        ("steward", "2"),
        ("warden", "1"),
        ("warden", "2"),
    ]
    data = embedded_data((out / "report.html").read_text())
    assert [g["label"] for g in data["groups"]] == ["steward", "warden"]
    assert data["groups"][0]["description"].startswith("The AI wants people well off")
    assert "steward" in capsys.readouterr().out


def test_cli_compare_refuses_mismatched_horizons_and_duplicate_names(tmp_path, capsys):
    short = tmp_path / "short.toml"
    short.write_text(
        'extends = "%s"\n[run]\nname = "short"\ndays = 30\n' % (SCENARIOS / "baseline.toml")
    )
    assert main(["compare", "-c", str(SCENARIOS / "baseline.toml"), "-c", str(short)]) == 2
    assert "must share run.days" in capsys.readouterr().err
    same = str(SCENARIOS / "baseline.toml")
    assert main(["compare", "-c", same, "-c", same]) == 2
    assert "both named" in capsys.readouterr().err


def test_cli_sweep(tmp_path):
    out = tmp_path / "sweep"
    code = main(
        [
            "sweep",
            "-c",
            str(SCENARIOS / "baseline.toml"),
            "--set",
            "run.days=14",
            "--vary",
            "ai.traits.negotiability=0,1",
            "--vary",
            "world.ai_control=0.5,0.9",
            "--seeds",
            "2",
            "--workers",
            "1",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    with (out / "results.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 8
    assert {"ai.traits.negotiability", "world.ai_control", "outcome"} <= set(rows[0])
    data = embedded_data((out / "report.html").read_text())
    assert data["sweep"]["params"] == ["ai.traits.negotiability", "world.ai_control"]
    assert len(data["groups"]) == 4


def test_cli_reports_config_errors_cleanly(capsys):
    assert main(["run", "--set", "world.ai_control=7"]) == 2
    assert "above the maximum" in capsys.readouterr().err
    assert main(["validate", "-c", "does-not-exist.toml"]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_cli_llm_without_a_key_fails_cleanly(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    code = main(["run", "-c", str(SCENARIOS / "llm_example.toml"), "--out", str(tmp_path)])
    assert code == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_parameter_reference_is_in_sync_with_the_code():
    documented = (REPO / "docs" / "PARAMETERS.md").read_text()
    assert documented == params_markdown(), (
        "docs/PARAMETERS.md is stale; regenerate with: "
        "takeover-sim params --markdown > docs/PARAMETERS.md"
    )
