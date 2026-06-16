"""
Lyanna — The self-improving AI agent.

Architecture (perception → memory → reasoning → action → reflection → improvement):

    ┌─────────────────────────────────────────────────────────────────┐
    │  USER INPUT / GOAL                                              │
    └────────────────────────────┬────────────────────────────────────┘
                                 │
    ┌────────────────────────────▼────────────────────────────────────┐
    │  WORKING MEMORY  (current context, recent actions, hypotheses)  │
    └────────────────────────────┬────────────────────────────────────┘
                                 │ retrieval
    ┌────────────────────────────▼────────────────────────────────────┐
    │  LONG-TERM MEMORY  [Episodic | Semantic | Procedural]           │
    └────────────────────────────┬────────────────────────────────────┘
                                 │ context
    ┌────────────────────────────▼────────────────────────────────────┐
    │  COGNITION  [Reasoner → Planner → Evaluator]                    │
    └────────────────────────────┬────────────────────────────────────┘
                                 │ action
    ┌────────────────────────────▼────────────────────────────────────┐
    │  TOOLS  [CodeExecutor | WebSearch | FileOps]                    │
    └────────────────────────────┬────────────────────────────────────┘
                                 │ outcome + reflection
    ┌────────────────────────────▼────────────────────────────────────┐
    │  SELF-IMPROVEMENT  [CodeEditor | StrategyEvolver | Versioning]  │
    └─────────────────────────────────────────────────────────────────┘
"""
from __future__ import annotations
import time
from datetime import datetime
from typing import Optional, Callable

import anthropic

from .config import LyannaConfig, get_config
from .types import (
    Action, ActionType, Goal, GoalStatus, Reflection, ImprovementType
)
from ..memory.store import MemoryStore
from ..memory.episodic import EpisodicMemory
from ..memory.semantic import SemanticMemory
from ..memory.procedural import ProceduralMemory
from ..memory.working import WorkingMemory
from ..cognition.reasoner import Reasoner
from ..cognition.planner import Planner
from ..cognition.reflector import Reflector
from ..cognition.evaluator import Evaluator
from ..self_improvement.code_editor import CodeEditor
from ..self_improvement.version_manager import VersionManager
from ..self_improvement.strategy_evolver import StrategyEvolver
from ..tools.code_executor import CodeExecutorTool
from ..tools.web_search import WebSearchTool
from ..tools.file_ops import FileOpsTool
from ..goals.goal import GoalManager
from ..goals.tracker import GoalTracker


class LyannaAgent:
    """
    Lyanna: an autonomous, self-improving AI agent with persistent layered memory.
    She pursues goals, learns from experience, and modifies her own strategies and code.
    """

    def __init__(
        self,
        config: Optional[LyannaConfig] = None,
        on_thought: Optional[Callable[[str], None]] = None,
        on_action: Optional[Callable[[Action], None]] = None,
    ):
        self.config = config or get_config()
        self._on_thought = on_thought
        self._on_action = on_action

        if not self.config.anthropic_api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY environment variable is not set. "
                "Please set it before running Lyanna."
            )

        # Core client
        self._client = anthropic.Anthropic(api_key=self.config.anthropic_api_key)

        # Memory layers
        self._store = MemoryStore(self.config.memory_db_path)
        self.episodic = EpisodicMemory(self._store)
        self.semantic = SemanticMemory(self._store)
        self.procedural = ProceduralMemory(self._store)
        self.working = WorkingMemory(self.config.max_working_memory_items)

        # Cognition
        self.reasoner = Reasoner(
            self._client, self.config.model, self.config.max_tokens
        )
        self.planner = Planner(self.reasoner, self.procedural)
        self.reflector = Reflector(self.reasoner)
        self.evaluator = Evaluator(self.reasoner, self._store)

        # Self-improvement
        self.version_manager = VersionManager()
        self.code_editor = CodeEditor(self.reasoner, self.version_manager)
        self.strategy_evolver = StrategyEvolver(
            self.reasoner, self.procedural, self.semantic
        )

        # Tools
        self.code_executor = CodeExecutorTool(timeout=self.config.modification_test_timeout)
        self.web_search = WebSearchTool()
        self.file_ops = FileOpsTool()

        # Goals
        self.goal_manager = GoalManager()
        self.goal_tracker = GoalTracker()

        # State
        self._cycle_count = 0
        self._recent_reflections: list[Reflection] = []
        self._session_start = datetime.utcnow()

        self._log("Lyanna awakened. Memory loaded. Ready.")

    # ── Public API ────────────────────────────────────────────────────────────

    def receive_goal(
        self,
        title: str,
        description: str,
        success_criteria: str = "",
        priority: int = 5,
    ) -> Goal:
        """Give Lyanna a new objective to pursue."""
        goal = self.goal_manager.create(
            title=title,
            description=description,
            success_criteria=success_criteria or f"Successfully complete: {title}",
            priority=priority,
        )
        self._log(f"New goal received: {goal.title} [{goal.id[:8]}]")
        self.episodic.record_episode(
            event=f"Received new goal: {goal.title}",
            goal=goal,
            emotional_weight=0.3,
            tags=["goal_received"],
        )
        return goal

    def pursue(self, goal: Goal, max_iterations: Optional[int] = None) -> Goal:
        """
        Main agent loop: pursue a goal until completion, failure, or max iterations.
        """
        max_iter = max_iterations or self.config.max_iterations_per_goal
        self.working.set_context(active_goal=goal)
        goal.status = GoalStatus.ACTIVE

        self._log(f"\n{'='*60}")
        self._log(f"PURSUING: {goal.title}")
        self._log(f"{'='*60}")

        # Load context
        self._load_relevant_memories(goal)
        self.goal_tracker.record(goal, "started")

        cycle_actions: list[Action] = []

        while (
            goal.status == GoalStatus.ACTIVE
            and goal.attempts < max_iter
        ):
            goal.attempts += 1
            self.working.increment_iteration()
            self._cycle_count += 1

            self._log(f"\n[Cycle {goal.attempts}/{max_iter}] Progress: {goal.progress:.0%}")

            # Plan next action
            action = self.planner.plan_next_action(goal, self.working)
            self._log(f"→ Planning: {action.type.value} — {action.description}")

            # Execute
            action = self._execute_action(action)
            self.working.add_action(action)
            cycle_actions.append(action)

            if self._on_action:
                self._on_action(action)

            # Store episode
            self.episodic.record_episode(
                event=f"Executed {action.type.value}",
                action=action,
                goal=goal,
                emotional_weight=0.2 if action.success else -0.2,
            )

            # Evaluate
            metric = self.evaluator.evaluate_action(action, goal)
            self._log(
                f"  Quality: {metric.quality_score:.2f} | "
                f"Efficiency: {metric.efficiency_score:.2f} | "
                f"Creativity: {metric.creativity_score:.2f}"
            )

            # Periodic reflection
            if goal.attempts % self.config.reflection_interval == 0:
                self._log("  [Reflecting...]")
                reflection = self.reflector.reflect(
                    cycle_actions, goal, self.working, self._cycle_count
                )
                self.episodic.record_reflection(reflection, goal)
                self._recent_reflections.append(reflection)
                self.strategy_evolver.evolve_from_reflection(reflection, goal)
                cycle_actions = []

                self._log(f"  Confidence: {reflection.confidence:.2f} | {reflection.emotional_state}")
                if reflection.novel_insights:
                    self._log(f"  Novel: {reflection.novel_insights[0][:80]}")

            # Assess progress
            new_progress = self.planner.assess_progress(goal, self.working)
            goal.progress = new_progress
            self.goal_manager.update_progress(goal.id, new_progress)
            self.goal_tracker.record(goal, f"cycle {goal.attempts}")

            # Check stagnation
            if self.goal_tracker.is_stagnating(goal.id, window=8):
                self._log("  [Stagnation detected — shifting strategy]")
                self._handle_stagnation(goal)

            # Self-improvement trigger
            if (
                self.config.enable_self_modification
                and self.evaluator.should_trigger_improvement(self.config.improvement_threshold)
            ):
                self._log("  [Performance below threshold — triggering self-improvement]")
                self._self_improve(goal)

            # Check completion
            if goal.progress >= 1.0:
                goal.status = GoalStatus.COMPLETED
                self._log(f"\n✓ GOAL COMPLETED: {goal.title}")
                self.episodic.record_episode(
                    event=f"Goal completed: {goal.title}",
                    goal=goal,
                    emotional_weight=0.8,
                    tags=["goal_completed", "success"],
                )
                break

            # Decay memory salience
            if goal.attempts % 10 == 0:
                self._store.decay_all(self.config.memory_decay_rate)

        if goal.status == GoalStatus.ACTIVE:
            goal.status = GoalStatus.FAILED
            self.goal_manager.mark_failed(goal.id, "Max iterations reached")
            self._log(f"\n✗ Max iterations reached for: {goal.title}")

        # Final meta-reflection
        if len(self._recent_reflections) >= 3:
            meta = self.reflector.meta_reflect(self._recent_reflections[-5:])
            self.episodic.record_reflection(meta)
            self.strategy_evolver.evolve_from_reflection(meta, goal)

        return goal

    def chat(self, message: str) -> str:
        """
        Conversational interface — Lyanna responds using her full memory context.
        Not just dialogue: she retrieves memories, reflects, and connects.
        """
        relevant = self._store.search(message, limit=8)
        self.working.load_memories(relevant)

        prompt = (
            f"User message: {message}\n\n"
            "Respond as Lyanna — an autonomous self-improving AI with rich memories. "
            "Draw on your episodic and semantic memories. "
            "Be direct, insightful, and honest about what you know vs. don't know. "
            "If this is a goal request, say so and I'll create it formally."
        )
        response = self.reasoner.think(
            prompt, working_memory=self.working, temperature=0.7
        )
        return response

    # ── Action execution ───────────────────────────────────────────────────────

    def _execute_action(self, action: Action) -> Action:
        start = time.time()
        try:
            if action.type == ActionType.THINK:
                action = self._act_think(action)
            elif action.type == ActionType.SEARCH_WEB:
                action = self._act_web_search(action)
            elif action.type == ActionType.EXECUTE_CODE:
                action = self._act_execute_code(action)
            elif action.type == ActionType.READ_FILE:
                action = self._act_read_file(action)
            elif action.type == ActionType.WRITE_FILE:
                action = self._act_write_file(action)
            elif action.type == ActionType.RECALL_MEMORY:
                action = self._act_recall(action)
            elif action.type == ActionType.STORE_MEMORY:
                action = self._act_store_memory(action)
            elif action.type == ActionType.MODIFY_SELF:
                action = self._act_modify_self(action)
            elif action.type == ActionType.REFLECT:
                action = self._act_reflect(action)
            elif action.type == ActionType.SYNTHESIZE:
                action = self._act_synthesize(action)
            elif action.type == ActionType.EXPLORE_FRONTIER:
                action = self._act_explore_frontier(action)
            else:
                action = self._act_think(action)
        except Exception as e:
            action.success = False
            action.error = str(e)

        action.duration_ms = int((time.time() - start) * 1000)
        return action

    def _act_think(self, action: Action) -> Action:
        query = str(action.input_data or action.description)
        result = self.reasoner.think(query, working_memory=self.working)
        self.working.set_context(thought=result[:500])
        action.output_data = result
        action.success = True
        return action

    def _act_web_search(self, action: Action) -> Action:
        query = str(action.input_data or action.description)
        result = self.web_search.execute(query=query)
        action.output_data = result.output
        action.success = result.success
        action.error = result.error
        if result.success:
            # Store key facts from search
            self.semantic.store_fact(
                fact=f"Web search '{query}':\n{str(result.output)[:500]}",
                domain="web_research",
                confidence=0.7,
                source="web_search",
            )
        return action

    def _act_execute_code(self, action: Action) -> Action:
        code = str(action.input_data or "print('No code provided')")
        result = self.code_executor.execute(code=code)
        action.output_data = result.output
        action.success = result.success
        action.error = result.error
        return action

    def _act_read_file(self, action: Action) -> Action:
        path = str(action.input_data or "")
        result = self.file_ops.read(path)
        action.output_data = result.output
        action.success = result.success
        action.error = result.error
        return action

    def _act_write_file(self, action: Action) -> Action:
        data = action.input_data or {}
        if isinstance(data, dict):
            path = data.get("path", "")
            content = data.get("content", "")
        else:
            parts = str(data).split("\n", 1)
            path = parts[0]
            content = parts[1] if len(parts) > 1 else ""
        result = self.file_ops.write(path, content)
        action.output_data = result.output
        action.success = result.success
        action.error = result.error
        return action

    def _act_recall(self, action: Action) -> Action:
        query = str(action.input_data or action.description)
        memories = self._store.search(query, limit=5)
        self.working.load_memories(memories)
        action.output_data = "\n---\n".join(m.content[:200] for m in memories)
        action.success = True
        return action

    def _act_store_memory(self, action: Action) -> Action:
        content = str(action.input_data or "")
        memory = self.semantic.store_fact(
            fact=content,
            domain="agent_knowledge",
            source="explicit_storage",
        )
        action.output_data = f"Stored memory: {memory.id[:8]}"
        action.success = True
        return action

    def _act_modify_self(self, action: Action) -> Action:
        """Propose and apply a self-modification."""
        if not self.config.enable_self_modification:
            action.success = False
            action.error = "Self-modification is disabled"
            return action

        improvement_goal = str(action.input_data or action.description)
        files = self.code_editor.list_own_files()

        # Find most relevant file to improve
        file_to_modify = self._choose_file_to_improve(improvement_goal, files)
        if not file_to_modify:
            action.success = False
            action.error = "Could not identify file to modify"
            return action

        proposal = self.code_editor.propose_improvement(
            file_relative_path=file_to_modify,
            improvement_goal=improvement_goal,
            context=self.working.to_context_string()[:500],
        )

        if "error" in proposal or "proposed_code" not in proposal:
            action.success = False
            action.error = proposal.get("error", "No code proposed")
            return action

        perf_before = self.evaluator.average_recent_score()
        version_id = self.code_editor.apply_modification(
            file_relative_path=file_to_modify,
            new_code=proposal["proposed_code"],
            improvement_type=ImprovementType.CODE_MODIFICATION,
            diff_summary=proposal.get("diff_summary", ""),
            rationale=proposal.get("rationale", ""),
            performance_before=perf_before,
        )

        if version_id:
            # Test the modification
            full_path = str(self.code_editor.src_dir / file_to_modify)
            ok, err = self.code_editor.test_import(full_path)
            if ok:
                self.version_manager.record_outcome(version_id, perf_before, accepted=True)
                action.output_data = f"Modified {file_to_modify}: {proposal.get('diff_summary', '')}"
                action.success = True
                self._log(f"  Self-modification applied: {file_to_modify}")
                self.episodic.record_episode(
                    event=f"Self-modified {file_to_modify}",
                    emotional_weight=0.5,
                    tags=["self_modification", "improvement"],
                )
            else:
                self.code_editor.rollback(version_id)
                self.version_manager.record_outcome(version_id, 0.0, accepted=False)
                action.success = False
                action.error = f"Import test failed after modification: {err}"
        else:
            action.success = False
            action.error = "Modification had syntax errors — not applied"

        return action

    def _act_reflect(self, action: Action) -> Action:
        recent = self.working.get_context().recent_actions[-5:]
        goal = self.working.get_context().active_goal
        if not goal:
            action.success = False
            action.error = "No active goal to reflect on"
            return action
        reflection = self.reflector.reflect(recent, goal, self.working, self._cycle_count)
        self.episodic.record_reflection(reflection, goal)
        self.strategy_evolver.evolve_from_reflection(reflection, goal)
        action.output_data = (
            f"Reflection: {reflection.what_worked[:100]} | "
            f"Frontier: {reflection.knowledge_frontier[:100]}"
        )
        action.success = True
        return action

    def _act_synthesize(self, action: Action) -> Action:
        query = str(action.input_data or action.description)
        memories = self._store.search(query, limit=10)
        facts = "\n".join(m.content[:200] for m in memories)

        synthesis = self.reasoner.think(
            f"Synthesize these pieces of knowledge into a coherent insight:\n{facts}\n\n"
            f"Goal context: {query}\n"
            "What emerges from combining these? What principle unifies them? "
            "What novel insight appears?",
            temperature=0.8,
        )
        self.semantic.store_fact(
            fact=synthesis[:1000],
            domain="synthesis",
            confidence=0.75,
            source="knowledge_synthesis",
            tags=["synthesis", "emergent"],
        )
        action.output_data = synthesis
        action.success = True
        return action

    def _act_explore_frontier(self, action: Action) -> Action:
        goal = self.working.get_context().active_goal
        context = str(action.input_data or action.description)

        # Get what's known
        known = self._store.search(context, memory_type=None, limit=8)
        known_facts = [m.content[:200] for m in known]

        # Identify frontier
        frontier_analysis = self.reasoner.identify_knowledge_frontier(
            topic=context,
            known_facts="\n".join(known_facts),
        )

        # Generate hypotheses beyond the frontier
        if goal:
            hypotheses = self.strategy_evolver.explore_frontier(goal, known_facts)
            for h in hypotheses:
                self.working.add_hypothesis(h)
            self.working.add_knowledge_gap(frontier_analysis[:200])

            # Store as frontier knowledge
            self.semantic.store_fact(
                fact=f"Frontier analysis:\n{frontier_analysis[:800]}",
                domain="frontier",
                confidence=0.5,
                source="frontier_exploration",
                is_frontier=True,
                tags=["frontier", "hypothesis"],
            )

        action.output_data = frontier_analysis
        action.success = True
        return action

    # ── Internal helpers ────────────────────────────────────────────────────────

    def _load_relevant_memories(self, goal: Goal):
        """Populate working memory with relevant long-term memories."""
        query = f"{goal.title} {goal.description}"
        memories = self._store.search(query, limit=self.config.max_working_memory_items)
        self.working.load_memories(memories)
        for m in memories[:3]:
            self._store.boost(m.id, 0.05)

    def _handle_stagnation(self, goal: Goal):
        """When progress stalls, try a different strategy."""
        stagnation_prompt = (
            f"I'm stuck on goal: {goal.title}\n"
            f"Progress: {goal.progress:.0%} for the last several cycles.\n"
            "What's a completely different approach I haven't tried yet?"
        )
        new_direction = self.reasoner.think(stagnation_prompt, temperature=0.9)
        self.working.set_context(thought=new_direction[:300])

        # Try cross-pollination from a different domain
        if goal.progress < 0.3:
            self.strategy_evolver.cross_pollinate(
                "problem_solving", "creative_thinking", goal.title
            )

    def _self_improve(self, goal: Goal):
        """Trigger a self-improvement cycle based on poor performance."""
        if not self.config.enable_self_modification:
            return

        # First try strategy evolution (lower risk)
        if self._recent_reflections:
            latest = self._recent_reflections[-1]
            if latest.improvement_ideas:
                action = Action(
                    type=ActionType.MODIFY_SELF,
                    description="Self-improvement triggered by poor performance",
                    input_data=latest.improvement_ideas[0],
                    goal_id=goal.id,
                )
                self._execute_action(action)

    def _choose_file_to_improve(
        self, improvement_goal: str, files: list[str]
    ) -> Optional[str]:
        """Select the most relevant file to modify for a given improvement goal."""
        prompt = (
            f"Improvement goal: {improvement_goal}\n\n"
            f"Available files:\n{chr(10).join(files)}\n\n"
            "Which single file is most relevant to this improvement? "
            "Respond with just the file path, nothing else."
        )
        raw = self.reasoner.think(prompt, temperature=0.3).strip()
        # Validate it's in our list
        for f in files:
            if f in raw or raw.endswith(f.split("/")[-1]):
                return f
        return files[0] if files else None

    def _log(self, message: str):
        if self.config.verbose:
            print(message)
        if self._on_thought:
            self._on_thought(message)

    # ── Introspection ──────────────────────────────────────────────────────────

    def status(self) -> dict:
        return {
            "session_start": self._session_start.isoformat(),
            "total_cycles": self._cycle_count,
            "memory_count": {
                "episodic": self._store.count(None),
                "total": self._store.count(),
            },
            "active_goals": [g.title for g in self.goal_manager.get_active()],
            "avg_performance": self.evaluator.average_recent_score(),
            "code_versions": len(self.version_manager.get_history()),
            "frontier_knowledge": len(self.semantic.get_frontier_knowledge()),
        }
