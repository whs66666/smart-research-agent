"""环境与模型配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# MiniMax：与官方一致用 Anthropic SDK（Messages API）接入。
# 国内文档：https://platform.minimaxi.com  国际：https://platform.minimax.io
# 环境变量与文档一致时可设：ANTHROPIC_BASE_URL（见 llm_factory，仍优先读 MINIMAX_*）
DEFAULT_MINIMAX_ANTHROPIC_BASE_URL = "https://api.minimaxi.com/anthropic"
# 标准版；*-highspeed 部分套餐不可用（错误 2061），需要时在 .env 设 MINIMAX_MODEL
DEFAULT_MINIMAX_MODEL = "MiniMax-M2.7"


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None
    openai_base_url: str | None
    anthropic_api_key: str | None
    tavily_api_key: str | None
    default_model_openai: str
    default_model_anthropic: str
    minimax_api_key: str | None
    minimax_anthropic_base_url: str
    minimax_model: str
    arxiv_delay_seconds: float
    grounding_max_chars_per_paper: int
    tavily_search_depth: str

    @classmethod
    def from_env(cls) -> Settings:
        anthropic_base = (
            os.getenv("MINIMAX_ANTHROPIC_BASE_URL")
            or os.getenv("ANTHROPIC_BASE_URL")
            or os.getenv("MINIMAX_BASE_URL")
            or DEFAULT_MINIMAX_ANTHROPIC_BASE_URL
        )
        # 若仍误填了 OpenAI 风格的 .../v1，自动改回 Anthropic 根路径（减少 401）
        ab = anthropic_base.rstrip("/")
        if ab.endswith("/v1"):
            ab = ab[: -len("/v1")] + "/anthropic"

        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_base_url=os.getenv("OPENAI_BASE_URL") or None,
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            tavily_api_key=os.getenv("TAVILY_API_KEY"),
            default_model_openai=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            default_model_anthropic=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
            minimax_api_key=os.getenv("MINIMAX_API_KEY"),
            minimax_anthropic_base_url=ab,
            minimax_model=os.getenv("MINIMAX_MODEL", DEFAULT_MINIMAX_MODEL),
            arxiv_delay_seconds=float(os.getenv("ARXIV_CLIENT_DELAY_SECONDS", "0.5")),
            grounding_max_chars_per_paper=int(os.getenv("RESEARCH_GROUNDING_MAX_CHARS", "12000")),
            tavily_search_depth=os.getenv("TAVILY_SEARCH_DEPTH", "basic"),
        )
