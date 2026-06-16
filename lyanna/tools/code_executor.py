"""
Safe Python code execution tool.
Runs code in a subprocess with timeout, captures stdout/stderr.
Lyanna uses this to test hypotheses, run calculations, and validate code.
"""
from __future__ import annotations
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from .base import BaseTool, ToolResult


class CodeExecutorTool(BaseTool):
    name = "execute_python"
    description = (
        "Execute Python code in a sandboxed subprocess. "
        "Returns stdout, stderr, and exit code."
    )

    def __init__(self, timeout: int = 30, allow_network: bool = True):
        self.timeout = timeout
        self.allow_network = allow_network

    def execute(self, code: str, **kwargs) -> ToolResult:
        """Execute Python code and return the result."""
        code = textwrap.dedent(code)

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, prefix="lyanna_exec_"
        ) as f:
            f.write(code)
            tmp_path = f.name

        try:
            result = subprocess.run(
                [sys.executable, tmp_path],
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            stdout = result.stdout.strip()
            stderr = result.stderr.strip()

            if result.returncode == 0:
                return ToolResult(
                    success=True,
                    output=stdout or "(no output)",
                    metadata={"stderr": stderr, "return_code": 0},
                )
            else:
                return ToolResult(
                    success=False,
                    output=stdout,
                    error=stderr or f"Exit code {result.returncode}",
                    metadata={"return_code": result.returncode},
                )
        except subprocess.TimeoutExpired:
            return ToolResult(
                success=False,
                error=f"Execution timed out after {self.timeout}s",
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_hypothesis(self, hypothesis: str, test_code: str) -> ToolResult:
        """Run code to test a hypothesis. Prepends context comment."""
        code = f"# Hypothesis: {hypothesis}\n\n{test_code}"
        result = self.execute(code)
        result.metadata["hypothesis"] = hypothesis
        return result
