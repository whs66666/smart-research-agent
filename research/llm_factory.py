"""根据 provider 构造 Chat 模型。"""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from research.config import Settings


def make_chat_llm(settings: Settings, provider: str) -> BaseChatModel:
    p = provider.lower().strip()
    if p == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("使用 anthropic 时请设置 ANTHROPIC_API_KEY")
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=settings.default_model_anthropic,
            anthropic_api_key=settings.anthropic_api_key,
            temperature=0.2,
            max_tokens=8192,
        )

    if p == "minimax":
        # MiniMax 使用 Anthropic Messages API（与 platform.minimaxi.com「通过 SDK 接入」一致）
        key = settings.minimax_api_key or settings.openai_api_key or settings.anthropic_api_key
        if not key:
            raise ValueError(
                "使用 minimax 时请设置 MINIMAX_API_KEY，或把 MiniMax 密钥写在 OPENAI_API_KEY / ANTHROPIC_API_KEY 其一"
            )
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=settings.minimax_model,
            api_key=key,
            base_url=settings.minimax_anthropic_base_url,
            temperature=0.7,
            max_tokens=8192,
        )

    if p != "openai":
        raise ValueError("provider 只能是 openai、anthropic 或 minimax")

    if not settings.openai_api_key:
        raise ValueError("使用 openai 时请设置 OPENAI_API_KEY")
    from langchain_openai import ChatOpenAI

    kwargs: dict = {
        "model": settings.default_model_openai,
        "api_key": settings.openai_api_key,
        "temperature": 0.2,
    }
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url.rstrip("/")

    return ChatOpenAI(**kwargs)
