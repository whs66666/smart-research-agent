"""论文摘录存储：报告阶段只允许使用此处内容，避免幻觉。"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PaperRecord:
    """单篇论文从 PDF 提取的文本（按页），用于引用页码。"""

    title: str
    source_url: str
    arxiv_id: str | None
    pages: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def excerpt_for_prompt(self, max_chars: int = 24_000) -> str:
        parts: list[str] = []
        used = 0
        for i, text in enumerate(self.pages, start=1):
            header = f"\n--- 第 {i} 页 ---\n"
            chunk = header + text.strip()
            if used + len(chunk) > max_chars:
                remain = max_chars - used - len(header)
                if remain > 200:
                    parts.append(header + text.strip()[:remain] + "\n[以下页面因长度省略]")
                break
            parts.append(chunk)
            used += len(chunk)
        body = "\n".join(parts)
        aid = f" | arXiv:{self.arxiv_id}" if self.arxiv_id else ""
        return f"【文献标题】{self.title}{aid}\n【来源】{self.source_url}\n{body}"


class ResearchStore:
    """Agent 工具写入；报告生成器只读此对象。并行下载时 add_paper 加锁。"""

    def __init__(self) -> None:
        self.papers: list[PaperRecord] = []
        self._lock = threading.Lock()

    def add_paper(self, record: PaperRecord) -> None:
        with self._lock:
            self.papers.append(record)

    def summary_for_agent(self) -> str:
        with self._lock:
            papers = list(self.papers)
        if not papers:
            return "当前尚未索引任何 PDF 文本。"
        lines = []
        for i, p in enumerate(papers, start=1):
            n = len(p.pages)
            preview = (p.pages[0][:400] + "…") if p.pages and len(p.pages[0]) > 400 else (p.pages[0] if p.pages else "")
            lines.append(f"{i}. {p.title} | {n} 页 | {p.source_url}\n   摘录预览: {preview}")
        return "\n".join(lines)

    def build_grounding_context(self, max_per_paper: int = 20_000) -> str:
        with self._lock:
            papers = list(self.papers)
        blocks = []
        for p in papers:
            blocks.append(p.excerpt_for_prompt(max_chars=max_per_paper))
        return "\n\n======== 文献分隔 ========\n\n".join(blocks)
