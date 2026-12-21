"""Regression gate built on scripts/perf_harness.py.

Run from the repo root:
    uv run --with pytest pytest tests/test_perf_harness.py -v

These assert the publish + perf invariants the harness measures:
  - examples make zero external resource requests (GitHub Pages publish rule),
  - bin/render-podcast stays under its time ceiling and scales,
  - SKILL.md token load has not regressed beyond budget vs the committed baseline.
The committed perf/baseline.json is the reference; refresh it deliberately with
`uv run python scripts/perf_harness.py --update-baseline` when an intended
change moves the numbers.
"""
from __future__ import annotations
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HARNESS = REPO / "scripts" / "perf_harness.py"
BASELINE = REPO / "perf" / "baseline.json"


def _load_harness():
    loader = SourceFileLoader("perf_harness", str(HARNESS))
    spec = importlib.util.spec_from_loader("perf_harness", loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["perf_harness"] = mod
    loader.exec_module(mod)
    return mod


def test_examples_are_self_contained():
    h = _load_harness()
    sc = h.analyze_self_contained()
    assert sc["clean"], f"examples must make zero external resource requests: {sc['violations']}"


def test_cli_under_ceiling_and_scales():
    h = _load_harness()
    cli = h.analyze_cli()
    assert cli["all_ok"], "bin/render-podcast must render every fixture cleanly"
    assert cli["under_ceiling"], f"slowest render {cli['slowest_seconds']}s exceeds {cli['ceiling_seconds']}s"
    labels = {run["label"] for run in cli["runs"]}
    assert h.LENNY_LABEL in labels, "default CLI harness must include the complex Lenny-style podcast fixture"
    lenny_run = next(run for run in cli["runs"] if run["label"] == h.LENNY_LABEL)
    assert lenny_run["turns"] >= 180, "complex fixture should stress a long recent episode, not another tiny package"


def test_skill_token_load_within_budget():
    h = _load_harness()
    if not BASELINE.exists():
        return  # no baseline committed yet — nothing to regress against
    baseline = json.loads(BASELINE.read_text())
    report = {"skill_md": h.analyze_skill(), "cli": h.analyze_cli(),
              "self_contained": h.analyze_self_contained()}
    regs = h.regressions(report, baseline)
    assert not regs, "perf harness hard regressions: " + "; ".join(regs)


def test_primitives_have_gallery_files_and_contracts():
    h = _load_harness()
    audit = h.analyze_primitives()
    assert audit["clean"], "primitive audit violations: " + "; ".join(audit["violations"])
    assert len(audit["primitives"]) == 15
    # scatter was promoted from candidate to a registered primitive (file + gallery
    # link + contract), so it must no longer show up as a candidate.
    assert "scatter" not in audit["candidate_new_primitives"]
    assert any(p["name"] == "scatter" and p["has_file"] and p["has_gallery_link"] and p["has_contract"]
               for p in audit["primitives"])


def test_harness_shape_count_matches_registry():
    h = _load_harness()
    registry = json.loads((REPO / "contracts" / "shapes.json").read_text())
    assert list(h.SHAPE_REFERENCES) == [row["id"] for row in registry["shapes"]]


def test_shapes_have_gallery_files_references_and_contracts():
    h = _load_harness()
    audit = h.analyze_shapes()
    assert audit["clean"], "shape audit violations: " + "; ".join(audit["violations"])
    assert len(audit["shapes"]) == 16
    assert any(s["name"] == "execution-log" and s["has_example"] and s["has_reference"]
               and s["has_gallery_link"] and s["has_contract"] for s in audit["shapes"])
    assert any(s["name"] == "deck-review" and s["has_example"] and s["has_reference"]
               and s["has_gallery_link"] and s["has_contract"] for s in audit["shapes"])


def test_source_document_contract_is_clean():
    h = _load_harness()
    audit = h.analyze_source_document()
    assert audit["clean"], "source-document violations: " + "; ".join(audit["violations"])
    assert audit["html_native_feature_counts"], "audit should report HTML-native feature counts per example"


def test_matched_trial_sheet(tmp_path):
    import csv
    import pytest
    h = _load_harness()
    sheet = tmp_path / "runs.csv"
    h.trial_sheet(sheet)
    with pytest.raises(ValueError, match="40 complete"):
        h.trial_sheet(sheet)
    rows = list(csv.DictReader(sheet.read_text().splitlines()))
    assert len(rows) == 40
    for row in rows:
        row.update(model="fixed", cache="cold", fixture=row["workflow"], repairs="0",
                   passed="1", elapsed=row["trial"], **{stage: "0.1" for stage in h.STAGES})
    rows[0]["passed"] = "0"
    rows[0]["elapsed"] = "90"
    def write():
        with sheet.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=h.FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    write()
    assert "4/5 | 4.00 (2.00-90.00)" in h.trial_sheet(sheet)
    rows[0]["cache"] = "warm"
    write()
    with pytest.raises(ValueError, match="cache policy"):
        h.trial_sheet(sheet)


def test_route_costs():
    h = _load_harness()
    thin = h.route_cost("timeline")
    thick = h.route_cost("podcast", ["bar", "bar"], design=True)
    assert thin["total"] == thin["base"] + thin["gold"] > thin["base"] > 0
    assert thick["shape_reference"] and thick["design"] and thick["primitives"]
    assert thick == h.route_cost("podcast", ["bar"], design=True)
    assert all(h.route_cost(name)["gold"] > 0 for name in h.SHAPE_REFERENCES)
    assert h.route_cost("calculator", fast=True) == h.route_cost("calculator")
    for name in ("document", "dashboard", "comparison", "editorial", "podcast", "last30days",
                 "timeline", "runbook", "triage-board", "developer", "execution-log"):
        fast = h.route_cost(name, fast=True)
        assert fast["shape_reference"] == h.route_cost(name)["shape_reference"]
        assert fast["total"] < h.route_cost(name)["total"]
    assert h.analyze_skill()["contracts"][0]["tokens"] > 0


def test_references_dir_is_measured():
    h = _load_harness()
    refs = h.analyze_references()
    assert refs["file_count"] >= 14
    assert refs["total_tokens"] > 0
    # The committed baseline must stay slim: only content-derived fields.
    baseline = json.loads(BASELINE.read_text())
    assert "generated_at" not in baseline and "cli" not in baseline
