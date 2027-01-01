"""The only way from a draft to the outbox. The outbox is a local folder: nothing is ever sent."""

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from abet_agent.workflows.drafts import Draft
from abet_agent.workflows.ledger import Entry, Event, Ledger

VALID_FOR = timedelta(hours=24)


class Refused(Exception):
    """The draft may not be released. The reason is safe to show."""


class Gate:
    def __init__(
        self,
        ledger: Ledger,
        outbox: Path,
        approvers: frozenset[str],
        data_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._ledger = ledger
        self._outbox = outbox
        self._approvers = approvers
        self._version = data_version
        self._now = now

    def submit(self, draft: Draft) -> None:
        with self._ledger.locked():
            self._write(draft, Event.DRAFTED, "agent")

    def decide(self, draft: Draft, approver: str, approved: bool) -> None:
        """Records one person's decision about one exact draft."""
        with self._ledger.locked():
            if approver not in self._approvers:
                self._refuse(draft, approver, f"{approver} may not approve")
            if not any(entry.event is Event.DRAFTED for entry in self._history(draft)):
                self._refuse(draft, approver, "this exact draft was never submitted")
            self._write(draft, Event.APPROVED if approved else Event.DENIED, approver)

    def release(self, draft: Draft) -> Path:
        """Use up the approval first, then write. A crash in between loses a file, never doubles."""
        with self._ledger.locked():
            reason = self._objection(draft)
            if reason:
                self._refuse(draft, "gate", reason)
            self._write(draft, Event.RELEASED, "gate")
            self._outbox.mkdir(parents=True, exist_ok=True)
            path = self._outbox / f"{draft.kind}-{draft.digest[:12]}.txt"
            path.write_text(f"NOT SENT. Target: {draft.target}\n\n{draft.body}")
            return path

    def _objection(self, draft: Draft) -> str | None:
        decisions = [e for e in self._history(draft) if e.event is not Event.REFUSED]
        if any(entry.event is Event.RELEASED for entry in decisions):
            return "this draft was already released once"
        last = decisions[-1] if decisions else None
        if last is None or last.event is Event.DRAFTED:
            return "nobody approved this exact draft"
        if last.event is Event.DENIED:
            return f"{last.actor} denied this draft"
        if self._now() - datetime.fromisoformat(last.time) > VALID_FOR:
            return "the approval has expired"
        if draft.data_version != self._version:
            return f"the data is now version {self._version}, the draft used {draft.data_version}"
        return None

    def _history(self, draft: Draft) -> list[Entry]:
        return [entry for entry in self._ledger.entries() if entry.digest == draft.digest]

    def _write(self, draft: Draft, event: Event, actor: str, reason: str = "") -> None:
        time = self._now().isoformat()
        self._ledger.append(
            Entry(time, event, draft.digest, draft.kind, draft.target, actor, reason)
        )

    def _refuse(self, draft: Draft, actor: str, reason: str) -> None:
        self._write(draft, Event.REFUSED, actor, reason)
        raise Refused(reason)
