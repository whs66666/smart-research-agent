#!/usr/bin/env python3
"""
智能科研助手 CLI：
1) Tool-calling Agent：Arxiv / Tavily 检索并 download_pdf_and_index（PyMuPDF 入库）
2) 独立「摘录区」报告：仅根据已索引 PDF 文本生成对比报告，约束引用页码以降低幻觉
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from research.pipeline import run_smart_research


def main() -> int:
    parser = argparse.ArgumentParser(description="智能科研助手 (Smart Research Agent)")
    parser.add_argument("topic", help="论文题目或技术话题（建议同时包含英文关键词以便 arXiv 检索）")
    parser.add_argument(
        "--provider",
        choices=("openai", "anthropic", "minimax"),
        default="openai",
        help="聊天模型提供商（MiniMax 为 Anthropic 兼容接口，见 .env.example）",
    )
    parser.add_argument("-o", "--output", type=Path, help="将完整输出写入 Markdown 文件")
    parser.add_argument("--quiet", action="store_true", help="关闭工具调用过程的调试输出")
    args = parser.parse_args()

    print("=== 阶段 1：Tool Calling 检索与 PDF 索引 ===\n")
    result = run_smart_research(
        args.topic,
        args.provider,
        verbose_tools=not args.quiet,
    )
    if result.error:
        print(result.error, file=sys.stderr)
        return 1

    sections: list[str] = [
        "## 阶段 1：Agent 执行摘要\n\n" + result.agent_summary + "\n",
    ]
    print("\n=== 阶段 2：基于 PDF 摘录的对比报告（Grounded）===\n")
    sections.append("## 阶段 2：对比报告（仅引用已索引 PDF）\n\n" + result.report + "\n")
    print(result.report)

    if args.output:
        args.output.write_text("# 智能科研助手输出\n\n" + "".join(sections), encoding="utf-8")
        print(f"\n已写入 {args.output}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
