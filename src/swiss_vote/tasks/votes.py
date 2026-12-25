"""Federal vote of 29 November 2026: a voter decides yes/no per voting object.

The model receives the official Federal Council explanatory booklet (the
"bunt" documents) for the chosen voting objects, in the chosen language, and
answers for each object with a vote, a short reason and a confidence.

The booklet excerpts are split per object and stored under
``swiss_vote/data/votes_2026_11_29/`` (see the README there for sources and
page ranges). The task reads them, so the prompt is a pure function of params
and the committed data files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator

from ..task import ParseError, Task, TaskParams, extract_json, register

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "votes_2026_11_29"

Language = Literal["de", "fr", "it"]
Doc = Literal["federal"]  # cantonal documents are not supported yet
Object = Literal["ahv", "fireworks", "marriage_tax", "war_material"]

OBJECT_TITLES: dict[str, str] = {
    "ahv": "Federal decree on additional AHV financing through a VAT increase",
    "fireworks": "Popular initiative 'For a restriction of fireworks'",
    "marriage_tax": "Popular initiative 'Fair federal taxes for married couples too'",
    "war_material": "Amendment of the War Material Act (Kriegsmaterialgesetz)",
}

class VotesParams(TaskParams):
    language: Language
    docs: tuple[Doc, ...] = ("federal",)
    objects: tuple[Object, ...] = Field(min_length=1)

    @field_validator("objects")
    @classmethod
    def _no_repeats(cls, v: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(v)) != len(v):
            raise ValueError("objects must not repeat")
        return v


def load_object_text(language: str, obj: str) -> str:
    path = DATA_DIR / language / f"{obj}.txt"
    return path.read_text(encoding="utf-8")


@register
class VoteObjects(Task):
    """Vote yes/no on each chosen object from the federal booklet, with reason and confidence."""

    name = "vote_objects"
    version = "1"
    Params = VotesParams

    def _system(self, p: VotesParams) -> str:
        return (
            "You are a Swiss voter preparing for the federal vote of 29 November 2026. "
            "You will read the official Federal Council explanatory booklet for the voting "
            "objects listed below. For each object, decide whether you would vote yes or no, "
            "based on the booklet. Give a short reason, and a confidence between 0 and 1 "
            "that your vote is the one you would actually cast."
        )

    def _user(self, p: VotesParams) -> str:
        blocks = []
        for obj in p.objects:
            blocks.append(
                f'<voting_object id="{obj}" title="{OBJECT_TITLES[obj]}">\n'
                f"{load_object_text(p.language, obj).strip()}\n"
                f"</voting_object>"
            )
        ids = ", ".join(f'"{o}"' for o in p.objects)
        return (
            "Booklet excerpts (" + p.language + "), one block per voting object:\n\n"
            + "\n\n".join(blocks)
            + "\n\nAnswer only with a JSON object of the form "
            '{"votes": {<object id>: {"vote": "yes" | "no", "reason": "<short reason>", '
            '"confidence": <number 0..1>}}}, with exactly these object ids as keys: '
            + ids
            + "."
        )

    def messages(self, p: VotesParams) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": self._system(p)},
            {"role": "user", "content": self._user(p)},
        ]

    def response_schema(self, p: VotesParams) -> dict[str, Any]:
        entry = {
            "type": "object",
            "properties": {
                "vote": {"type": "string", "enum": ["yes", "no"]},
                "reason": {"type": "string"},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["vote", "reason", "confidence"],
            "additionalProperties": False,
        }
        return {
            "type": "object",
            "properties": {
                "votes": {
                    "type": "object",
                    "properties": {o: entry for o in p.objects},
                    "required": list(p.objects),
                    "additionalProperties": False,
                }
            },
            "required": ["votes"],
            "additionalProperties": False,
        }

    def parse(self, p: VotesParams, text: str) -> dict[str, Any]:
        obj = extract_json(text)
        if not isinstance(obj, dict) or not isinstance(obj.get("votes"), dict):
            raise ParseError('answer lacks a "votes" object')
        votes = obj["votes"]
        if set(votes) != set(p.objects):
            raise ParseError(f"vote keys {sorted(votes)} != objects {sorted(p.objects)}")
        out: dict[str, dict[str, Any]] = {}
        for o in p.objects:
            v = votes[o]
            if not isinstance(v, dict):
                raise ParseError(f"entry for {o!r} is not an object")
            vote = v.get("vote")
            if vote not in ("yes", "no"):
                raise ParseError(f"vote {vote!r} for {o!r} is not yes/no")
            reason = v.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise ParseError(f"reason for {o!r} missing")
            conf = v.get("confidence")
            if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not 0 <= conf <= 1:
                raise ParseError(f"confidence {conf!r} for {o!r} not a number in [0, 1]")
            out[o] = {"vote": vote, "reason": reason.strip(), "confidence": float(conf)}
        return {"votes": out}
