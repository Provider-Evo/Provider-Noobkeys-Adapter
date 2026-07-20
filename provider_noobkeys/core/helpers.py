"""NoobKeys 响应解析辅助函数（错误信息提取 / 非流式条目拆分）。"""

from __future__ import annotations

import json
from typing import Any, Dict


def _extract_error_message(body: str) -> str:
    """从响应体中提取 ``error.message``，便于按业务分类错误。

    Args:
        body: HTTP 响应体原文。

    Returns:
        错误消息字符串；无法解析时返回空字符串。
    """
    if not body:
        return ""
    try:
        obj = json.loads(body)
        err = obj.get("error") if isinstance(obj, dict) else None
        if isinstance(err, dict):
            return str(err.get("message", ""))
        if isinstance(err, str):
            return err
    except (ValueError, AttributeError):
        return ""
    return ""


def _iter_non_stream_items(
    data: Dict[str, Any],
) -> Any:
    """从非流式响应 JSON 中依次产出 thinking / 文本 / usage。

    Args:
        data: 非流式响应 JSON。

    Yields:
        ``str``（文本片段）或 ``dict``（thinking / usage）。
    """
    choices = data.get("choices") or []
    if choices:
        msg = choices[0].get("message", {}) or {}
        reasoning = msg.get("reasoning_content") or msg.get("reasoning")
        if reasoning:
            yield {"thinking": reasoning}
        content = msg.get("content", "") or ""
        if content:
            yield content
    usage = data.get("usage")
    if usage and isinstance(usage, dict):
        yield {
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
            }
        }
