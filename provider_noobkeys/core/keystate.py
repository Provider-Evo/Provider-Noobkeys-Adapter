"""NoobKeys 单个 API Key 运行时状态。"""

from __future__ import annotations

import time

from src.foundation.logger import get_logger

from .protocol.constants import RATE_LIMIT_COOLDOWN, RECOVERY_INTERVAL

logger = get_logger(__name__)


class _KeyState:
    """单个 API Key 的运行时状态。"""

    __slots__ = (
        "key",
        "valid",
        "busy",
        "error_count",
        "consecutive_failures",
        "last_error_time",
        "rate_limit_until",
    )

    def __init__(self, key: str) -> None:
        """初始化 Key 状态。"""
        self.key: str = key
        self.valid: bool = True
        self.busy: bool = False
        self.error_count: int = 0
        self.consecutive_failures: int = 0
        self.last_error_time: float = 0.0
        self.rate_limit_until: float = 0.0

    @property
    def available(self) -> bool:
        """判断是否可用。"""
        if not self.valid:
            if time.time() - self.last_error_time >= RECOVERY_INTERVAL:
                self.valid = True
                self.error_count = 0
                self.consecutive_failures = 0
            else:
                return False
        if self.busy:
            return False
        if self.rate_limit_until > time.time():
            return False
        if self.consecutive_failures >= 3:
            if time.time() - self.last_error_time < RATE_LIMIT_COOLDOWN:
                return False
            self.consecutive_failures = 0
        return True

    def mark_success(self) -> None:
        """标记请求成功。"""
        self.busy = False
        self.consecutive_failures = 0

    def mark_failure(self, status: int = 0, message: str = "") -> None:
        """根据 HTTP 状态码与上游错误信息分类处理失败。

        Args:
            status: HTTP 状态码。
            message: 上游返回的 ``error.message`` 原文（用于识别余额不足等）。
        """
        self.busy = False
        self.last_error_time = time.time()
        if status in (401, 403) or "authentication" in message.lower():
            self._mark_auth_failure(status, message)
            return
        if status == 402 or "insufficient" in message.lower():
            self._mark_balance_failure(status)
            return
        if status == 429:
            self._mark_rate_limited()
            return
        if status in (500, 502, 503, 504):
            self.consecutive_failures += 1
            self.error_count += 1
            return
        if status in (400, 404, 422):
            logger.debug(
                "noobkeys 请求参数或模型错误 (HTTP%d): %s",
                status,
                message[:120],
            )
            return
        self.consecutive_failures += 1
        self.error_count += 1

    def _mark_auth_failure(self, status: int, message: str) -> None:
        self.valid = False
        logger.warning(
            "noobkeys Key 无效 (HTTP%d): %s... | %s",
            status,
            self.key[:12],
            message[:100],
        )

    def _mark_balance_failure(self, status: int) -> None:
        self.valid = False
        logger.warning(
            "noobkeys Key 余额不足 (HTTP%d): %s...",
            status,
            self.key[:12],
        )

    def _mark_rate_limited(self) -> None:
        self.rate_limit_until = time.time() + RATE_LIMIT_COOLDOWN
        logger.warning("noobkeys Key 限速: %s...", self.key[:12])
