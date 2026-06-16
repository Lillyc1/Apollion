"""
Goal management — Lyanna receives objectives and decomposes them into a hierarchy.
Goals can spawn sub-goals. Progress propagates up the hierarchy.
"""
from __future__ import annotations
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..core.types import Goal, GoalStatus


class GoalManager:
    def __init__(self, persistence_path: str = "data/goals.json"):
        self._path = Path(persistence_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._goals: dict[str, Goal] = {}
        self._load()

    def create(
        self,
        title: str,
        description: str,
        success_criteria: str,
        priority: int = 5,
        parent_id: Optional[str] = None,
        deadline: Optional[datetime] = None,
    ) -> Goal:
        goal = Goal(
            title=title,
            description=description,
            success_criteria=success_criteria,
            priority=priority,
            status=GoalStatus.ACTIVE,
            parent_id=parent_id,
            deadline=deadline,
        )
        self._goals[goal.id] = goal

        if parent_id and parent_id in self._goals:
            self._goals[parent_id].sub_goal_ids.append(goal.id)

        self._save()
        return goal

    def get(self, goal_id: str) -> Optional[Goal]:
        return self._goals.get(goal_id)

    def get_active(self) -> list[Goal]:
        return [g for g in self._goals.values() if g.status == GoalStatus.ACTIVE]

    def get_roots(self) -> list[Goal]:
        return [g for g in self._goals.values() if g.parent_id is None]

    def update_progress(self, goal_id: str, progress: float):
        if goal_id not in self._goals:
            return
        goal = self._goals[goal_id]
        goal.progress = min(1.0, max(0.0, progress))
        if goal.progress >= 1.0:
            goal.status = GoalStatus.COMPLETED

        if goal.parent_id and goal.parent_id in self._goals:
            self._propagate_progress(goal.parent_id)

        self._save()

    def mark_failed(self, goal_id: str, reason: str = ""):
        if goal_id in self._goals:
            self._goals[goal_id].status = GoalStatus.FAILED
            self._goals[goal_id].metadata["failure_reason"] = reason
            self._save()

    def decompose(
        self, goal: Goal, sub_titles: list[tuple[str, str, str]]
    ) -> list[Goal]:
        """Create sub-goals from (title, description, success_criteria) tuples."""
        sub_goals = []
        for title, desc, criteria in sub_titles:
            sg = self.create(
                title=title,
                description=desc,
                success_criteria=criteria,
                priority=goal.priority,
                parent_id=goal.id,
            )
            sub_goals.append(sg)
        return sub_goals

    def _propagate_progress(self, parent_id: str):
        parent = self._goals[parent_id]
        if not parent.sub_goal_ids:
            return
        child_progresses = [
            self._goals[cid].progress
            for cid in parent.sub_goal_ids
            if cid in self._goals
        ]
        if child_progresses:
            parent.progress = sum(child_progresses) / len(child_progresses)
            if parent.progress >= 1.0:
                parent.status = GoalStatus.COMPLETED

    def _save(self):
        data = {}
        for gid, g in self._goals.items():
            data[gid] = {
                "id": g.id,
                "title": g.title,
                "description": g.description,
                "success_criteria": g.success_criteria,
                "priority": g.priority,
                "status": g.status.value,
                "parent_id": g.parent_id,
                "sub_goal_ids": g.sub_goal_ids,
                "created_at": g.created_at.isoformat(),
                "progress": g.progress,
                "attempts": g.attempts,
                "metadata": g.metadata,
            }
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _load(self):
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            for gid, d in data.items():
                g = Goal(
                    id=d["id"],
                    title=d["title"],
                    description=d["description"],
                    success_criteria=d.get("success_criteria", ""),
                    priority=d.get("priority", 5),
                    status=GoalStatus(d.get("status", "active")),
                    parent_id=d.get("parent_id"),
                    sub_goal_ids=d.get("sub_goal_ids", []),
                    created_at=datetime.fromisoformat(d["created_at"]),
                    progress=d.get("progress", 0.0),
                    attempts=d.get("attempts", 0),
                    metadata=d.get("metadata", {}),
                )
                self._goals[gid] = g
        except Exception:
            pass
