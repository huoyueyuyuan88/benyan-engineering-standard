"""限流与 429 契约。

落实 standards/16-security.md「限流」与 standards/04-api.md「超时、重试与限流」：
超限返回 429 + `Retry-After`，错误体符合 05-errors 的 `{"error": {...}}`。

本实现为**单进程内存版**，仅适用于单实例部署。
多实例或多副本部署必须换成 Redis 等共享存储，否则每个副本各自计数，等于把额度翻倍。
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field

from fastapi import HTTPException, Request, status

# 默认额度（可被调用方覆盖），与 16-security 的默认配置基线一致
LOGIN_PER_IP = (10, 60)  # 10 次 / 60 秒
LOGIN_PER_ACCOUNT = (5, 60)
WRITE_PER_USER = (60, 60)


@dataclass
class _Window:
    hits: deque[float] = field(default_factory=deque)


class SlidingWindowLimiter:
    """滑动窗口计数。key 由调用方给出，应包含限流维度与时间窗信息。"""

    def __init__(self, *, max_keys: int = 50_000) -> None:
        self._windows: dict[str, _Window] = {}
        self._max_keys = max_keys
        self._ops = 0

    def hit(self, key: str, *, limit: int, window_seconds: int) -> float | None:
        """记一次命中。允许则返回 None；超限返回建议的重试秒数。"""
        now = time.monotonic()
        cutoff = now - window_seconds

        self._ops += 1
        if self._ops % 1024 == 0:
            self._evict(cutoff)

        win = self._windows.get(key)
        if win is None:
            if len(self._windows) >= self._max_keys:
                self._evict(cutoff)
                if len(self._windows) >= self._max_keys:
                    # 宁可放行也不因限流器自身过载而拒绝全部流量
                    return None
            win = self._windows[key] = _Window()

        while win.hits and win.hits[0] <= cutoff:
            win.hits.popleft()

        if len(win.hits) >= limit:
            retry_after = win.hits[0] + window_seconds - now
            return max(1.0, math.ceil(retry_after))

        win.hits.append(now)
        return None

    def _evict(self, cutoff: float) -> None:
        stale = [k for k, w in self._windows.items() if not w.hits or w.hits[-1] <= cutoff]
        for k in stale:
            self._windows.pop(k, None)


def client_ip(request: Request, *, trust_forwarded: bool = False) -> str:
    """取客户端 IP。

    只有部署在可信代理之后才可读 `X-Forwarded-For`，否则该头可被任意伪造，
    限流会变成按攻击者指定的 key 计数（即形同失效）。
    """
    if trust_forwarded:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


_limiter = SlidingWindowLimiter()


def rate_limit(
    *,
    limit: int,
    window_seconds: int,
    scope: str,
    by: str = "ip",
):
    """构造限流依赖。

    用法::

        @router.post("/api/v1/auth/login", dependencies=[Depends(
            rate_limit(limit=LOGIN_PER_IP[0], window_seconds=LOGIN_PER_IP[1], scope="login"))])
    """

    async def dependency(request: Request) -> None:
        if by == "ip":
            subject = client_ip(request, trust_forwarded=False)
        elif by == "user":
            principal = getattr(request.state, "principal", None)
            subject = getattr(principal, "subject", None) or client_ip(request)
        else:  # pragma: no cover - 装配期错误
            raise ValueError(f"未知的限流维度: {by}")

        retry_after = _limiter.hit(f"{scope}:{subject}", limit=limit, window_seconds=window_seconds)
        if retry_after is not None:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests",
                        "request_id": getattr(request.state, "request_id", ""),
                        "details": {"retry_after_seconds": int(retry_after)},
                    }
                },
                headers={"Retry-After": str(int(retry_after))},
            )

    return dependency
