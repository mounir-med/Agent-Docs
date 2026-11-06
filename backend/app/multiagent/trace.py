"""Ordered, serialisable trace of what happens between agents."""

from __future__ import annotations

from datetime import UTC, datetime


class Tracer:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def record(self, agent: str, event: str, **fields) -> dict:
        entry = {
            "seq": len(self.events) + 1,
            "at": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "agent": agent,
            "event": event,
        }
        entry.update({key: value for key, value in fields.items() if value is not None})
        self.events.append(entry)
        return entry
