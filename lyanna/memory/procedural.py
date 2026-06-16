"""
Procedural memory — Lyanna's skill library.
How-to knowledge: strategies, step-by-step processes, algorithms, heuristics.
Procedures are refined through repeated use and outcome evaluation.
"""
from __future__ import annotations
from typing import Optional

from ..core.types import Memory, MemoryType
from .store import MemoryStore


class ProceduralMemory:
    def __init__(self, store: MemoryStore):
        self.store = store

    def store_procedure(
        self,
        name: str,
        steps: list[str],
        preconditions: str = "",
        expected_outcome: str = "",
        domain: str = "general",
        success_rate: float = 0.5,
        source: str = "",
    ) -> Memory:
        """Store a procedure / strategy as a skill."""
        parts = [f"[PROCEDURE] {name}"]
        if preconditions:
            parts.append(f"When to use: {preconditions}")
        parts.append("Steps:")
        for i, step in enumerate(steps, 1):
            parts.append(f"  {i}. {step}")
        if expected_outcome:
            parts.append(f"Expected outcome: {expected_outcome}")
        parts.append(f"Domain: {domain} | Success rate: {success_rate:.0%}")

        memory = Memory(
            type=MemoryType.PROCEDURAL,
            content="\n".join(parts),
            tags=["procedure", "skill", domain, name.lower().replace(" ", "_")],
            salience=0.5 + success_rate * 0.5,
            source=source or "learned_experience",
            metadata={
                "name": name,
                "domain": domain,
                "success_rate": success_rate,
                "step_count": len(steps),
            },
        )
        return self.store.save(memory)

    def store_heuristic(
        self,
        rule: str,
        context: str = "",
        confidence: float = 0.7,
    ) -> Memory:
        """Store a rule-of-thumb heuristic."""
        content = f"[HEURISTIC]\nRule: {rule}"
        if context:
            content += f"\nApplies when: {context}"

        memory = Memory(
            type=MemoryType.PROCEDURAL,
            content=content,
            tags=["heuristic", "rule"],
            salience=confidence,
            source="pattern_recognition",
            metadata={"confidence": confidence},
        )
        return self.store.save(memory)

    def update_success_rate(self, procedure_name: str, succeeded: bool):
        """Update success rate of a procedure after use."""
        procedures = self.store.search(
            procedure_name, memory_type=MemoryType.PROCEDURAL, limit=3
        )
        for proc in procedures:
            if procedure_name.lower() in proc.content.lower():
                old_rate = proc.metadata.get("success_rate", 0.5)
                # Exponential moving average update
                new_rate = old_rate * 0.8 + (1.0 if succeeded else 0.0) * 0.2
                proc.metadata["success_rate"] = new_rate
                proc.salience = 0.5 + new_rate * 0.5
                self.store.save(proc)
                break

    def recall_for_task(self, task_description: str, limit: int = 5) -> list[Memory]:
        return self.store.search(
            task_description, memory_type=MemoryType.PROCEDURAL, limit=limit
        )

    def get_best_procedures(self, n: int = 10) -> list[Memory]:
        """Return highest-salience (most successful) procedures."""
        all_proc = self.store.get_by_type(MemoryType.PROCEDURAL)
        return sorted(all_proc, key=lambda m: m.salience, reverse=True)[:n]
