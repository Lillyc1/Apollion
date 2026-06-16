"""
Strategy evolver — Evolves Lyanna's problem-solving strategies over time.
Inspired by evolutionary algorithms: mutation, selection, and inheritance.
Strategies are stored in procedural memory and refined through use.
"""
from __future__ import annotations
import json
import random
from typing import Optional

from ..core.types import Goal, Reflection
from ..memory.procedural import ProceduralMemory
from ..memory.semantic import SemanticMemory
from ..cognition.reasoner import Reasoner


class StrategyEvolver:
    def __init__(
        self,
        reasoner: Reasoner,
        procedural_memory: ProceduralMemory,
        semantic_memory: SemanticMemory,
    ):
        self.reasoner = reasoner
        self.procedural = procedural_memory
        self.semantic = semantic_memory

    def evolve_from_reflection(
        self, reflection: Reflection, goal: Goal
    ):
        """Extract and store new/improved strategies from a reflection."""
        if not reflection.improvement_ideas and not reflection.learnings:
            return

        prompt = (
            f"Based on this reflection, extract concrete reusable strategies:\n\n"
            f"Goal domain: {goal.title}\n"
            f"What worked: {reflection.what_worked}\n"
            f"What failed: {reflection.what_failed}\n"
            f"Why: {reflection.why_it_worked_or_failed}\n"
            f"Improvement ideas: {reflection.improvement_ideas}\n\n"
            "Extract 1-3 generalizable strategies as JSON:\n"
            '[{"name": "...", "steps": ["step1", ...], "preconditions": "...", '
            '"expected_outcome": "...", "domain": "...", "success_rate": 0.7}]'
        )

        raw = self.reasoner.think(prompt, temperature=0.6)
        try:
            start = raw.index("[")
            end = raw.rindex("]") + 1
            strategies = json.loads(raw[start:end])
            for s in strategies:
                self.procedural.store_procedure(
                    name=s.get("name", "unnamed_strategy"),
                    steps=s.get("steps", []),
                    preconditions=s.get("preconditions", ""),
                    expected_outcome=s.get("expected_outcome", ""),
                    domain=s.get("domain", "general"),
                    success_rate=float(s.get("success_rate", 0.5)),
                    source="strategy_evolution",
                )
        except Exception:
            pass

        # Also store novel insights as semantic memories
        for insight in reflection.novel_insights:
            if len(insight) > 20:
                self.semantic.store_fact(
                    fact=insight,
                    domain="discovered",
                    confidence=reflection.confidence,
                    source="self_reflection",
                    is_frontier=bool(reflection.knowledge_frontier),
                )

    def mutate_strategy(self, strategy_name: str) -> bool:
        """Propose a mutation of an existing strategy."""
        procedures = self.procedural.recall_for_task(strategy_name, limit=3)
        if not procedures:
            return False

        best = procedures[0]
        prompt = (
            f"Current strategy:\n{best.content[:500]}\n\n"
            "Propose a mutation that could improve this strategy. "
            "A mutation can: add a step, remove a step, reorder steps, "
            "change a precondition, or combine with another approach.\n"
            "Respond as JSON with strategy structure: "
            '{"name": "...", "steps": [...], "preconditions": "...", '
            '"expected_outcome": "...", "domain": "...", "success_rate": 0.6}'
        )
        raw = self.reasoner.think(prompt, temperature=0.8)
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            s = json.loads(raw[start:end])
            self.procedural.store_procedure(
                name=s.get("name", f"{strategy_name}_v2"),
                steps=s.get("steps", []),
                preconditions=s.get("preconditions", ""),
                expected_outcome=s.get("expected_outcome", ""),
                domain=s.get("domain", "general"),
                success_rate=float(s.get("success_rate", 0.5)),
                source="strategy_mutation",
            )
            return True
        except Exception:
            return False

    def cross_pollinate(self, domain_a: str, domain_b: str, target_domain: str):
        """Combine strategies from two domains to create novel strategies."""
        procs_a = self.procedural.recall_for_task(domain_a, limit=2)
        procs_b = self.procedural.recall_for_task(domain_b, limit=2)
        if not procs_a or not procs_b:
            return

        synthesis = self.reasoner.synthesize_cross_domain(
            f"{domain_a}: {procs_a[0].content[:200]}",
            f"{domain_b}: {procs_b[0].content[:200]}",
            target_domain,
        )

        # Store the synthesis as a semantic fact and try to extract a procedure
        self.semantic.store_fact(
            fact=synthesis[:1000],
            domain=target_domain,
            confidence=0.6,
            source="cross_domain_synthesis",
            tags=["synthesis", domain_a, domain_b],
        )

    def explore_frontier(self, goal: Goal, known_facts: list[str]) -> list[str]:
        """Generate novel hypotheses at the frontier of knowledge."""
        known_str = "\n".join(f"- {f}" for f in known_facts[:10])
        return self.reasoner.generate_hypotheses(
            question=f"Goal: {goal.title}\n{goal.description}",
            domain="frontier_exploration",
            n=5,
        )
