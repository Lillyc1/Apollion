"""
Working memory — Lyanna's short-term consciousness.
Holds the current context: active goal, recent actions, retrieved memories,
and the current "thought thread". Limited capacity forces prioritization.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

from ..core.types import Memory, Goal, Action


@dataclass
class WorkingContext:
    """A snapshot of Lyanna's current state of mind."""
    active_goal: Optional[Goal] = None
    thought: str = ""
    recent_actions: list[Action] = field(default_factory=list)
    retrieved_memories: list[Memory] = field(default_factory=list)
    hypotheses: list[str] = field(default_factory=list)   # active hypotheses
    knowledge_gaps: list[str] = field(default_factory=list)  # what's unknown
    iteration: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class WorkingMemory:
    """Short-term memory with fixed capacity. Oldest items are evicted first."""

    def __init__(self, capacity: int = 20):
        self.capacity = capacity
        self._items: deque[Memory] = deque(maxlen=capacity)
        self._context = WorkingContext()

    def push(self, memory: Memory):
        self._items.appendleft(memory)

    def get_all(self) -> list[Memory]:
        return list(self._items)

    def clear(self):
        self._items.clear()

    def set_context(self, **kwargs):
        for k, v in kwargs.items():
            if hasattr(self._context, k):
                setattr(self._context, k, v)

    def get_context(self) -> WorkingContext:
        return self._context

    def add_action(self, action: Action):
        self._context.recent_actions.append(action)
        if len(self._context.recent_actions) > self.capacity:
            self._context.recent_actions.pop(0)

    def add_hypothesis(self, hypothesis: str):
        if hypothesis not in self._context.hypotheses:
            self._context.hypotheses.append(hypothesis)

    def add_knowledge_gap(self, gap: str):
        if gap not in self._context.knowledge_gaps:
            self._context.knowledge_gaps.append(gap)

    def load_memories(self, memories: list[Memory]):
        for m in memories:
            self.push(m)
        self._context.retrieved_memories = memories[:self.capacity]

    def increment_iteration(self):
        self._context.iteration += 1

    def to_context_string(self) -> str:
        """Serialise working memory into a string for prompt injection."""
        parts = []
        ctx = self._context

        if ctx.active_goal:
            parts.append(f"[ACTIVE GOAL] {ctx.active_goal.title}")
            parts.append(f"  Description: {ctx.active_goal.description}")
            parts.append(f"  Success criteria: {ctx.active_goal.success_criteria}")
            parts.append(f"  Progress: {ctx.active_goal.progress:.0%}")
            parts.append(f"  Iteration: {ctx.iteration}")

        if ctx.thought:
            parts.append(f"\n[CURRENT THOUGHT]\n{ctx.thought}")

        if ctx.retrieved_memories:
            parts.append("\n[RELEVANT MEMORIES]")
            for m in ctx.retrieved_memories[:8]:
                parts.append(f"  [{m.type.value}|sal={m.salience:.2f}] {m.content[:200]}")

        if ctx.recent_actions:
            parts.append("\n[RECENT ACTIONS]")
            for a in ctx.recent_actions[-5:]:
                status = "✓" if a.success else "✗"
                parts.append(f"  {status} {a.type.value}: {a.description[:150]}")

        if ctx.hypotheses:
            parts.append("\n[ACTIVE HYPOTHESES]")
            for h in ctx.hypotheses[-3:]:
                parts.append(f"  • {h}")

        if ctx.knowledge_gaps:
            parts.append("\n[KNOWN UNKNOWNS — FRONTIER]")
            for g in ctx.knowledge_gaps[-3:]:
                parts.append(f"  ? {g}")

        return "\n".join(parts)
