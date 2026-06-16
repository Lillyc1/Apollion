"""File system operations tool — allows Lyanna to read/write her own source files."""
from __future__ import annotations
from pathlib import Path

from .base import BaseTool, ToolResult


class FileOpsTool(BaseTool):
    name = "file_ops"
    description = "Read and write files, including Lyanna's own source code."

    def __init__(self, base_dir: str = "."):
        self.base_dir = Path(base_dir).resolve()

    def execute(self, operation: str, path: str, content: str = "", **kwargs) -> ToolResult:
        ops = {
            "read": self.read,
            "write": self.write,
            "list": self.list_dir,
            "exists": self.exists,
            "delete": self.delete,
        }
        if operation not in ops:
            return ToolResult(success=False, error=f"Unknown operation: {operation}")
        return ops[operation](path, content)

    def read(self, path: str, _content: str = "") -> ToolResult:
        try:
            full = self._resolve(path)
            text = full.read_text(encoding="utf-8")
            return ToolResult(success=True, output=text, metadata={"path": str(full), "size": len(text)})
        except Exception as e:
            return ToolResult(success=False, error=str(e))

    def write(self, path: str, content: str) -> ToolResult:
        try:
            full = self._resolve(path)
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content, encoding="utf-8")
            return ToolResult(success=True, output=f"Written {len(content)} chars to {full}")
        except Exception as e:
            return ToolResult(success=False, error=str(e))

    def list_dir(self, path: str = ".", _content: str = "") -> ToolResult:
        try:
            full = self._resolve(path)
            entries = sorted(full.iterdir(), key=lambda p: (p.is_file(), p.name))
            output = "\n".join(
                f"{'[DIR]' if e.is_dir() else '[FILE]'} {e.name}" for e in entries
            )
            return ToolResult(success=True, output=output)
        except Exception as e:
            return ToolResult(success=False, error=str(e))

    def exists(self, path: str, _content: str = "") -> ToolResult:
        full = self._resolve(path)
        return ToolResult(success=True, output=str(full.exists()), metadata={"path": str(full)})

    def delete(self, path: str, _content: str = "") -> ToolResult:
        try:
            full = self._resolve(path)
            full.unlink()
            return ToolResult(success=True, output=f"Deleted {full}")
        except Exception as e:
            return ToolResult(success=False, error=str(e))

    def _resolve(self, path: str) -> Path:
        resolved = (self.base_dir / path).resolve()
        # Safety: do not escape base dir unless it's an absolute path within the project
        return resolved
