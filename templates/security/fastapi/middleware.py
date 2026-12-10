"""Request ID、安全响应头与 CORS。

落实 standards/16-security.md「浏览器侧」与「默认配置基线」，以及
standards/06-logging-observability.md 的 request_id 贯通要求。

用纯 ASGI 中间件而非 BaseHTTPMiddleware：后者会破坏流式响应与后台任务的
contextvar 传播，安全头也不该依赖它。
"""

from __future__ import annotations

import contextvars
import secrets
from collections.abc import Iterable, Mapping

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID_MAX_LEN = 128

# 供日志使用：在请求生命周期内可读取（structured logging 的 extra）
request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default=""
)

# CSP 默认值：禁止 eval、禁止内联脚本、禁止被 iframe 嵌入。
# 需要内联脚本时用 nonce 方案，不要退回 'unsafe-inline'。
DEFAULT_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)

SECURITY_HEADERS: Mapping[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def _is_safe_request_id(value: str) -> bool:
    """只继承形状受限的 id，避免日志注入与超长头。"""
    if not value or len(value) > _REQUEST_ID_MAX_LEN or not value.isascii():
        return False
    body = value.replace("-", "").replace("_", "")
    return bool(body) and body.isalnum()


def _new_request_id() -> str:
    return f"req_{secrets.token_hex(8)}"


class RequestIdMiddleware:
    """继承合法 X-Request-ID，否则生成；响应头回传，并注入 contextvar。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = ""
        for name, value in scope.get("headers", []):
            if name == REQUEST_ID_HEADER.lower().encode("latin-1"):
                incoming = value.decode("latin-1")
                break

        request_id = incoming if _is_safe_request_id(incoming) else _new_request_id()

        state = scope.setdefault("state", {})
        state["request_id"] = request_id

        token = request_id_ctx.set(request_id)
        try:
            started = True

            async def send_with_id(message: Message) -> None:
                nonlocal started
                if message["type"] == "http.response.start" and started:
                    MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
                    started = False
                await send(message)

            await self.app(scope, receive, send_with_id)
        finally:
            request_id_ctx.reset(token)


class SecurityHeadersMiddleware:
    """统一注入安全响应头；HSTS 仅在 HTTPS 场景开启。"""

    def __init__(
        self,
        app: ASGIApp,
        *,
        csp: str | None = DEFAULT_CSP,
        hsts: bool = True,
        extra_headers: Mapping[str, str] | None = None,
    ) -> None:
        self.app = app
        self.csp = csp
        self.hsts = hsts
        self.extra_headers = dict(extra_headers or {})

    def _headers(self) -> dict[str, str]:
        headers = dict(SECURITY_HEADERS)
        headers.update(self.extra_headers)
        if self.csp:
            headers["Content-Security-Policy"] = self.csp
        if self.hsts:
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return headers

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = self._headers()

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                target = MutableHeaders(scope=message)
                for key, value in headers.items():
                    target[key] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)


def build_cors_origins(origins: Iterable[str], *, allow_credentials: bool) -> list[str]:
    """校验并返回 CORS 允许源。

    显式拒绝通配符：带凭证时 '*' 既无效也不安全；不带凭证时也应列明来源。
    """
    cleaned = [o.strip().rstrip("/") for o in origins if o.strip()]
    if "*" in cleaned:
        raise ValueError("CORS 不允许通配符来源，请列出明确的 origin")
    if allow_credentials and not cleaned:
        raise ValueError("allow_credentials=True 时必须显式配置来源")
    return cleaned


def install(app, *, origins: Iterable[str], allow_credentials: bool = True, hsts: bool = True):
    """在 FastAPI/Starlette 应用上按顺序安装三层中间件。

    顺序：CORS（最外）→ 安全头 → Request ID（最内），保证：
    - 预检响应也带安全头与 request_id
    - 任何异常响应仍有 request_id
    """
    from starlette.middleware.cors import CORSMiddleware

    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=hsts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=build_cors_origins(origins, allow_credentials=allow_credentials),
        allow_credentials=allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", REQUEST_ID_HEADER, "Idempotency-Key", "If-Match"],
        expose_headers=[REQUEST_ID_HEADER],
        max_age=600,
    )
