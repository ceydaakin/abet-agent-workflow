"""A local model that continues a conversation, and the store that remembers what it said."""

import hashlib
import json
from collections.abc import Callable
from functools import cached_property
from pathlib import Path
from typing import Any

from abet_agent.config import ModelConfig

Message = dict[str, Any]
Ask = Callable[[list[Message], list[dict[str, Any]]], str]


class LocalModel:
    """Greedy decoding with a pinned revision, so a rerun gives the same replies."""

    def __init__(self, config: ModelConfig, max_tokens: int) -> None:
        self._config = config
        self._max_tokens = max_tokens

    @cached_property
    def _loaded(self) -> tuple[Any, Any]:
        from mlx_vlm import load

        model, processor = load(self._config.repo, revision=self._config.revision)
        return model, processor

    def ask(self, messages: list[Message], tools: list[dict[str, Any]]) -> str:
        from mlx_vlm import generate

        model, processor = self._loaded
        tokenizer = getattr(processor, "tokenizer", processor)
        # enable_thinking is read by the Qwen3.5 template and ignored by the Qwen3-VL one.
        prompt = tokenizer.apply_chat_template(
            messages,
            tools=tools or None,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        result = generate(
            model, processor, prompt, max_tokens=self._max_tokens, temperature=0.0, verbose=False
        )
        return str(result.text)


class ReplyStore:
    """Replies by a hash of everything the model saw. A stopped run continues where it was."""

    def __init__(self, path: Path, ask: Ask | None = None) -> None:
        self._path = path
        self._ask = ask
        self._replies = _read(path)
        self.asked = 0

    def ask(self, messages: list[Message], tools: list[dict[str, Any]]) -> str:
        seen = json.dumps([messages, tools], sort_keys=True)
        key = hashlib.sha256(seen.encode()).hexdigest()[:20]
        if key not in self._replies:
            if self._ask is None:
                raise LookupError(f"{self._path} has no reply for this conversation; run `ask`")
            self._replies[key] = self._ask(messages, tools)
            self.asked += 1
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a") as file:
                file.write(json.dumps({"key": key, "reply": self._replies[key]}) + "\n")
        return self._replies[key]


def _read(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    lines = path.read_text().splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        # A crash cut the last line. Drop it, or the next reply would be glued to it.
        lines.pop()
        path.write_text("".join(lines))
    return {raw["key"]: raw["reply"] for raw in map(json.loads, lines)}
