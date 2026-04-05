"""将 LangChain / Anthropic 风格的多块 content 统一转为纯文本。"""

from __future__ import annotations

from typing import Any


def message_content_to_str(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                t = block.get("type")
                if t == "text" and "text" in block:
                    parts.append(str(block["text"]))
                elif t == "thinking" and block.get("thinking") is not None:
                    parts.append(str(block["thinking"]))
                else:
                    txt = block.get("text")
                    if txt is not None:
                        parts.append(str(txt))
            else:
                txt = getattr(block, "text", None)
                if txt is not None:
                    parts.append(str(txt))
                else:
                    parts.append(str(block))
        return "\n".join(p for p in parts if p)
    return str(content)
