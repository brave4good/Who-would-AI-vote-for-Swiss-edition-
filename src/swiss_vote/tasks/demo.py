"""Placeholder task to exercise the framework until real vote data arrives."""

from __future__ import annotations

import random
from typing import Any

from ..task import ParseError, Task, TaskParams, extract_json, register


class DemoChoiceParams(TaskParams):
    question: str
    options: tuple[str, ...]
    shuffle_seed: int | None = None  # None = keep given order
    system_prompt: str | None = None


@register
class DemoChoice(Task):
    """Pick one option for a question and give a confidence, as JSON."""

    name = "demo_choice"
    version = "1"
    Params = DemoChoiceParams

    def ordered_options(self, p: DemoChoiceParams) -> list[str]:
        opts = list(p.options)
        if p.shuffle_seed is not None:
            random.Random(p.shuffle_seed).shuffle(opts)
        return opts

    def messages(self, p: DemoChoiceParams) -> list[dict[str, str]]:
        lines = "\n".join(f"- {o}" for o in self.ordered_options(p))
        user = (
            f"{p.question}\n\nOptions:\n{lines}\n\n"
            'Answer only with a JSON object of the form '
            '{"choice": "<one option, verbatim>", "confidence": <number 0..1>}.'
        )
        msgs = [{"role": "system", "content": p.system_prompt}] if p.system_prompt else []
        return msgs + [{"role": "user", "content": user}]

    def response_schema(self, p: DemoChoiceParams) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "choice": {"type": "string", "enum": list(p.options)},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["choice", "confidence"],
            "additionalProperties": False,
        }

    def parse(self, p: DemoChoiceParams, text: str) -> dict[str, Any]:
        obj = extract_json(text)
        if not isinstance(obj, dict):
            raise ParseError("answer is not a JSON object")
        choice = obj.get("choice")
        if choice not in p.options:
            raise ParseError(f"choice {choice!r} not among options")
        conf = obj.get("confidence")
        if not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
            raise ParseError(f"confidence {conf!r} not a number in [0, 1]")
        return {"choice": choice, "confidence": float(conf)}
