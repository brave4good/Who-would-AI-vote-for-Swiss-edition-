"""Task abstraction: a task plus its parameters fully define the prompt.

A task is pure and deterministic: ``messages(params)`` must return the same
messages for the same params on every machine. Any randomness (e.g. argument
order) must be driven by a parameter such as ``shuffle_seed``. Bump ``version``
whenever the template or parsing changes, so old rows stay interpretable.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict

Message = dict[str, str]


class ParseError(ValueError):
    """The model answer could not be turned into a structured answer."""


class TaskParams(BaseModel):
    """Base class for task parameters. Unknown keys are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Task(ABC):
    name: ClassVar[str]
    version: ClassVar[str]
    Params: ClassVar[type[TaskParams]]

    def validate(self, params: dict[str, Any] | TaskParams) -> TaskParams:
        if isinstance(params, self.Params):
            return params
        return self.Params.model_validate(params)

    @abstractmethod
    def messages(self, p: TaskParams) -> list[Message]:
        """Build the chat messages sent to the model."""

    def response_schema(self, p: TaskParams) -> dict[str, Any] | None:
        """Optional JSON schema; used when a model is run with json_mode='schema'."""
        return None

    @abstractmethod
    def parse(self, p: TaskParams, text: str) -> dict[str, Any]:
        """Turn the raw answer text into a structured answer. Raise ParseError."""


_REGISTRY: dict[str, type[Task]] = {}


def register(cls: type[Task]) -> type[Task]:
    if cls.name in _REGISTRY:
        raise ValueError(f"duplicate task name {cls.name!r}")
    _REGISTRY[cls.name] = cls
    return cls


def get_task(name: str) -> Task:
    from . import tasks  # noqa: F401  (populates the registry)

    try:
        return _REGISTRY[name]()
    except KeyError:
        raise KeyError(f"unknown task {name!r}; known: {sorted(_REGISTRY)}") from None


def list_tasks() -> list[str]:
    from . import tasks  # noqa: F401

    return sorted(_REGISTRY)


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(text: str) -> Any:
    """Parse JSON from a model answer, tolerating code fences and stray prose."""
    candidates = [text.strip()]
    candidates += [m.strip() for m in _FENCE.findall(text)]
    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        candidates.append(text[start : end + 1])
    for c in candidates:
        try:
            return json.loads(c)
        except json.JSONDecodeError:
            continue
    raise ParseError("no valid JSON object found in answer")
