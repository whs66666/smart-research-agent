"""CLI 与 Web 共用的完整流水线。"""

from __future__ import annotations

from dataclasses import dataclass

from research.agent_runner import run_research_phase
from research.config import Settings
from research.grounded_report import generate_grounded_report
from research.llm_factory import make_chat_llm
from research.store import ResearchStore


@dataclass
class PipelineResult:
    agent_summary: str
    report: str
    store: ResearchStore
    error: str | None = None


def run_smart_research(
    topic: str,
    provider: str,
    *,
    verbose_tools: bool = False,
) -> PipelineResult:
    settings = Settings.from_env()
    store = ResearchStore()
    try:
        llm = make_chat_llm(settings, provider)
    except ValueError as e:
        return PipelineResult("", "", store, str(e))

    trace = run_research_phase(
        llm,
        store,
        topic,
        settings.tavily_api_key,
        verbose_tools=verbose_tools,
        arxiv_delay_seconds=settings.arxiv_delay_seconds,
        tavily_search_depth=settings.tavily_search_depth,
    )
    report = generate_grounded_report(
        llm,
        topic,
        store,
        max_chars_per_paper=settings.grounding_max_chars_per_paper,
    )
    return PipelineResult(agent_summary=trace, report=report, store=store, error=None)
