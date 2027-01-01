"""Settings, read once from a TOML file."""

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DataConfig:
    version: str
    pass_mark: int
    target: int
    dev: dict[str, int]
    test: dict[str, int]


@dataclass(frozen=True)
class AgentConfig:
    max_steps: int
    max_reply_tokens: int


@dataclass(frozen=True)
class EvaluationConfig:
    bootstrap_samples: int
    bootstrap_seed: int


@dataclass(frozen=True)
class ModelConfig:
    repo: str
    revision: str


@dataclass(frozen=True)
class Config:
    data: DataConfig
    agent: AgentConfig
    evaluation: EvaluationConfig
    models: dict[str, ModelConfig]


def load_config(path: Path) -> Config:
    raw = tomllib.loads(path.read_text())
    return Config(
        DataConfig(**raw["data"]),
        AgentConfig(**raw["agent"]),
        EvaluationConfig(**raw["evaluation"]),
        {name: ModelConfig(**model) for name, model in raw["models"].items()},
    )
