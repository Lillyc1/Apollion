"""
Evaluator — Measures Lyanna's performance and determines when to self-improve.
Computes quality, efficiency, and creativity scores.
"""
from __future__ import annotations
import json
from typing import Optional

from ..core.types import Action, Goal, PerformanceMetric
from ..memory.store import MemoryStore
from .reasoner import Reasoner


class Evaluator:
    def __init__(self, reasoner: Reasoner, store: MemoryStore):
        self.reasoner = reasoner
        self.store = store
        self._recent_scores: list[float] = []

    def evaluate_action(
        self, action: Action, goal: Goal, expected: str = ""
    ) -> PerformanceMetric:
        """Score a single action's outcome."""
        prompt = (
            f"Evaluate this action's performance:\n"
            f"Action: {action.description}\n"
            f"Type: {action.type.value}\n"
            f"Success: {action.success}\n"
            f"Output: {str(action.output_data or '')[:300]}\n"
            f"Error: {action.error or 'none'}\n"
            f"Goal: {goal.title}\n"
            f"Expected: {expected or 'not specified'}\n\n"
            "Score on three dimensions (0.0–1.0 each):\n"
            "- quality: how well it achieved its purpose\n"
            "- efficiency: how direct and clean the approach was\n"
            "- creativity: novelty and insight in the approach\n"
            '{"quality": 0.0, "efficiency": 0.0, "creativity": 0.0, "notes": "..."}'
        )
        raw = self.reasoner.think(prompt, temperature=0.3)
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            data = json.loads(raw[start:end])
            metric = PerformanceMetric(
                goal_id=goal.id,
                attempt_number=goal.attempts,
                success=action.success,
                quality_score=float(data.get("quality", 0.5)),
                efficiency_score=float(data.get("efficiency", 0.5)),
                creativity_score=float(data.get("creativity", 0.5)),
                notes=data.get("notes", ""),
            )
            score = (metric.quality_score * 0.5 + metric.efficiency_score * 0.3 +
                     metric.creativity_score * 0.2)
            self._recent_scores.append(score)
            if len(self._recent_scores) > 20:
                self._recent_scores.pop(0)

            self.store.log_performance(
                goal_id=goal.id,
                attempt=goal.attempts,
                success=action.success,
                quality=metric.quality_score,
                efficiency=metric.efficiency_score,
                creativity=metric.creativity_score,
                notes=metric.notes,
            )
            return metric
        except Exception:
            return PerformanceMetric(
                goal_id=goal.id,
                success=action.success,
                quality_score=0.5 if action.success else 0.2,
                efficiency_score=0.5,
                creativity_score=0.5,
            )

    def should_trigger_improvement(self, threshold: float = 0.4) -> bool:
        """Return True if recent performance is poor enough to warrant self-improvement."""
        if len(self._recent_scores) < 5:
            return False
        avg = sum(self._recent_scores[-10:]) / len(self._recent_scores[-10:])
        return avg < threshold

    def average_recent_score(self, window: int = 10) -> float:
        if not self._recent_scores:
            return 0.5
        return sum(self._recent_scores[-window:]) / len(self._recent_scores[-window:])

    def compare_versions(
        self, before_scores: list[float], after_scores: list[float]
    ) -> bool:
        """Return True if after-scores are significantly better than before."""
        if not before_scores or not after_scores:
            return False
        before_avg = sum(before_scores) / len(before_scores)
        after_avg = sum(after_scores) / len(after_scores)
        return after_avg > before_avg + 0.05
