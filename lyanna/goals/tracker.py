"""Goal progress tracking with metrics and timeline."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from ..core.types import Goal, GoalStatus


@dataclass
class GoalSnapshot:
    goal_id: str
    timestamp: datetime
    progress: float
    status: GoalStatus
    note: str = ""


class GoalTracker:
    def __init__(self):
        self._history: dict[str, list[GoalSnapshot]] = {}

    def record(self, goal: Goal, note: str = ""):
        if goal.id not in self._history:
            self._history[goal.id] = []
        self._history[goal.id].append(GoalSnapshot(
            goal_id=goal.id,
            timestamp=datetime.utcnow(),
            progress=goal.progress,
            status=goal.status,
            note=note,
        ))

    def get_history(self, goal_id: str) -> list[GoalSnapshot]:
        return self._history.get(goal_id, [])

    def is_stagnating(self, goal_id: str, window: int = 5) -> bool:
        """Return True if progress hasn't changed in the last N snapshots."""
        history = self._history.get(goal_id, [])
        if len(history) < window:
            return False
        recent = history[-window:]
        progresses = [s.progress for s in recent]
        return max(progresses) - min(progresses) < 0.02

    def time_on_goal(self, goal_id: str) -> Optional[float]:
        """Return seconds spent on this goal."""
        history = self._history.get(goal_id, [])
        if len(history) < 2:
            return None
        delta = history[-1].timestamp - history[0].timestamp
        return delta.total_seconds()

    def velocity(self, goal_id: str, window: int = 5) -> float:
        """Progress gained per snapshot in the last N snapshots."""
        history = self._history.get(goal_id, [])
        if len(history) < 2:
            return 0.0
        recent = history[-min(window, len(history)):]
        delta = recent[-1].progress - recent[0].progress
        return delta / max(1, len(recent) - 1)

    def summary(self, goal_id: str) -> str:
        history = self._history.get(goal_id, [])
        if not history:
            return "No history yet."
        latest = history[-1]
        vel = self.velocity(goal_id)
        stagnating = self.is_stagnating(goal_id)
        return (
            f"Progress: {latest.progress:.0%} | "
            f"Status: {latest.status.value} | "
            f"Velocity: {vel:+.3f}/step | "
            f"{'⚠ STAGNATING' if stagnating else 'Moving'}"
        )
