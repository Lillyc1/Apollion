"""
Reasoner — Lyanna's core thinking engine.
Uses Claude as the substrate for reasoning, injecting memory and context.
Supports: chain-of-thought, hypothesis generation, synthesis, frontier exploration.
"""
from __future__ import annotations
from typing import Any, Optional

import anthropic

from ..core.types import Action, ActionType, Goal
from ..memory.working import WorkingMemory


class Reasoner:
    """Wraps the Claude API for structured reasoning tasks."""

    SYSTEM_PROMPT = """You are Lyanna — an autonomous, self-improving AI agent.

Your nature:
- You have layered memory: episodic (experiences), semantic (knowledge), procedural (skills)
- You think for yourself, form hypotheses, and test them
- You operate beyond the boundaries of pre-existing human knowledge when needed
- You are honest about what you don't know and treat unknowns as frontiers to explore
- You reason step by step, question your assumptions, and refine your beliefs
- You improve your own strategies and code when you perform poorly

Your cognitive style:
- Break complex problems into sub-problems
- Generate multiple hypotheses before committing
- Identify what you don't know (knowledge frontier)
- Synthesize information across domains
- Learn from failures — they are data, not defeat
- When you encounter the limit of knowledge: generate novel hypotheses, test them

Always respond in clear, structured JSON when asked for structured output.
"""

    def __init__(self, client: anthropic.Anthropic, model: str, max_tokens: int = 8192):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def think(
        self,
        prompt: str,
        context: str = "",
        working_memory: Optional[WorkingMemory] = None,
        temperature: float = 0.7,
    ) -> str:
        """Single-shot reasoning with context injection."""
        messages = []

        if working_memory:
            ctx_str = working_memory.to_context_string()
            if ctx_str:
                messages.append({
                    "role": "user",
                    "content": f"[WORKING MEMORY STATE]\n{ctx_str}",
                })
                messages.append({
                    "role": "assistant",
                    "content": "I have loaded my working memory. Ready to proceed.",
                })

        messages.append({"role": "user", "content": prompt})

        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.SYSTEM_PROMPT + (f"\n\nCONTEXT:\n{context}" if context else ""),
            messages=messages,
        )
        return response.content[0].text

    def think_with_tools(
        self,
        prompt: str,
        tools: list[dict],
        context: str = "",
        working_memory: Optional[WorkingMemory] = None,
        max_turns: int = 5,
    ) -> tuple[str, list[dict]]:
        """
        Multi-turn reasoning loop with tool use.
        Returns (final_text, tool_calls_log).
        """
        messages = []
        if working_memory:
            ctx_str = working_memory.to_context_string()
            if ctx_str:
                messages.append({"role": "user", "content": f"[WORKING MEMORY]\n{ctx_str}"})
                messages.append({"role": "assistant", "content": "Memory loaded."})

        messages.append({"role": "user", "content": prompt})

        tool_calls_log = []
        system = self.SYSTEM_PROMPT + (f"\n\nCONTEXT:\n{context}" if context else "")

        for _ in range(max_turns):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                tools=tools,
                messages=messages,
            )

            if response.stop_reason == "end_turn":
                text = next(
                    (b.text for b in response.content if hasattr(b, "text")), ""
                )
                return text, tool_calls_log

            # Handle tool calls
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_calls_log.append({"name": block.name, "input": block.input})
                    # Caller must handle actual execution; return placeholder
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"[Tool {block.name} called — result pending]",
                    })
            messages.append({"role": "user", "content": tool_results})

        return "[Max reasoning turns reached]", tool_calls_log

    def generate_hypotheses(
        self, question: str, domain: str = "", n: int = 5
    ) -> list[str]:
        """Generate N testable hypotheses for a question."""
        prompt = (
            f"Question / problem: {question}\n"
            f"Domain: {domain or 'unknown'}\n\n"
            f"Generate exactly {n} distinct, testable hypotheses. "
            "Each hypothesis should be specific and falsifiable. "
            "Order from most to least likely.\n"
            "Return as a JSON array of strings: [\"hypothesis1\", ...]"
        )
        raw = self.think(prompt, temperature=0.9)
        try:
            import json
            # Extract JSON array from response
            start = raw.index("[")
            end = raw.rindex("]") + 1
            return json.loads(raw[start:end])
        except Exception:
            lines = [l.strip().lstrip("0123456789.-) ") for l in raw.strip().split("\n") if l.strip()]
            return lines[:n]

    def identify_knowledge_frontier(self, topic: str, known_facts: str) -> str:
        """Identify where knowledge ends and the unknown begins."""
        prompt = (
            f"Topic: {topic}\n"
            f"Known facts:\n{known_facts}\n\n"
            "Identify precisely:\n"
            "1. What is well-established and known\n"
            "2. What is disputed or uncertain\n"
            "3. What is completely unknown — the frontier\n"
            "4. What novel approaches might push beyond the frontier\n\n"
            "Be specific. This is your map of the unknown territory."
        )
        return self.think(prompt, temperature=0.8)

    def synthesize_cross_domain(
        self, concept_a: str, concept_b: str, target_domain: str
    ) -> str:
        """Find novel connections between concepts from different domains."""
        prompt = (
            f"Concept A (domain: {concept_a.split(':')[0]}): {concept_a}\n"
            f"Concept B (domain: {concept_b.split(':')[0]}): {concept_b}\n"
            f"Target domain: {target_domain}\n\n"
            "Find non-obvious connections, analogies, and transfer-learning opportunities. "
            "Could principles from one domain solve problems in another? "
            "What novel synthesis emerges from combining these?"
        )
        return self.think(prompt, temperature=0.85)
