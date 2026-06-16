"""
Version manager — Tracks every self-modification Lyanna makes to her own code.
Enables rollback if a modification degrades performance.
"""
from __future__ import annotations
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..core.types import CodeVersion, ImprovementType


class VersionManager:
    def __init__(self, versions_dir: str = "data/versions"):
        self.versions_dir = Path(versions_dir)
        self.versions_dir.mkdir(parents=True, exist_ok=True)
        self._index_path = self.versions_dir / "index.json"
        self._index: list[dict] = self._load_index()

    def snapshot(
        self,
        file_path: str,
        improvement_type: ImprovementType,
        diff_summary: str,
        rationale: str,
        performance_before: float,
    ) -> CodeVersion:
        """Save a snapshot of a file before modification."""
        src = Path(file_path)
        if not src.exists():
            raise FileNotFoundError(f"Cannot snapshot: {file_path}")

        version_number = len(self._index) + 1
        version = CodeVersion(
            version_number=version_number,
            file_path=str(src.resolve()),
            content=src.read_text(encoding="utf-8"),
            diff_summary=diff_summary,
            improvement_type=improvement_type,
            performance_before=performance_before,
            rationale=rationale,
        )

        # Store snapshot
        snap_path = self.versions_dir / f"v{version_number:04d}_{src.name}.bak"
        snap_path.write_text(version.content, encoding="utf-8")

        self._index.append({
            "id": version.id,
            "version_number": version_number,
            "file_path": version.file_path,
            "snapshot_path": str(snap_path),
            "diff_summary": diff_summary,
            "improvement_type": improvement_type.value,
            "performance_before": performance_before,
            "performance_after": None,
            "accepted": None,
            "created_at": version.created_at.isoformat(),
            "rationale": rationale,
        })
        self._save_index()
        return version

    def record_outcome(
        self, version_id: str, performance_after: float, accepted: bool
    ):
        for entry in self._index:
            if entry["id"] == version_id:
                entry["performance_after"] = performance_after
                entry["accepted"] = accepted
                break
        self._save_index()

    def rollback(self, version_id: str) -> bool:
        """Restore the file to a previous snapshot."""
        for entry in self._index:
            if entry["id"] == version_id:
                snap_path = Path(entry["snapshot_path"])
                target_path = Path(entry["file_path"])
                if snap_path.exists():
                    shutil.copy2(snap_path, target_path)
                    return True
        return False

    def get_history(self, n: int = 20) -> list[dict]:
        return self._index[-n:]

    def get_successful_improvements(self) -> list[dict]:
        return [e for e in self._index if e.get("accepted") is True]

    def _load_index(self) -> list[dict]:
        if self._index_path.exists():
            try:
                return json.loads(self._index_path.read_text())
            except Exception:
                return []
        return []

    def _save_index(self):
        self._index_path.write_text(
            json.dumps(self._index, indent=2), encoding="utf-8"
        )
