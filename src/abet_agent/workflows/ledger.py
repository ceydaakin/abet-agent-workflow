"""An append-only record of decisions. Each line carries the hash of the one before it.

This shows edits to past lines. It does not stop someone who can rewrite the whole file, and it
cannot show that the newest lines were cut off.
"""

import fcntl
import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

START = "0" * 64


class Event(StrEnum):
    DRAFTED = "drafted"
    APPROVED = "approved"
    DENIED = "denied"
    RELEASED = "released"
    REFUSED = "refused"


@dataclass(frozen=True)
class Entry:
    time: str
    event: Event
    digest: str
    kind: str
    target: str
    actor: str
    reason: str = ""


class Ledger:
    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def locked(self) -> Iterator["Ledger"]:
        """One process at a time may read, decide and write."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.with_suffix(".lock").open("w") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield self

    def entries(self) -> list[Entry]:
        """Raises when a line was changed, removed or reordered."""
        previous = START
        result: list[Entry] = []
        for raw in self._lines():
            entry = {key: value for key, value in raw.items() if key not in ("previous", "hash")}
            if raw["previous"] != previous or raw["hash"] != _chained(previous, entry):
                raise ValueError(f"{self._path} was changed at entry {len(result) + 1}")
            previous = raw["hash"]
            event = Event(entry.pop("event"))
            result.append(Entry(event=event, **entry))
        return result

    def append(self, entry: Entry) -> None:
        self.entries()
        lines = self._lines()
        previous = lines[-1]["hash"] if lines else START
        raw = asdict(entry)
        line = {**raw, "previous": previous, "hash": _chained(previous, raw)}
        with self._path.open("a") as file:
            file.write(json.dumps(line) + "\n")

    def _lines(self) -> list[dict[str, str]]:
        if not self._path.exists():
            return []
        try:
            return [json.loads(line) for line in self._path.read_text().splitlines()]
        except json.JSONDecodeError as error:
            raise ValueError(f"{self._path} has a line that was cut or damaged") from error


def _chained(previous: str, entry: dict[str, str]) -> str:
    return hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
