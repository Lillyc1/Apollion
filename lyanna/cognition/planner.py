"""
Planner — Decomposes goals into executable action sequences.
Uses chain-of-thought planning and retrieves relevant procedures from memory.
Can replan dynamically when context changes.
"""
from __future__ import annotations
import json
from typing import Optional

from ..core.types import Action, ActionType, Goal
from ..memory.procedural import ProceduralMemory
from ..memory.working import WorkingMemory
from .reasoner import Reasoner


class Planner:
    def __init__(self, reasoner: Reasoner, procedural_memory: ProceduralMemory):
        self.reasoner = reasoner
        self.procedural = procedural_memory

    def plan_next_action(
        self, goal: Goal, working_memory: WorkingMemory
    ) -> Action:
        """Decide the single best next action to advance the goal."""
        relevant_procedures = self.procedural.recall_for_task(
            f"{goal.title} {goal.description}", limit=3
        )

        proc_context = ""
        if relevant_procedures:
            proc_context = "\n[KNOWN PROCEDURES]\n" + "\n".join(
                f"- {p.content[:200]}" for p in relevant_procedures
            )

        available_actions = "\n".join([
            "- think: reason through the problem",
            "- search_web: search the internet for information",
            "- execute_code: run Python code to test/compute",
            "- read_file: read a file",
            "- write_file: write or create a file",
            "- recall_memory: search memory for relevant experiences",
            "- modify_self: propose and apply a self-improvement",
            "- reflect: perform deep self-reflection",
            "- synthesize: combine information into insight",
            "- explore_frontier: push beyond known knowledge into novel territory",
        ])

        prompt = (
            f"GOAL: {goal.title}\n"
            f"Description: {goal.description}\n"
            f"Success criteria: {goal.success_criteria}\n"
            f"Current progress: {goal.progress:.0%}\n"
            f"Attempts so far: {goal.attempts}\n"
            f"{proc_context}\n\n"
            f"AVAILABLE ACTIONS:\n{available_actions}\n\n"
            "What is the single best next action? Respond with JSON:\n"
            '{"action_type": "<type>", "description": "<what to do>", '
            '"input": "<specific input or query>", "rationale": "<why this action>"}'
        )

        raw = self.reasoner.think(prompt, working_memory=working_memory, temperature=0.6)

        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            data = json.loads(raw[start:end])
            action_type = ActionType(data.get("action_type", "think"))
            return Action(
                type=action_type,
                description=data.get("description", ""),
                input_data=data.get("input", ""),
                goal_id=goal.id,
                metadata={"rationale": data.get("rationale", "")},
            )
        except Exception:
            return Action(
                type=ActionType.THINK,
                description="Reason through the current situation",
                input_data=f"How do I advance this goal: {goal.title}?",
                goal_id=goal.id,
            )

    def decompose_goal(self, goal: Goal) -> list[tuple[str, str, str]]:
        """Break a goal into (title, description, success_criteria) sub-goals."""
        prompt = (
            f"Decompose this goal into 3-6 concrete sub-goals:\n"
            f"GOAL: {goal.title}\n"
            f"Description: {goal.description}\n"
            f"Success criteria: {goal.success_criteria}\n\n"
            "Return JSON array: ["
            '{"title": "...", "description": "...", "success_criteria": "..."}, ...]'
        )
        raw = self.reasoner.think(prompt, temperature=0.5)
        try:
            start = raw.index("[")
            end = raw.rindex("]") + 1
            items = json.loads(raw[start:end])
            return [
                (i.get("title", ""), i.get("description", ""), i.get("success_criteria", ""))
                for i in items
            ]
        except Exception:
            return [(f"Approach {goal.title}", goal.description, goal.success_criteria)]

    def assess_progress(
        self, goal: Goal, working_memory: WorkingMemory
    ) -> float:
        """Estimate progress toward the goal (0.0–1.0)."""
        prompt = (
            f"GOAL: {goal.title}\n"
            f"Success criteria: {goal.success_criteria}\n"
            f"Previous progress: {goal.progress:.0%}\n\n"
            "Based on the working memory context, what is the current progress? "
            "Respond with a single JSON: "
            '{"progress": 0.0, "reasoning": "..."}'
        )
        raw = self.reasoner.think(prompt, working_memory=working_memory, temperature=0.3)
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            data = json.loads(raw[start:end])
            return float(data.get("progress", goal.progress))
        except Exception:
            return goal.progress
