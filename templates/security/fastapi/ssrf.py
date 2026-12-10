"""出站 URL 校验（SSRF 防护）。

落实 standards/16-security.md「SSRF」：外部 URL 必须走白名单，或域名解析后
拒绝内网地址段。

要点：
- 先校验 scheme 与是否带 userinfo
- **先解析再校验 IP**，并且用解析结果连接，避免 DNS rebinding 二次解析
- 手动跟随重定向，每一跳都重新校验
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

ALLOWED_SCHEMES = frozenset({"http", "https"})
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
MAX_REDIRECTS = 3
DEFAULT_TIMEOUT_SECONDS = 5.0


class SsrfBlocked(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Target:
    url: str
    host: str
    port: int
    scheme: str
    ip: str


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _resolve(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SsrfBlocked("dns_failed") from exc
    return sorted({info[4][0] for info in infos})


def validate(
    url: str,
    *,
    allow_hosts: frozenset[str] | None = None,
    allow_ports: frozenset[int] = frozenset({80, 443}),
) -> Target:
    """校验单个 URL。不通过即抛 SsrfBlocked，调用方不得吞掉。"""
    parts = urlsplit(url)

    if parts.scheme not in ALLOWED_SCHEMES:
        raise SsrfBlocked("scheme_not_allowed")
    if parts.username or parts.password:
        raise SsrfBlocked("userinfo_not_allowed")
    if not parts.hostname:
        raise SsrfBlocked("missing_host")

    host = parts.hostname.lower()
    port = parts.port or (443 if parts.scheme == "https" else 80)

    if allow_hosts is not None and host not in allow_hosts:
        raise SsrfBlocked("host_not_allowed")
    if port not in allow_ports:
        raise SsrfBlocked("port_not_allowed")

    # 字面量 IP 直接判定，跳过一次 DNS
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        addresses = _resolve(host, port)
        if not addresses:
            raise SsrfBlocked("dns_empty") from None
        for addr in addresses:
            if not _is_public(ipaddress.ip_address(addr)):
                # 任一解析结果落在内网即整体拒绝，防止多 A 记录绕过
                raise SsrfBlocked("private_address")
        return Target(url=url, host=host, port=port, scheme=parts.scheme, ip=addresses[0])

    if not _is_public(literal):
        raise SsrfBlocked("private_address")
    return Target(url=url, host=host, port=port, scheme=parts.scheme, ip=str(literal))


def _client(host_header: str) -> httpx.Client:
    # follow_redirects 关闭：每一跳都要重新校验
    return httpx.Client(
        timeout=httpx.Timeout(DEFAULT_TIMEOUT_SECONDS),
        follow_redirects=False,
        verify=True,
        headers={"Host": host_header},
        trust_env=False,  # 不读环境里的 HTTP(S)_PROXY，避免被代理绕回内网
    )


def fetch(url: str, *, allow_hosts: frozenset[str] | None = None) -> tuple[int, bytes]:
    """受控 GET。返回 (status_code, body[:1MB])。"""
    current = url
    for hop in range(MAX_REDIRECTS + 1):
        target = validate(current, allow_hosts=allow_hosts)
        parsed = urlsplit(current)

        # 直连已校验的 IP，Host 头保留原域名：TLS SNI 与证书校验仍按域名进行
        connection_url = f"{target.scheme}://{target.ip}:{target.port}{parsed.path or '/'}"
        if parsed.query:
            connection_url = f"{connection_url}?{parsed.query}"

        client = _client(target.host)
        try:
            with client.stream("GET", connection_url) as response:
                if response.status_code in REDIRECT_STATUSES:
                    location = response.headers.get("location")
                    if not location or hop == MAX_REDIRECTS:
                        raise SsrfBlocked("redirect_limit")
                    current = location
                    continue
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) >= 1024 * 1024:
                        break
                return response.status_code, bytes(body[: 1024 * 1024])
        except httpx.HTTPError as exc:
            raise SsrfBlocked("upstream_error") from exc
        finally:
            client.close()

    raise SsrfBlocked("redirect_limit")
