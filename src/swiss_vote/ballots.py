"""Ballot manifests: which voting objects a voting day has, and where their texts are.

Each voting day has a folder ``data/ballots/<YYYY-MM-DD>/`` with a
``ballot.toml``. The manifest lists every voting object (federal, cantonal or
communal) with its title, kind, available languages, sources and page ranges.
The extracted texts live in ``<text_dir>/<language>/<object id>.txt`` with
``=== page N ===`` markers, as produced by ``pdftotext -raw`` per page.

Adding a voting day or a canton means adding data, not code.
"""

from __future__ import annotations

import tomllib
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

BALLOTS_DIR = Path(__file__).resolve().parent / "data" / "ballots"

Level = Literal["federal", "cantonal", "communal"]
Language = Literal["de", "fr", "it", "rm"]

_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str
    url: str | None = None
    reference: str | None = None  # e.g. "BBl 2026 1772"
    sha256: str | None = None  # of the downloaded file, once it is in the repo
    retrieved: date | None = None


class VotingObject(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str  # English title, used in the prompt (as in the November tasks)
    title_official: str | None = None  # official German title
    level: Level = "federal"
    canton: str | None = None  # two-letter code for cantonal and communal objects
    municipality: str | None = None
    kind: str  # e.g. popular_initiative, optional_referendum, mandatory_referendum
    languages: tuple[Language, ...]
    argument_pages: tuple[int, ...] = ()
    law_text_pages: tuple[int, ...] = ()
    sources: tuple[Source, ...] = ()

    @model_validator(mode="after")
    def _canton_matches_level(self) -> VotingObject:
        if self.level == "federal" and (self.canton or self.municipality):
            raise ValueError(f"{self.id}: a federal object has no canton or municipality")
        if self.level in ("cantonal", "communal") and not self.canton:
            raise ValueError(f"{self.id}: a {self.level} object needs a canton")
        if self.level == "communal" and not self.municipality:
            raise ValueError(f"{self.id}: a communal object needs a municipality")
        return self


class Ballot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    date: date
    text_dir: str = "."  # relative to the manifest
    status: str = ""  # free text, e.g. "booklet pending"
    objects: tuple[VotingObject, ...]
    root: Path = Path(".")  # folder of the manifest, set by load_ballot

    @model_validator(mode="after")
    def _unique_ids(self) -> Ballot:
        ids = [o.id for o in self.objects]
        if len(set(ids)) != len(ids):
            raise ValueError("voting object ids must be unique")
        return self

    @property
    def date_text(self) -> str:
        """The date as the November prompts write it, e.g. '29 November 2026'."""
        return f"{self.date.day} {_MONTHS[self.date.month - 1]} {self.date.year}"

    def object(self, obj_id: str) -> VotingObject:
        for o in self.objects:
            if o.id == obj_id:
                return o
        raise KeyError(f"ballot {self.date}: unknown object {obj_id!r}; known: {[o.id for o in self.objects]}")

    def text_path(self, language: str, obj_id: str) -> Path:
        return (self.root / self.text_dir / language / f"{obj_id}.txt").resolve()

    def text(self, language: str, obj_id: str) -> str:
        o = self.object(obj_id)
        if language not in o.languages:
            raise ValueError(f"{obj_id}: no {language} text; available: {list(o.languages)}")
        path = self.text_path(language, obj_id)
        if not path.exists():
            raise FileNotFoundError(
                f"{path} is missing. Add the extracted booklet text for {language}/{obj_id}"
                + (f" ({self.status})" if self.status else "")
            )
        return path.read_text(encoding="utf-8")


@cache
def load_ballot(ballot_date: str) -> Ballot:
    path = BALLOTS_DIR / ballot_date / "ballot.toml"
    if not path.exists():
        known = sorted(p.parent.name for p in BALLOTS_DIR.glob("*/ballot.toml"))
        raise KeyError(f"no ballot manifest for {ballot_date!r}; known: {known}")
    with path.open("rb") as f:
        data = tomllib.load(f)
    return Ballot.model_validate({**data, "root": path.parent})


def list_ballots() -> list[str]:
    return sorted(p.parent.name for p in BALLOTS_DIR.glob("*/ballot.toml"))
