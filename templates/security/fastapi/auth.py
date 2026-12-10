"""JWT 校验、权限依赖与对象级权限。

落实 standards/16-security.md「认证与授权」与「默认配置基线」：
- algorithms 固定白名单，禁止 none / 算法混淆
- exp / iat / iss / aud / sub 必需，aud 与 iss 必须比对
- 权限缺省拒绝；对象级权限逐次校验

依赖：PyJWT（`pip install pyjwt[crypto]`）。本文件不绑定具体登录实现。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Final

import jwt  # PyJWT
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# 只接受非对称算法；HS* 与 RS* 混用是算法混淆攻击的前提
ALLOWED_ALGORITHMS: Final[tuple[str, ...]] = ("RS256", "ES256")
CLOCK_SKEW_SECONDS: Final[int] = 60
REQUIRED_CLAIMS: Final[tuple[str, ...]] = ("exp", "iat", "iss", "aud", "sub")

bearer_scheme = HTTPBearer(auto_error=False)


class AuthError(Exception):
    """认证或授权失败。由全局异常处理器转成统一错误契约（05-errors）。"""

    def __init__(self, *, code: str, message: str, status_code: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class Principal:
    subject: str
    scopes: frozenset[str]
    claims: dict[str, Any]

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes


@dataclass(frozen=True, slots=True)
class TokenVerifier:
    """校验访问令牌。密钥从配置注入，禁止写在代码或镜像里。"""

    public_key: str
    issuer: str
    audience: str
    algorithms: tuple[str, ...] = ALLOWED_ALGORITHMS
    leeway: int = CLOCK_SKEW_SECONDS

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(
                token,
                self.public_key,
                algorithms=list(self.algorithms),  # 固定白名单，不信任 token 头部的 alg
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.leeway,
                options={
                    "require": list(REQUIRED_CLAIMS),
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_aud": True,
                    "verify_iss": True,
                    "verify_signature": True,
                },
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthError(code="TOKEN_EXPIRED", message="Access token expired", status_code=401) from exc
        except jwt.PyJWTError as exc:
            # 不把底层原因回给客户端（避免泄露算法、密钥指纹等细节）
            raise AuthError(code="TOKEN_INVALID", message="Invalid access token", status_code=401) from exc

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise AuthError(code="TOKEN_INVALID", message="Invalid access token", status_code=401)

        scopes: frozenset[str] = frozenset()
        raw_scope = claims.get("scope")
        if isinstance(raw_scope, str):
            scopes = frozenset(raw_scope.split())
        raw_scp = claims.get("scp")
        if isinstance(raw_scp, list):
            scopes = scopes | frozenset(str(s) for s in raw_scp)

        now = int(time.time())
        iat = claims.get("iat")
        if isinstance(iat, int) and iat > now + self.leeway:
            raise AuthError(code="TOKEN_INVALID", message="Invalid access token", status_code=401)

        return Principal(subject=subject, scopes=scopes, claims=claims)


class Auth:
    """认证装配对象。应用启动时构造一次，供所有路由复用。

    用法::

        auth = Auth(TokenVerifier(public_key=settings.jwt_public_key,
                                  issuer=settings.jwt_issuer,
                                  audience=settings.jwt_audience))

        @router.get("/api/v1/tasks/{task_id}")
        async def get_task(
            task_id: str,
            principal: Principal = Depends(auth.require("task:read")),
        ) -> TaskOut:
            row = await repo.get(task_id) or raise_not_found()
            ensure_owned(principal, owner_id=row.owner_id)
            return to_out(row)
    """

    def __init__(self, verifier: TokenVerifier) -> None:
        self.verifier = verifier
        self.principal = self._principal_dependency()

    def _principal_dependency(self):
        verifier = self.verifier

        async def dependency(
            request: Request,
            credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
        ) -> Principal:
            if credentials is None or not credentials.credentials:
                raise AuthError(code="UNAUTHENTICATED", message="Authentication required", status_code=401)
            if credentials.scheme.lower() != "bearer":
                raise AuthError(code="UNAUTHENTICATED", message="Authentication required", status_code=401)
            principal = verifier.verify(credentials.credentials)
            request.state.principal = principal
            return principal

        return dependency

    def require(self, *required: str):
        """声明接口所需权限，缺省即拒绝。不传参数表示只要求已认证。"""
        needed = frozenset(required)
        principal_dependency = self.principal

        async def guard(principal: Principal = Depends(principal_dependency)) -> Principal:
            if needed - principal.scopes:
                raise AuthError(code="FORBIDDEN", message="Insufficient scope", status_code=403)
            return principal

        return guard


# ── 对象级权限 ────────────────────────────────────────────────────────────

class AccessDenied(AuthError):
    def __init__(self) -> None:
        super().__init__(code="FORBIDDEN", message="Access denied", status_code=403)


class ResourceNotFound(AuthError):
    def __init__(self) -> None:
        super().__init__(code="NOT_FOUND", message="Resource not found", status_code=404)


def ensure_owned(principal: Principal, *, owner_id: str, scope_for_others: str = "task:read:any") -> None:
    """所有者校验。

    资源存在性本身敏感（可借 id 探测他人数据是否存在）时，跨主体访问返回 404
    而不是 403。同一资源必须始终采用同一种策略，不得在不同接口间混用。
    """
    if principal.subject != owner_id and not principal.has_scope(scope_for_others):
        raise ResourceNotFound()


def ensure_same_tenant(principal: Principal, *, resource_tenant: str) -> None:
    """租户隔离。租户只能取自可信来源（令牌声明），不得取客户端传入值。"""
    token_tenant = principal.claims.get("tenant_id")
    if not isinstance(token_tenant, str) or token_tenant != resource_tenant:
        raise ResourceNotFound()
