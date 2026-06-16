"""Core data types for Lyanna."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class MemoryType(str, Enum):
    EPISODIC = "episodic"       # What happened (experiences, events)
    SEMANTIC = "semantic"        # What I know (facts, concepts)
    PROCEDURAL = "procedural"   # How to do things (skills, strategies)
    META = "meta"               # Knowledge about my own knowledge


class GoalStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"
    ABANDONED = "abandoned"
    BLOCKED = "blocked"


class ActionType(str, Enum):
    THINK = "think"
    SEARCH_WEB = "search_web"
    EXECUTE_CODE = "execute_code"
    READ_FILE = "read_file"
    WRITE_FILE = "write_file"
    RECALL_MEMORY = "recall_memory"
    STORE_MEMORY = "store_memory"
    MODIFY_SELF = "modify_self"
    REFLECT = "reflect"
    SYNTHESIZE = "synthesize"
    EXPLORE_FRONTIER = "explore_frontier"


class ImprovementType(str, Enum):
    PROMPT_REFINEMENT = "prompt_refinement"
    STRATEGY_MUTATION = "strategy_mutation"
    CODE_MODIFICATION = "code_modification"
    TOOL_EXPANSION = "tool_expansion"
    MEMORY_RESTRUCTURE = "memory_restructure"


@dataclass
class Memory:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: MemoryType = MemoryType.EPISODIC
    content: str = ""
    tags: list[str] = field(default_factory=list)
    salience: float = 1.0           # 0.0–1.0, decays over time
    emotional_weight: float = 0.0   # -1.0 (negative) to +1.0 (positive)
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_accessed: datetime = field(default_factory=datetime.utcnow)
    access_count: int = 0
    source: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    linked_ids: list[str] = field(default_factory=list)  # related memory IDs
    pinned: bool = False            # pinned memories don't decay


@dataclass
class Goal:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    description: str = ""
    success_criteria: str = ""
    priority: int = 5               # 1–10
    status: GoalStatus = GoalStatus.PENDING
    parent_id: Optional[str] = None
    sub_goal_ids: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    deadline: Optional[datetime] = None
    progress: float = 0.0           # 0.0–1.0
    attempts: int = 0
    last_attempt: Optional[datetime] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Action:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: ActionType = ActionType.THINK
    description: str = ""
    input_data: Any = None
    output_data: Any = None
    success: bool = False
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_ms: int = 0
    goal_id: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Reflection:
    """Metacognitive self-analysis after an action sequence."""
    what_happened: str = ""
    what_worked: str = ""
    what_failed: str = ""
    why_it_worked_or_failed: str = ""
    learnings: list[str] = field(default_factory=list)
    improvement_ideas: list[str] = field(default_factory=list)
    novel_insights: list[str] = field(default_factory=list)
    knowledge_frontier: str = ""    # Where knowledge ends — the unknown territory
    confidence: float = 0.5         # 0.0–1.0 confidence in these reflections
    emotional_state: str = "neutral"


@dataclass
class PerformanceMetric:
    """Tracks Lyanna's performance over time."""
    goal_id: str = ""
    attempt_number: int = 0
    success: bool = False
    quality_score: float = 0.0      # 0.0–1.0
    efficiency_score: float = 0.0   # how fast/clean
    creativity_score: float = 0.0   # novel approach
    timestamp: datetime = field(default_factory=datetime.utcnow)
    notes: str = ""


@dataclass
class CodeVersion:
    """A versioned snapshot of Lyanna's own code."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    version_number: int = 0
    file_path: str = ""
    content: str = ""
    diff_summary: str = ""
    improvement_type: ImprovementType = ImprovementType.STRATEGY_MUTATION
    performance_before: float = 0.0
    performance_after: Optional[float] = None
    accepted: Optional[bool] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    rationale: str = ""
