"""
Episodic memory — the "diary" of Lyanna's lived experiences.
Each episode is a narrative snapshot: what happened, what Lyanna tried, what resulted.
High emotional weight → higher initial salience.
"""
from __future__ import annotations
from datetime import datetime
from typing import Optional

from ..core.types import Memory, MemoryType, Action, Goal, Reflection
from .store import MemoryStore


class EpisodicMemory:
    def __init__(self, store: MemoryStore):
        self.store = store

    def record_episode(
        self,
        event: str,
        action: Optional[Action] = None,
        goal: Optional[Goal] = None,
        outcome: str = "",
        emotional_weight: float = 0.0,
        tags: Optional[list[str]] = None,
    ) -> Memory:
        """Record a lived experience."""
        parts = [f"[EPISODE] {event}"]
        if action:
            parts.append(f"Action: {action.type.value} — {action.description}")
            if action.output_data:
                output_str = str(action.output_data)[:500]
                parts.append(f"Result: {output_str}")
            parts.append(f"Success: {action.success}")
        if goal:
            parts.append(f"Goal context: {goal.title}")
        if outcome:
            parts.append(f"Outcome: {outcome}")

        content = "\n".join(parts)

        # Stronger emotional valence → higher salience
        salience = min(1.0, 0.6 + abs(emotional_weight) * 0.4)

        episode_tags = tags or []
        if action:
            episode_tags.append(action.type.value)
        if goal:
            episode_tags.append(f"goal:{goal.id[:8]}")
        if action and action.success:
            episode_tags.append("success")
        elif action and not action.success:
            episode_tags.append("failure")

        memory = Memory(
            type=MemoryType.EPISODIC,
            content=content,
            tags=episode_tags,
            salience=salience,
            emotional_weight=emotional_weight,
            source="agent_experience",
        )
        return self.store.save(memory)

    def record_reflection(self, reflection: Reflection, goal: Optional[Goal] = None) -> Memory:
        """Store a reflection as an episode."""
        parts = [
            "[REFLECTION]",
            f"What happened: {reflection.what_happened}",
            f"What worked: {reflection.what_worked}",
            f"What failed: {reflection.what_failed}",
            f"Why: {reflection.why_it_worked_or_failed}",
        ]
        if reflection.novel_insights:
            parts.append("Novel insights: " + "; ".join(reflection.novel_insights))
        if reflection.knowledge_frontier:
            parts.append(f"Frontier: {reflection.knowledge_frontier}")

        content = "\n".join(parts)
        tags = ["reflection"]
        if goal:
            tags.append(f"goal:{goal.id[:8]}")
        if reflection.novel_insights:
            tags.append("novel_insight")

        memory = Memory(
            type=MemoryType.EPISODIC,
            content=content,
            tags=tags,
            salience=0.75,
            emotional_weight=reflection.confidence - 0.5,
            source="self_reflection",
            metadata={"confidence": reflection.confidence},
        )
        return self.store.save(memory)

    def recall_similar(self, situation: str, limit: int = 8) -> list[Memory]:
        return self.store.search(situation, memory_type=MemoryType.EPISODIC, limit=limit)

    def recall_failures(self, context: str = "", limit: int = 5) -> list[Memory]:
        failures = self.store.search(
            f"failure {context}", memory_type=MemoryType.EPISODIC, limit=limit
        )
        return [m for m in failures if "failure" in m.tags]

    def recall_successes(self, context: str = "", limit: int = 5) -> list[Memory]:
        successes = self.store.search(
            f"success {context}", memory_type=MemoryType.EPISODIC, limit=limit
        )
        return [m for m in successes if "success" in m.tags]

    def get_timeline(self, n: int = 20) -> list[Memory]:
        return self.store.get_recent(n, memory_type=MemoryType.EPISODIC)
