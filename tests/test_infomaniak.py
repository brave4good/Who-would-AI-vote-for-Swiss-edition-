import pytest

from swiss_vote import tasks  # noqa: F401  (registers tasks)
from swiss_vote.client import InfomaniakClient, normalize
from swiss_vote.models import ModelConfig, build_request
from swiss_vote.task import get_task

APERTUS = dict(model="swiss-ai/Apertus-v1.5-70B", backend="infomaniak", max_tokens=16000, temperature=0)


def _params():
    task = get_task("ballot_vote")
    return task, task.validate({"ballot": "2026-11-29", "language": "de", "objects": ["ahv"]})


def test_slash_model_is_not_inferred_as_infomaniak():
    assert ModelConfig(model=APERTUS["model"]).resolved_backend == "openrouter"
    assert ModelConfig(**APERTUS).resolved_backend == "infomaniak"


def test_request_is_plain_chat_completions():
    task, p = _params()
    req = build_request(task, p, ModelConfig(**APERTUS))
    assert set(req) == {"model", "messages", "max_tokens", "temperature"}
    assert req["messages"] == task.messages(p)


@pytest.mark.parametrize("field", [{"provider": {"only": ["x"]}}, {"effort": "high"}, {"json_mode": "schema"}])
def test_openrouter_only_fields_rejected(field):
    task, p = _params()
    with pytest.raises(ValueError):
        build_request(task, p, ModelConfig(**APERTUS, **field))


def test_client_base_url(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_TOKEN", "t")
    monkeypatch.delenv("INFOMANIAK_BASE_URL", raising=False)
    monkeypatch.setenv("INFOMANIAK_PRODUCT_ID", "123")
    assert str(InfomaniakClient()._client.base_url).rstrip("/") == "https://api.infomaniak.com/2/ai/123/openai/v1"
    monkeypatch.setenv("INFOMANIAK_BASE_URL", "https://example.test/v1")
    assert str(InfomaniakClient()._client.base_url).rstrip("/") == "https://example.test/v1"
    monkeypatch.delenv("INFOMANIAK_API_TOKEN")
    with pytest.raises(RuntimeError):
        InfomaniakClient()


def test_normalize_sets_provider():
    raw = {"id": "g", "model": "m", "choices": [{"message": {"content": "x"}, "finish_reason": "stop"}]}
    assert normalize("infomaniak", raw)["provider"] == "infomaniak"
