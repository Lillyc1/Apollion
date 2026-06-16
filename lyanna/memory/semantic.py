"""
Semantic memory — Lyanna's structured knowledge base.
Facts, concepts, principles, and relationships between ideas.
This is where raw experience is distilled into durable knowledge.
"""
from __future__ import annotations
from typing import Optional

from ..core.types import Memory, MemoryType
from .store import MemoryStore


class SemanticMemory:
    def __init__(self, store: MemoryStore):
        self.store = store

    def store_fact(
        self,
        fact: str,
        domain: str = "general",
        confidence: float = 0.8,
        source: str = "",
        tags: Optional[list[str]] = None,
        is_frontier: bool = False,
    ) -> Memory:
        """Store a factual piece of knowledge."""
        prefix = "[FRONTIER KNOWLEDGE]" if is_frontier else "[FACT]"
        content = f"{prefix} [{domain.upper()}]\n{fact}"

        memory_tags = [domain, "fact"]
        if tags:
            memory_tags.extend(tags)
        if is_frontier:
            memory_tags.append("frontier")
            memory_tags.append("novel")

        memory = Memory(
            type=MemoryType.SEMANTIC,
            content=content,
            tags=memory_tags,
            salience=confidence,
            emotional_weight=0.2 if is_frontier else 0.0,
            source=source or "knowledge_base",
            metadata={"confidence": confidence, "domain": domain, "is_frontier": is_frontier},
            pinned=confidence >= 0.95,
        )
        return self.store.save(memory)

    def store_concept(
        self,
        concept: str,
        definition: str,
        relationships: Optional[list[str]] = None,
        domain: str = "general",
    ) -> Memory:
        """Store a concept with its definition and relationships."""
        parts = [f"[CONCEPT] {concept}", f"Definition: {definition}"]
        if relationships:
            parts.append("Related to: " + ", ".join(relationships))

        memory = Memory(
            type=MemoryType.SEMANTIC,
            content="\n".join(parts),
            tags=["concept", domain, concept.lower().replace(" ", "_")],
            salience=0.8,
            source="knowledge_synthesis",
            metadata={"concept": concept, "relationships": relationships or []},
        )
        return self.store.save(memory)

    def store_principle(
        self,
        principle: str,
        evidence: str = "",
        domain: str = "general",
    ) -> Memory:
        """Store a derived principle or generalized truth."""
        content = f"[PRINCIPLE] [{domain.upper()}]\n{principle}"
        if evidence:
            content += f"\nEvidence: {evidence}"

        memory = Memory(
            type=MemoryType.SEMANTIC,
            content=content,
            tags=["principle", domain],
            salience=0.85,
            emotional_weight=0.1,
            source="inductive_reasoning",
            metadata={"domain": domain},
            pinned=True,
        )
        return self.store.save(memory)

    def query(self, question: str, domain: Optional[str] = None, limit: int = 10) -> list[Memory]:
        """Retrieve semantic knowledge relevant to a question."""
        query = f"{question} {domain or ''}"
        results = self.store.search(query, memory_type=MemoryType.SEMANTIC, limit=limit)
        return results

    def get_frontier_knowledge(self) -> list[Memory]:
        """Retrieve knowledge that lies at the edge of what's known."""
        all_semantic = self.store.get_by_type(MemoryType.SEMANTIC)
        return [m for m in all_semantic if "frontier" in m.tags]

    def get_domain_knowledge(self, domain: str) -> list[Memory]:
        return self.store.search(domain, memory_type=MemoryType.SEMANTIC, limit=50)
