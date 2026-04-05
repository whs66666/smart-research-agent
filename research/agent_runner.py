"""LangChain Tool Calling Agent（LangGraph create_agent）：检索并索引 PDF。"""

from __future__ import annotations

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage

from research.message_text import message_content_to_str
from research.store import ResearchStore
from research.tools import build_tools

AGENT_SYSTEM = """你是「智能科研助手」的研究子 Agent，必须通过工具完成工作。

目标：围绕用户话题快速找到论文、下载 PDF、把正文索引进系统（供下一步写对比报告）。优先速度。

要求：
1. 先用 search_arxiv（max_results 取 4～5 即可）。仅当 arXiv 明显不够时再调用 tavily_search_literature。
2. **只选 2 篇**最相关论文做对比即可（除非用户明确要求更多）。
3. 下载 PDF 时**必须一次调用 batch_download_pdfs_and_index**，传入 JSON 数组，例如：
   [{"pdf_url":"https://arxiv.org/pdf/xxxx.xxxxx.pdf","paper_title":"英文标题"}, {...}]
   不要对每篇单独循环调用 download_pdf_and_index（会慢很多）。
4. 索引后调用 list_indexed_papers 确认。
5. 未索引 PDF 前不要编造正文细节；摘要仅可来自 arXiv 检索结果并注明为摘要。
6. 结尾简短中文：已索引题目、页数、可生成报告。
"""


def _final_ai_text(messages: list) -> str:
    for m in reversed(messages):
        if isinstance(m, AIMessage):
            s = message_content_to_str(m.content)
            if s.strip():
                return s
    return ""


def run_research_phase(
    llm: BaseChatModel,
    store: ResearchStore,
    topic: str,
    tavily_api_key: str | None,
    *,
    verbose_tools: bool = True,
    arxiv_delay_seconds: float = 0.5,
    tavily_search_depth: str = "basic",
) -> str:
    tools = build_tools(
        store,
        tavily_api_key,
        arxiv_delay_seconds=arxiv_delay_seconds,
        tavily_search_depth=tavily_search_depth,
    )
    graph = create_agent(
        model=llm,
        tools=tools,
        system_prompt=AGENT_SYSTEM,
        debug=verbose_tools,
    )
    user = f"用户话题：{topic}\n\n请开始检索并索引 PDF。补充说明：无。"
    result = graph.invoke({"messages": [HumanMessage(content=user)]})
    msgs = result.get("messages") or []
    text = _final_ai_text(msgs)
    return text if text else str(result)
