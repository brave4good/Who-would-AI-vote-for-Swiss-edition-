import asyncio
import json

import pytest

from swiss_vote.experiment import Experiment
from swiss_vote.models import ModelConfig, build_request
from swiss_vote.runner import done_keys, run
from swiss_vote.task import ParseError, extract_json, get_task

PARAMS = {"question": "Q?", "options": ["a", "b", "c"], "shuffle_seed": 3}


def fake_response(content, **kw):
    return {
        "id": "gen-1",
        "model": "x/y-2025",
        "provider": "Prov",
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.001},
        **kw,
    }


def make_exp(**kw):
    return Experiment.model_validate({
        "name": "t", "task": "demo_choice", "replicates": 2,
        "params": {"question": "Q?", "options": ["a", "b", "c"]},
        "grid": {"shuffle_seed": [0, 1]},
        "model_defaults": {"max_tokens": 100},
        "models": [{"model": "m/one", "temperature": 0}, {"model": "m/two"}],
        **kw,
    })


def test_prompt_is_deterministic_function_of_params():
    t = get_task("demo_choice")
    p = t.validate(PARAMS)
    assert t.messages(p) == t.messages(t.validate(dict(PARAMS)))
    other = t.validate({**PARAMS, "shuffle_seed": 4})
    assert sorted(t.ordered_options(p)) == sorted(t.ordered_options(other))


def test_unknown_params_rejected():
    with pytest.raises(Exception):
        get_task("demo_choice").validate({**PARAMS, "typo": 1})


def test_request_omits_unset_and_applies_schema():
    t = get_task("demo_choice")
    p = t.validate(PARAMS)
    req = build_request(t, p, ModelConfig(model="m/x", json_mode="schema"))
    assert "temperature" not in req and "max_tokens" not in req
    assert req["response_format"]["json_schema"]["schema"]["properties"]["choice"]["enum"] == ["a", "b", "c"]


def test_extract_json_variants():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('Sure:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('blah {"a": 1} blah') == {"a": 1}
    with pytest.raises(ParseError):
        extract_json("no json")


def test_experiment_expands_grid_models_replicates():
    jobs = make_exp().jobs()
    assert len(jobs) == 2 * 2 * 2
    assert len({j.key() for j in jobs}) == 8
    assert jobs[0].model.max_tokens == 100


def test_run_writes_rows_and_resumes(tmp_path):
    out = tmp_path / "r.jsonl"
    calls = []

    async def complete(req):
        calls.append(req)
        if req["model"] == "m/two":
            return fake_response("I pick a")  # parse error
        return fake_response('```json\n{"choice": "b", "confidence": 0.7}\n```')

    jobs = make_exp().jobs()
    rows = asyncio.run(run(jobs, out, complete, experiment="t"))
    assert len(rows) == 8 and len(calls) == 8
    lines = [json.loads(l) for l in out.read_text().splitlines()]
    ok = [r for r in lines if r["status"] == "ok"]
    assert len(ok) == 4
    r = ok[0]
    assert r["answer"] == {"choice": "b", "confidence": 0.7}
    assert r["answer_exact_json"] is False
    assert r["provider"] == "Prov" and r["usage"]["cost"] == 0.001
    assert r["model_params"]["temperature"] == 0 and r["model_params"]["max_tokens"] == 100
    assert r["prompt"][0]["role"] == "user"
    assert r["env"]["swiss_vote"]
    assert {x["status"] for x in lines} == {"ok", "parse_error"}

    # resume: everything is final, nothing re-runs
    calls.clear()
    asyncio.run(run(jobs, out, complete))
    assert calls == [] and len(done_keys(out)) == 8


def test_api_errors_are_recorded_and_retried(tmp_path):
    out = tmp_path / "r.jsonl"
    jobs = make_exp(replicates=1, grid={}).jobs()

    async def boom(req):
        raise RuntimeError("503")

    rows = asyncio.run(run(jobs, out, boom))
    assert {r.status for r in rows} == {"api_error"} and "503" in rows[0].error

    async def good(req):
        return fake_response('{"choice": "a", "confidence": 1}')

    rows = asyncio.run(run(jobs, out, good))
    assert len(rows) == 2 and all(r.status == "ok" for r in rows)


def test_error_body_without_choices(tmp_path):
    jobs = make_exp(replicates=1, grid={}).jobs()[:1]

    async def err(req):
        return {"error": {"code": 400, "message": "bad"}, "choices": None}

    rows = asyncio.run(run(jobs, tmp_path / "r.jsonl", err))
    assert rows[0].status == "api_error" and "bad" in rows[0].error


def test_effort_is_sent_and_recorded(tmp_path):
    t = get_task("demo_choice")
    p = t.validate(PARAMS)
    req = build_request(t, p, ModelConfig(model="m/x", effort="high", reasoning={"exclude": True}))
    assert req["reasoning"] == {"exclude": True, "effort": "high"}
    with pytest.raises(ValueError):
        build_request(t, p, ModelConfig(model="m/x", effort="high", reasoning={"effort": "low"}))

    exp = make_exp(replicates=1, grid={}, models=[{"model": "m/one", "effort": "low"}, {"model": "m/two"}])

    async def good(req):
        return fake_response('{"choice": "a", "confidence": 1}')

    rows = {r.model: r for r in asyncio.run(run(exp.jobs(), tmp_path / "r.jsonl", good))}
    assert rows["m/one"].effort == "low" and rows["m/one"].temperature is None
    assert rows["m/two"].effort is None


def test_all_settings_are_explicit_columns(tmp_path):
    exp = make_exp(replicates=1, grid={}, models=[
        {"model": "m/one", "effort": "high", "json_mode": "schema",
         "provider": {"order": ["anthropic"], "allow_fallbacks": False}},
        {"model": "m/two:online", "extra": {"plugins": [{"id": "web"}], "logprobs": True}},
    ])

    async def good(req):
        return fake_response('{"choice": "a", "confidence": 1}')

    rows = {r.model: r.model_dump() for r in asyncio.run(run(exp.jobs(), tmp_path / "r.jsonl", good))}
    one, two = rows["m/one"], rows["m/two:online"]
    assert one["web_search"] is False and one["tools"] == [] and one["plugins"] == []
    assert one["effort"] == "high" and one["json_mode"] == "schema" and one["temperature"] is None
    assert one["provider_order"] == ["anthropic"] and one["allow_fallbacks"] is False
    assert one["max_tokens"] == 100 and one["other_params"] == {}
    assert two["web_search"] is True and two["plugins"] == ["web"]
    assert two["other_params"] == {"logprobs": True}
    # every row carries every settings key, set or not
    assert set(one) == set(two)
