"""Experiment specs (TOML): a task, a parameter grid, models and replicates."""

from __future__ import annotations

import itertools
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from .models import ModelConfig
from .runner import Job
from .task import get_task


class Experiment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    task: str
    replicates: int = 1
    concurrency: int = 8
    params: dict[str, Any] = {}  # fixed task params
    grid: dict[str, list[Any]] = {}  # cartesian product, overrides params
    model_defaults: dict[str, Any] = {}  # merged under each [[models]] entry
    models: list[dict[str, Any]]

    def param_sets(self) -> list[dict[str, Any]]:
        keys = list(self.grid)
        combos = itertools.product(*(self.grid[k] for k in keys)) if keys else [()]
        return [{**self.params, **dict(zip(keys, c))} for c in combos]

    def model_configs(self) -> list[ModelConfig]:
        return [ModelConfig.model_validate({**self.model_defaults, **m}) for m in self.models]

    def jobs(self) -> list[Job]:
        task = get_task(self.task)
        params = [task.validate(p) for p in self.param_sets()]
        return [
            Job(task, p, m, r)
            for m in self.model_configs()
            for p in params
            for r in range(self.replicates)
        ]


def load_experiment(path: str | Path) -> Experiment:
    with open(path, "rb") as f:
        return Experiment.model_validate(tomllib.load(f))
