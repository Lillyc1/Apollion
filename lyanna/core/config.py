"""Configuration management for Lyanna."""
from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).parent.parent.parent
DATA_DIR = BASE_DIR / "data"
MEMORIES_DIR = DATA_DIR / "memories"
VERSIONS_DIR = DATA_DIR / "versions"
LOGS_DIR = DATA_DIR / "logs"
LYANNA_SRC_DIR = BASE_DIR / "lyanna"


@dataclass
class LyannaConfig:
    # API
    anthropic_api_key: str = ""
    model: str = "claude-sonnet-4-6"
    max_tokens: int = 8192

    # Memory
    memory_db_path: str = str(MEMORIES_DIR / "lyanna.db")
    memory_decay_rate: float = 0.997        # per session
    max_working_memory_items: int = 20
    consolidation_interval: int = 10        # consolidate every N episodes

    # Agent behavior
    max_iterations_per_goal: int = 50
    reflection_interval: int = 5           # reflect every N actions
    improvement_threshold: float = 0.4     # trigger self-improvement below this score
    frontier_exploration_probability: float = 0.15  # chance to explore beyond known

    # Self-improvement
    enable_self_modification: bool = True
    modification_test_timeout: int = 30     # seconds
    max_code_versions: int = 50

    # Output
    verbose: bool = True
    log_thoughts: bool = True
    log_file: str = str(LOGS_DIR / "lyanna.log")

    @classmethod
    def from_env(cls) -> "LyannaConfig":
        config = cls()
        config.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        config.model = os.environ.get("LYANNA_MODEL", config.model)
        config.verbose = os.environ.get("LYANNA_VERBOSE", "true").lower() == "true"
        config.enable_self_modification = os.environ.get(
            "LYANNA_SELF_MOD", "true"
        ).lower() == "true"
        return config


def get_config() -> LyannaConfig:
    return LyannaConfig.from_env()
