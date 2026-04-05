"""基于已索引 PDF 文本生成对比报告，禁止编造未提供的句子。"""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.language_models.chat_models import BaseChatModel

from research.message_text import message_content_to_str
from research.store import ResearchStore

SYSTEM = """你是一位严谨的科研助理。用户会给你「摘录区」——内容全部来自已下载 PDF 的 PyMuPDF 文本提取。

硬性规则：
1. 只根据摘录区陈述事实；不得编造论文中未出现的贡献、数据、公式或结论。
2. 每条重要论断末尾用简短引用标注来源，格式：[文献标题，第 p 页]（p 为摘录区里「--- 第 N 页 ---」的 N）。
3. 若某问题在摘录中找不到依据，明确写「摘录中未涉及」。
4. 对比报告结构建议：背景与问题 → 各文核心思路（带页码引用）→ 方法/设定差异 → 局限性（仅摘录有提及时）→ 简短总结。
5. 使用中文撰写，专业、简洁；在保证页码引用可核实的前提下篇幅尽量紧凑，避免冗长复述。"""


def generate_grounded_report(
    llm: BaseChatModel,
    topic: str,
    store: ResearchStore,
    *,
    max_chars_per_paper: int = 12_000,
) -> str:
    if not store.papers:
        return "未索引任何 PDF，无法生成基于全文的对比报告。请先让 Agent 调用 download_pdf_and_index 下载至少两篇论文。"

    context = store.build_grounding_context(max_per_paper=max_chars_per_paper)
    user = f"用户课题/话题：{topic}\n\n=== 摘录区（仅此部分可作为依据）===\n{context}"

    msg = llm.invoke(
        [
            SystemMessage(content=SYSTEM),
            HumanMessage(content=user),
        ]
    )
    return message_content_to_str(getattr(msg, "content", None)) or ""
