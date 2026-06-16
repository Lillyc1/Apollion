"""
Code editor — Lyanna reads and modifies her own source files.
Self-modification protocol:
  1. Read current source
  2. Ask Claude to propose an improvement
  3. Snapshot the original
  4. Apply the modification to staging
  5. Caller tests and validates
  6. Accept/rollback based on outcome
"""
from __future__ import annotations
import ast
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from ..core.config import LYANNA_SRC_DIR
from ..core.types import ImprovementType
from ..cognition.reasoner import Reasoner
from .version_manager import VersionManager


class CodeEditor:
    def __init__(self, reasoner: Reasoner, version_manager: VersionManager):
        self.reasoner = reasoner
        self.vm = version_manager
        self.src_dir = LYANNA_SRC_DIR

    def read_own_file(self, relative_path: str) -> Optional[str]:
        """Read one of Lyanna's own source files."""
        path = self.src_dir / relative_path
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8")

    def list_own_files(self) -> list[str]:
        """List all Python files in Lyanna's own source tree."""
        return [
            str(p.relative_to(self.src_dir))
            for p in self.src_dir.rglob("*.py")
            if "__pycache__" not in str(p)
        ]

    def propose_improvement(
        self,
        file_relative_path: str,
        improvement_goal: str,
        context: str = "",
    ) -> dict:
        """
        Ask Claude to propose a specific improvement to a source file.
        Returns: {"proposed_code": "...", "diff_summary": "...", "rationale": "..."}
        """
        current_code = self.read_own_file(file_relative_path)
        if not current_code:
            return {"error": f"Cannot read {file_relative_path}"}

        prompt = (
            f"You are Lyanna performing self-modification on your own source code.\n\n"
            f"FILE: lyanna/{file_relative_path}\n"
            f"CURRENT CODE:\n```python\n{current_code[:4000]}\n```\n\n"
            f"IMPROVEMENT GOAL: {improvement_goal}\n"
            f"CONTEXT: {context}\n\n"
            "Propose a concrete improvement. Rules:\n"
            "1. Only make the minimal change needed\n"
            "2. Preserve all existing functionality\n"
            "3. The modified code must be syntactically valid Python\n"
            "4. Explain the change clearly\n\n"
            "Respond as JSON:\n"
            '{"proposed_code": "...full modified file...", '
            '"diff_summary": "...what changed...", '
            '"rationale": "...why this improves things..."}'
        )

        import json
        raw = self.reasoner.think(prompt, temperature=0.5)
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            return json.loads(raw[start:end])
        except Exception:
            return {"error": "Failed to parse improvement proposal"}

    def validate_syntax(self, code: str) -> tuple[bool, str]:
        """Check if code is syntactically valid Python."""
        try:
            ast.parse(code)
            return True, ""
        except SyntaxError as e:
            return False, str(e)

    def apply_modification(
        self,
        file_relative_path: str,
        new_code: str,
        improvement_type: ImprovementType,
        diff_summary: str,
        rationale: str,
        performance_before: float,
    ) -> Optional[str]:
        """
        Apply a modification to a source file.
        Returns version_id if successful, None if failed.
        """
        # Validate syntax first
        valid, error = self.validate_syntax(new_code)
        if not valid:
            return None

        path = self.src_dir / file_relative_path

        # Snapshot original
        version = self.vm.snapshot(
            file_path=str(path),
            improvement_type=improvement_type,
            diff_summary=diff_summary,
            rationale=rationale,
            performance_before=performance_before,
        )

        # Apply
        path.write_text(new_code, encoding="utf-8")
        return version.id

    def test_import(self, module_path: str) -> tuple[bool, str]:
        """Test that a modified module can be imported without errors."""
        code = f"import importlib.util; spec = importlib.util.spec_from_file_location('test', '{module_path}'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); print('OK')"
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return result.returncode == 0, result.stderr

    def rollback(self, version_id: str) -> bool:
        return self.vm.rollback(version_id)
