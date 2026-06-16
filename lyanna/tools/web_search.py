"""
Web search tool using DuckDuckGo (no API key required).
Lyanna uses this to gather information beyond her training data.
"""
from __future__ import annotations
import json
import urllib.parse
import urllib.request
import urllib.error
import re
from typing import Optional

from .base import BaseTool, ToolResult


class WebSearchTool(BaseTool):
    name = "web_search"
    description = (
        "Search the web for current information. "
        "Returns titles, snippets, and URLs from search results."
    )

    def __init__(self, max_results: int = 8):
        self.max_results = max_results
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        }

    def execute(self, query: str, **kwargs) -> ToolResult:
        try:
            results = self._duckduckgo_search(query)
            if not results:
                return ToolResult(
                    success=False,
                    error="No results found",
                    metadata={"query": query},
                )
            output = self._format_results(query, results)
            return ToolResult(
                success=True,
                output=output,
                metadata={"query": query, "result_count": len(results)},
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), metadata={"query": query})

    def fetch_page(self, url: str, max_chars: int = 3000) -> ToolResult:
        """Fetch and strip a web page."""
        try:
            req = urllib.request.Request(url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="replace")
            text = self._strip_html(html)[:max_chars]
            return ToolResult(success=True, output=text, metadata={"url": url})
        except Exception as e:
            return ToolResult(success=False, error=str(e), metadata={"url": url})

    def _duckduckgo_search(self, query: str) -> list[dict]:
        encoded = urllib.parse.quote_plus(query)
        url = f"https://html.duckduckgo.com/html/?q={encoded}"
        req = urllib.request.Request(url, headers=self.headers)

        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="replace")

        results = []
        # Parse DDG HTML results
        blocks = re.findall(
            r'<div class="result__body">(.*?)</div>\s*</div>',
            html,
            re.DOTALL,
        )
        for block in blocks[:self.max_results]:
            title_match = re.search(r'<a[^>]*class="result__a"[^>]*>(.*?)</a>', block, re.DOTALL)
            url_match = re.search(r'href="([^"]*)"', block)
            snippet_match = re.search(
                r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', block, re.DOTALL
            )
            if title_match:
                results.append({
                    "title": self._strip_html(title_match.group(1)),
                    "url": url_match.group(1) if url_match else "",
                    "snippet": self._strip_html(snippet_match.group(1)) if snippet_match else "",
                })

        return results

    def _strip_html(self, html: str) -> str:
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"&nbsp;", " ", text)
        text = re.sub(r"&amp;", "&", text)
        text = re.sub(r"&lt;", "<", text)
        text = re.sub(r"&gt;", ">", text)
        text = re.sub(r"&#x27;", "'", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _format_results(self, query: str, results: list[dict]) -> str:
        lines = [f"Search results for: {query}", ""]
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. {r['title']}")
            if r.get("snippet"):
                lines.append(f"   {r['snippet']}")
            if r.get("url"):
                lines.append(f"   URL: {r['url']}")
            lines.append("")
        return "\n".join(lines)
