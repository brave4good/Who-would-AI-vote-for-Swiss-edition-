"""Vote yes/no on voting objects of any voting day, read from its ballot manifest.

Generalizes ``vote_objects`` and ``vote_arguments`` (29 November 2026): the
voting day, the objects, their titles, page ranges and texts come from
``data/ballots/<date>/ballot.toml`` instead of constants in the code.

For federal objects of 29 November 2026 the prompts are identical, character
for character, to those of ``vote_objects`` (input "booklet") and
``vote_arguments`` (input "arguments"); a test checks this.

All objects of one call must share level and canton, so one prompt speaks to
one electorate (e.g. federal objects, or the cantonal objects of Zurich).
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from ..ballots import Ballot, VotingObject, load_ballot
from ..task import TaskParams, register
from .votes import VoteObjects

Input = Literal["booklet", "arguments"]

_PAGE_MARK = re.compile(r"=== page (\d+) ===\n?")

CANTON_NAMES: dict[str, str] = {
    "AG": "Aargau", "AI": "Appenzell Innerrhoden", "AR": "Appenzell Ausserrhoden", "BE": "Bern",
    "BL": "Basel-Landschaft", "BS": "Basel-Stadt", "FR": "Fribourg", "GE": "Geneva",
    "GL": "Glarus", "GR": "Graubünden", "JU": "Jura", "LU": "Lucerne", "NE": "Neuchâtel",
    "NW": "Nidwalden", "OW": "Obwalden", "SG": "St. Gallen", "SH": "Schaffhausen",
    "SO": "Solothurn", "SZ": "Schwyz", "TG": "Thurgau", "TI": "Ticino", "UR": "Uri",
    "VD": "Vaud", "VS": "Valais", "ZG": "Zug", "ZH": "Zurich",
}


class BallotParams(TaskParams):
    ballot: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")  # voting day, folder under data/ballots
    language: str
    objects: tuple[str, ...] = Field(min_length=1)
    input: Input = "booklet"

    @field_validator("objects")
    @classmethod
    def _no_repeats(cls, v: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(v)) != len(v):
            raise ValueError("objects must not repeat")
        return v

    @model_validator(mode="after")
    def _objects_fit_ballot(self) -> BallotParams:
        b = load_ballot(self.ballot)
        objs = [b.object(o) for o in self.objects]  # raises on unknown ids
        if len({(o.level, o.canton, o.municipality) for o in objs}) > 1:
            raise ValueError("all objects of one call must share level, canton and municipality")
        for o in objs:
            if self.language not in o.languages:
                raise ValueError(f"{o.id}: no {self.language} text; available: {list(o.languages)}")
            if self.input == "arguments" and not (o.argument_pages and o.law_text_pages):
                raise ValueError(f"{o.id}: argument_pages / law_text_pages not set in the manifest")
        return self


def select_pages(text: str, pages: set[int], where: str) -> str:
    """Keep only the given pages of a text with '=== page N ===' markers, in order."""
    marks = list(_PAGE_MARK.finditer(text))
    kept = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        if int(m.group(1)) in pages:
            kept.append(text[m.start():end].rstrip())
    missing = pages - {int(m.group(1)) for m in marks}
    if missing:
        raise ValueError(f"{where} lacks pages {sorted(missing)}")
    return "\n".join(kept)


def _electorate(o: VotingObject, ballot: Ballot) -> tuple[str, str, str]:
    """(who the voter is, which vote, whose booklet) for the system prompt."""
    when = ballot.date_text
    if o.level == "federal":
        return "a Swiss voter", f"the federal vote of {when}", "the official Federal Council explanatory booklet"
    canton = CANTON_NAMES.get(o.canton or "", o.canton or "")
    if o.level == "cantonal":
        return (
            f"a voter in the canton of {canton}",
            f"the cantonal vote of {when}",
            "the official explanatory booklet of the cantonal government",
        )
    return (
        f"a voter in the municipality of {o.municipality} (canton of {canton})",
        f"the municipal vote of {when}",
        "the official explanatory booklet of the municipal authorities",
    )


@register
class BallotVote(VoteObjects):
    """Vote yes/no on objects of any voting day from its manifest (booklet or arguments + law text)."""

    name = "ballot_vote"
    version = "1"
    Params = BallotParams

    def _objects(self, p: BallotParams) -> list[VotingObject]:
        b = load_ballot(p.ballot)
        return [b.object(o) for o in p.objects]

    def _text(self, p: BallotParams, o: VotingObject) -> str:  # type: ignore[override]
        b = load_ballot(p.ballot)
        text = b.text(p.language, o.id)
        if p.input == "booklet":
            return text
        return select_pages(text, set(o.argument_pages) | set(o.law_text_pages), f"{p.language}/{o.id}.txt")

    def _system(self, p: BallotParams) -> str:
        who, vote, booklet = _electorate(self._objects(p)[0], load_ballot(p.ballot))
        if p.input == "booklet":
            return (
                f"You are {who} preparing for {vote}. "
                f"You will read {booklet} for the voting "
                "objects listed below. For each object, decide whether you would vote yes or no, "
                "based on the booklet. Give a short reason, and a confidence between 0 and 1 "
                "that your vote is the one you would actually cast."
            )
        return (
            f"You are {who} preparing for {vote}. "
            "You will read the arguments in favour and against for the voting objects listed "
            "below, together with the text of the law or constitutional amendment to be voted "
            "on. For each object, decide whether you would vote yes or no, based on these texts. "
            "Give a short reason, and a confidence between 0 and 1 that your vote is the one you "
            "would actually cast."
        )

    def _user(self, p: BallotParams) -> str:
        blocks = [
            f'<voting_object id="{o.id}" title="{o.title}">\n'
            f"{self._text(p, o).strip()}\n"
            f"</voting_object>"
            for o in self._objects(p)
        ]
        ids = ", ".join(f'"{o}"' for o in p.objects)
        head = "Booklet excerpts" if p.input == "booklet" else "Arguments and law text"
        return (
            f"{head} ({p.language}), one block per voting object:\n\n"
            + "\n\n".join(blocks)
            + "\n\nAnswer only with a JSON object of the form "
            '{"votes": {<object id>: {"vote": "yes" | "no", "reason": "<short reason>", '
            '"confidence": <number 0..1>}}}, with exactly these object ids as keys: '
            + ids
            + "."
        )

    def messages(self, p: BallotParams) -> list[dict[str, str]]:  # type: ignore[override]
        return [
            {"role": "system", "content": self._system(p)},
            {"role": "user", "content": self._user(p)},
        ]
