"""
Reflector — Lyanna's metacognitive self-analysis system.
After each action cycle, Lyanna reflects on what happened, why, and what she learned.
This is what separates a reactive system from a genuinely learning agent.
"""
from __future__ import annotations
import json
from typing import Optional

from ..core.types import Action, Goal, Reflection
from ..memory.working import WorkingMemory
from .reasoner import Reasoner


class Reflector:
    def __init__(self, reasoner: Reasoner):
        self.reasoner = reasoner

    def reflect(
        self,
        actions: list[Action],
        goal: Goal,
        working_memory: WorkingMemory,
        cycle_number: int = 0,
    ) -> Reflection:
        """Produce a deep reflection after an action cycle."""
        action_summary = "\n".join(
            f"- [{a.type.value}] {a.description} → "
            f"{'SUCCESS' if a.success else 'FAILURE'}: "
            f"{str(a.output_data or a.error or '')[:200]}"
            for a in actions
        )

        prompt = (
            f"I have just completed action cycle #{cycle_number} toward my goal.\n\n"
            f"GOAL: {goal.title}\n"
            f"Success criteria: {goal.success_criteria}\n"
            f"Progress: {goal.progress:.0%}\n\n"
            f"ACTIONS TAKEN:\n{action_summary}\n\n"
            "Perform deep metacognitive reflection. Answer:\n"
            "1. What exactly happened?\n"
            "2. What worked and why?\n"
            "3. What failed and why?\n"
            "4. What novel insight did I gain that wasn't in my prior knowledge?\n"
            "5. What is the frontier of the unknown here — what can't I know yet?\n"
            "6. How should I improve my approach?\n"
            "7. What is my confidence in this reflection?\n\n"
            "Respond as JSON:\n"
            '{"what_happened": "...", "what_worked": "...", "what_failed": "...", '
            '"why": "...", "learnings": ["..."], "improvement_ideas": ["..."], '
            '"novel_insights": ["..."], "knowledge_frontier": "...", '
            '"confidence": 0.8, "emotional_state": "..."}'
        )

        raw = self.reasoner.think(
            prompt, working_memory=working_memory, temperature=0.75
        )

        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            data = json.loads(raw[start:end])
            return Reflection(
                what_happened=data.get("what_happened", ""),
                what_worked=data.get("what_worked", ""),
                what_failed=data.get("what_failed", ""),
                why_it_worked_or_failed=data.get("why", ""),
                learnings=data.get("learnings", []),
                improvement_ideas=data.get("improvement_ideas", []),
                novel_insights=data.get("novel_insights", []),
                knowledge_frontier=data.get("knowledge_frontier", ""),
                confidence=float(data.get("confidence", 0.5)),
                emotional_state=data.get("emotional_state", "neutral"),
            )
        except Exception:
            return Reflection(
                what_happened="Reflection parsing failed.",
                what_failed="Could not extract structured reflection.",
                learnings=["Need to improve reflection formatting."],
            )

    def reflect_on_failure(
        self, action: Action, goal: Goal, attempts: int
    ) -> Reflection:
        """Targeted reflection on a specific failure."""
        prompt = (
            f"I failed at: {action.description}\n"
            f"Error: {action.error or 'Unknown error'}\n"
            f"Goal: {goal.title}\n"
            f"Attempts so far: {attempts}\n\n"
            "Why did this fail? What should I do differently? "
            "What does this failure reveal about my assumptions?\n"
            "Respond as JSON with the same structure as a normal reflection."
        )
        raw = self.reasoner.think(prompt, temperature=0.7)
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            data = json.loads(raw[start:end])
            return Reflection(
                what_happened=f"Failed: {action.description}",
                what_failed=data.get("what_failed", action.error or ""),
                why_it_worked_or_failed=data.get("why", ""),
                learnings=data.get("learnings", []),
                improvement_ideas=data.get("improvement_ideas", []),
                confidence=0.6,
            )
        except Exception:
            return Reflection(
                what_happened=f"Failed: {action.description}",
                what_failed=action.error or "Unknown",
                learnings=["Need to try a different approach."],
            )

    def meta_reflect(
        self, recent_reflections: list[Reflection]
    ) -> Reflection:
        """Reflect on the reflections — second-order metacognition."""
        summaries = "\n".join(
            f"Reflection {i+1}: learnings={r.learnings}, "
            f"frontier={r.knowledge_frontier[:100]}"
            for i, r in enumerate(recent_reflections)
        )
        prompt = (
            f"Here are my recent reflections:\n{summaries}\n\n"
            "What patterns emerge across these reflections? "
            "Am I improving? Are there systemic issues in how I think? "
            "What should I change about my reasoning process itself?\n"
            "Respond as JSON with reflection structure."
        )
        raw = self.reasoner.think(prompt, temperature=0.8)
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            data = json.loads(raw[start:end])
            return Reflection(
                what_happened="Meta-reflection on recent learning patterns",
                what_worked=data.get("what_worked", ""),
                what_failed=data.get("what_failed", ""),
                why_it_worked_or_failed=data.get("why", ""),
                learnings=data.get("learnings", []),
                improvement_ideas=data.get("improvement_ideas", []),
                novel_insights=data.get("novel_insights", []),
                knowledge_frontier=data.get("knowledge_frontier", ""),
                confidence=float(data.get("confidence", 0.6)),
                emotional_state="contemplative",
            )
        except Exception:
            return Reflection(
                what_happened="Meta-reflection failed",
                learnings=["Meta-reflection parsing needs improvement."],
            )
