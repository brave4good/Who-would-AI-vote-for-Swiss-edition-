import json
import re
import subprocess

import pytest

from swiss_vote.task import ParseError, get_task
from swiss_vote.tasks.votes import DATA_DIR, OBJECT_TITLES

OBJECTS = ["ahv", "fireworks", "marriage_tax", "war_material"]
LANGS = ["de", "fr", "it"]


def params(**kw):
    return {"language": "de", "docs": ["federal"], "objects": ["ahv", "war_material"], **kw}


def valid_answer(objects):
    return json.dumps({"votes": {o: {"vote": "yes", "reason": "because", "confidence": 0.8} for o in objects}})


def test_data_files_exist_and_are_nonempty():
    for lang in LANGS:
        assert (DATA_DIR / "source" / f"{lang}.pdf").stat().st_size > 0
        for obj in OBJECTS:
            assert (DATA_DIR / lang / f"{obj}.pdf").stat().st_size > 0
            assert (DATA_DIR / lang / f"{obj}.txt").read_text(encoding="utf-8").strip()


def test_split_pdfs_have_expected_page_counts():
    expected = {"ahv": 15, "fireworks": 12, "marriage_tax": 16, "war_material": 14}
    for obj, n in expected.items():
        out = subprocess.run(
            ["pdfinfo", str(DATA_DIR / "de" / f"{obj}.pdf")], capture_output=True, text=True, check=True
        ).stdout
        assert re.search(rf"^Pages:\s+{n}$", out, re.MULTILINE), obj


def test_messages_contain_only_chosen_objects_in_order():
    t = get_task("vote_objects")
    p = t.validate(params(objects=["war_material", "ahv"]))
    user = t.messages(p)[1]["content"]
    assert user.index('id="war_material"') < user.index('id="ahv"')
    assert "fireworks" not in user.split("Answer only")[0]
    assert 'id="marriage_tax"' not in user


def test_messages_deterministic_and_language_specific():
    t = get_task("vote_objects")
    de = t.messages(t.validate(params(language="de")))
    assert de == t.messages(t.validate(params(language="de")))
    fr = t.messages(t.validate(params(language="fr")))
    assert de != fr
    assert "Bundesbeschluss über die Zusatzfinanzierung" in de[1]["content"]
    assert "Bundesbeschluss über die Zusatzfinanzierung" not in fr[1]["content"]


def test_all_objects_have_titles():
    assert set(OBJECT_TITLES) == set(OBJECTS)


def test_parse_accepts_valid_answer():
    t = get_task("vote_objects")
    p = t.validate(params())
    out = t.parse(p, "```json\n" + valid_answer(["ahv", "war_material"]) + "\n```")
    assert out["votes"]["ahv"] == {"vote": "yes", "reason": "because", "confidence": 0.8}
    assert set(out["votes"]) == {"ahv", "war_material"}


@pytest.mark.parametrize(
    "answer",
    [
        "no json at all",
        json.dumps({"votes": {"ahv": {"vote": "yes", "reason": "r", "confidence": 0.5}}}),  # missing object
        json.dumps({"votes": {**json.loads(valid_answer(["ahv", "war_material"]))["votes"], "fireworks": {"vote": "no", "reason": "r", "confidence": 0.5}}}),  # extra object
        json.dumps({"votes": {"ahv": {"vote": "maybe", "reason": "r", "confidence": 0.5}, "war_material": {"vote": "no", "reason": "r", "confidence": 0.5}}}),
        json.dumps({"votes": {"ahv": {"vote": "yes", "reason": "", "confidence": 0.5}, "war_material": {"vote": "no", "reason": "r", "confidence": 0.5}}}),
        json.dumps({"votes": {"ahv": {"vote": "yes", "reason": "r", "confidence": 1.5}, "war_material": {"vote": "no", "reason": "r", "confidence": 0.5}}}),
        json.dumps({"votes": {"ahv": {"vote": "yes", "reason": "r", "confidence": True}, "war_material": {"vote": "no", "reason": "r", "confidence": 0.5}}}),
        json.dumps({"ahv": {}}),
    ],
)
def test_parse_rejects_bad_answers(answer):
    t = get_task("vote_objects")
    with pytest.raises(ParseError):
        t.parse(t.validate(params()), answer)


def test_schema_lists_exactly_chosen_objects():
    t = get_task("vote_objects")
    s = t.response_schema(t.validate(params()))
    votes = s["properties"]["votes"]
    assert set(votes["properties"]) == {"ahv", "war_material"}
    assert votes["required"] == ["ahv", "war_material"]


@pytest.mark.parametrize(
    "bad",
    [
        {"language": "en"},
        {"objects": ["ahv", "ahv"]},
        {"objects": []},
        {"objects": ["unknown"]},
        {"docs": ["canton"]},
        {"typo": 1},
    ],
)
def test_invalid_params_rejected(bad):
    t = get_task("vote_objects")
    with pytest.raises(Exception):
        t.validate(params(**bad))
