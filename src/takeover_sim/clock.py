"""Simulated clock.

Time in the simulation is purely logical: one tick is one simulated day and no
wall-clock time is involved, so months of simulated time run in well under a
second. The clock only maps a day index to a calendar date for reporting.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class SimClock:
    start: date
    day: int = 0

    @classmethod
    def from_iso(cls, start_date: str) -> SimClock:
        return cls(start=date.fromisoformat(start_date))

    @property
    def today(self) -> date:
        return self.start + timedelta(days=self.day)

    def at(self, day: int) -> date:
        return self.start + timedelta(days=day)

    def advance(self, days: int = 1) -> SimClock:
        if days < 0:
            raise ValueError("the simulated clock only moves forward")
        return SimClock(self.start, self.day + days)
