"""ballot_vote, the ballot manifests, the February experiments and the analysis layer."""

import ast
import json
from pathlib import Path

import pytest

from swiss_vote.analysis import call_rows, summarize, vote_rows, wilson
from swiss_vote.analysis.report import write_report
from swiss_vote.ballots import list_ballots, load_ballot
from swiss_vote.experiment import load_experiment
from swiss_vote.models import build_request
from swiss_vote.task import ParseError, get_task

ROOT = Path(__file__).resolve().parents[1]
NOV = ["ahv", "fireworks", "marriage_tax", "war_material"]


def test_manifests_load():
    assert {"2026-11-29", "2027-02-28"} <= set(list_ballots())
    feb = load_ballot("2027-02-28")
    assert feb.date_text == "28 February 2027"
    federal = [o.id for o in feb.objects if o.level == "federal"]
    assert federal == ["foie_gras", "democracy", "efta_malaysia", "nuclear", "min_wage"]
    assert all(o.canton for o in feb.objects if o.level == "cantonal")


@pytest.mark.parametrize("language", ["de", "fr", "it"])
@pytest.mark.parametrize("obj", NOV)
def test_november_prompts_identical_to_legacy_tasks(language, obj):
    new = get_task("ballot_vote")
    booklet = new.messages(new.validate({"ballot": "2026-11-29", "language": language, "objects": [obj]}))
    old = get_task("vote_objects")
    assert booklet == old.messages(old.validate({"language": language, "objects": [obj]}))
    args = new.messages(new.validate({"ballot": "2026-11-29", "language": language, "objects": [obj], "input": "arguments"}))
    old = get_task("vote_arguments")
    assert args == old.messages(old.validate({"language": language, "objects": [obj]}))


def test_multi_object_prompt_identical_to_legacy():
    new, old = get_task("ballot_vote"), get_task("vote_objects")
    p_new = new.validate({"ballot": "2026-11-29", "language": "de", "objects": ["war_material", "ahv"]})
    p_old = old.validate({"language": "de", "objects": ["war_material", "ahv"]})
    assert new.messages(p_new) == old.messages(p_old)


def test_params_validation():
    t = get_task("ballot_vote")
    with pytest.raises(Exception):  # unknown object
        t.validate({"ballot": "2027-02-28", "language": "de", "objects": ["nope"]})
    with pytest.raises(Exception):  # federal and cantonal in one call
        t.validate({"ballot": "2027-02-28", "language": "de", "objects": ["nuclear", "zh_glattalbahn"]})
    with pytest.raises(Exception):  # cantonal booklet only in German
        t.validate({"ballot": "2027-02-28", "language": "fr", "objects": ["zh_glattalbahn"]})
    with pytest.raises(Exception):  # page ranges not known yet
        t.validate({"ballot": "2027-02-28", "language": "de", "objects": ["nuclear"], "input": "arguments"})
    with pytest.raises(Exception):  # unknown ballot
        t.validate({"ballot": "2030-01-01", "language": "de", "objects": ["x"]})


def test_missing_booklet_text_fails_clearly():
    t = get_task("ballot_vote")
    p = t.validate({"ballot": "2027-02-28", "language": "de", "objects": ["nuclear"]})
    with pytest.raises(FileNotFoundError, match="booklet pending"):
        t.messages(p)


def test_cantonal_system_prompt():
    from swiss_vote.tasks.ballot import _electorate

    feb = load_ballot("2027-02-28")
    who, vote, booklet = _electorate(feb.object("zh_glattalbahn"), feb)
    assert who == "a voter in the canton of Zurich"
    assert vote == "the cantonal vote of 28 February 2027"
    assert "cantonal government" in booklet


def test_parse_uses_object_ids():
    t = get_task("ballot_vote")
    p = t.validate({"ballot": "2026-11-29", "language": "de", "objects": ["ahv"]})
    ok = json.dumps({"votes": {"ahv": {"vote": "no", "reason": "r", "confidence": 0.4}}})
    assert t.parse(p, ok)["votes"]["ahv"]["vote"] == "no"
    with pytest.raises(ParseError):
        t.parse(p, json.dumps({"votes": {"war_material": {"vote": "no", "reason": "r", "confidence": 0.4}}}))


@pytest.mark.parametrize("name", ["votes_2027_02_28_federal", "votes_2027_02_28_cantonal"])
def test_february_experiments_build_valid_requests(name):
    exp = load_experiment(ROOT / "experiments" / f"{name}.toml")
    assert exp.replicates == 15
    # every param set validates against the manifest
    task = get_task(exp.task)
    for ps in exp.param_sets():
        task.validate(ps)
    # every model builds a request (rendered with November text, February text is pending)
    p = task.validate({"ballot": "2026-11-29", "language": "de", "objects": ["ahv"]})
    for m in exp.model_configs():
        req = build_request(task, p, m)
        if m.resolved_backend == "openrouter":
            prov = req["provider"]
            # Opus 5.6 is not offered under zero data retention; every other model must be
            assert prov["allow_fallbacks"] is False
            assert prov["zdr"] is (not m.model.startswith("anthropic/claude-opus-5.6"))
            assert prov["data_collection"] == "deny" and len(prov["only"]) == 1


def test_february_experiments_share_models():
    fed = load_experiment(ROOT / "experiments" / "votes_2027_02_28_federal.toml")
    can = load_experiment(ROOT / "experiments" / "votes_2027_02_28_cantonal.toml")
    assert fed.models == can.models


# ------------------------------------------------------------------ analysis


def test_analysis_does_not_import_collection_code():
    banned = {"runner", "client", "models", "experiment", "task", "tasks", "anthropic", "openai"}
    for f in (ROOT / "src" / "swiss_vote" / "analysis").glob("*.py"):
        tree = ast.parse(f.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = (node.module or "").split(".")
                assert not (node.level >= 2 or set(mod) & banned), f"{f.name} imports {node.module}"
            elif isinstance(node, ast.Import):
                assert not {a.name.split(".")[0] for a in node.names} & banned, f.name


def test_wilson():
    lo, hi = wilson(15, 15)
    assert hi == 1.0 and 0.79 < lo < 0.80
    assert wilson(0, 0) == (None, None)


def fake_row(i, status="ok", vote="yes", lang="de", model="m"):
    return {
        "row_id": str(i), "experiment": "e", "task": "ballot_vote", "task_version": "1",
        "task_params": {"ballot": "2027-02-28", "input": "booklet", "language": lang, "objects": ["nuclear"]},
        "replicate": i, "model": model, "model_label": model, "backend": "openrouter", "status": status,
        "answer": {"votes": {"nuclear": {"vote": vote, "reason": "r", "confidence": 0.5}}} if status == "ok" else None,
        "usage": {"prompt_tokens": 10, "completion_tokens": 2, "cost": 0.01}, "env": {"git_commit": "abc"},
    }


def test_summary_counts_failures_and_pools_languages():
    rows = [fake_row(0), fake_row(1, vote="no"), fake_row(2, status="parse_error"), fake_row(3, lang="fr")]
    s = summarize(vote_rows(rows), pool_languages=True)
    assert len(s) == 1
    assert (s[0]["n_calls"], s[0]["n_valid"], s[0]["n_failed"], s[0]["yes"]) == (4, 3, 1, 2)
    by_lang = summarize(vote_rows(rows))
    assert {r["language"] for r in by_lang} == {"de", "fr"}
    assert call_rows(rows)[0]["cost_usd"] == 0.01


def test_legacy_rows_get_ballot_and_input():
    row = fake_row(0)
    row["task"], row["task_params"] = "vote_arguments", {"language": "it", "objects": ["nuclear"], "docs": ["federal"]}
    v = vote_rows([row])[0]
    assert (v["ballot"], v["input"]) == ("2026-11-29", "arguments")


def test_report_reads_only_and_records_hashes(tmp_path):
    res = tmp_path / "results"
    res.mkdir()
    f = res / "x.jsonl"
    f.write_text("\n".join(json.dumps(fake_row(i)) for i in range(3)) + "\n")
    before = f.read_bytes()
    meta = write_report([f], tmp_path / "report")
    assert f.read_bytes() == before
    assert meta["calls"] == 3 and meta["inputs"][0]["rows"] == 3
    assert (tmp_path / "report" / "summary.csv").read_text().count("\n") == 2
    with pytest.raises(ValueError):
        write_report([f], res)
