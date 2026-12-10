"""上传校验与安全落盘。

落实 standards/16-security.md「常见攻击面 · 上传」：
限制类型（按内容嗅探，不只看扩展名）、大小、数量；重命名存储；
禁止可执行权限；禁止落在 Web 根目录下直接访问。

判定顺序：大小上限 → 内容嗅探 → 类型白名单 → 重命名落盘。
扩展名只用于展示，不参与判定。
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from fastapi import UploadFile

# 单文件上限 10 MB，与 16-security 默认基线一致
MAX_BYTES: Final[int] = 10 * 1024 * 1024
CHUNK: Final[int] = 64 * 1024

# magic bytes → 规范 MIME；只列白名单，未命中即拒绝
_SIGNATURES: Final[tuple[tuple[bytes, str, str], ...]] = (
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"GIF87a", "image/gif", ".gif"),
    (b"GIF89a", "image/gif", ".gif"),
    (b"%PDF-", "application/pdf", ".pdf"),
)
# WebP 需要 RIFF....WEBP 组合判断，单独处理
_RIFF: Final[bytes] = b"RIFF"
_WEBP: Final[bytes] = b"WEBP"

ALLOWED_TYPES: Final[frozenset[str]] = frozenset(
    {"image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf"}
)


class UploadError(Exception):
    def __init__(self, *, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class StoredFile:
    path: Path
    content_type: str
    size: int
    sha256: str


def sniff(head: bytes) -> tuple[str, str] | None:
    """按内容判定类型，返回 (content_type, extension)。无法识别返回 None。"""
    for magic, content_type, ext in _SIGNATURES:
        if head.startswith(magic):
            return content_type, ext
    if len(head) >= 12 and head[:4] == _RIFF and head[8:12] == _WEBP:
        return "image/webp", ".webp"
    return None


def _resolve_within(root: Path, name: str) -> Path:
    """规范化后校验前缀，防止路径穿越。"""
    target = (root / name).resolve()
    if root.resolve() not in target.parents:
        raise UploadError(code="INVALID_PATH", message="Invalid storage path")
    return target


async def save(upload: UploadFile, *, root: Path, allowed: frozenset[str] = ALLOWED_TYPES) -> StoredFile:
    """校验并保存。root 必须是应用数据目录，不能是静态资源根或 Web 可达目录。"""
    root.mkdir(parents=True, exist_ok=True)

    head = await upload.read(64)
    if not head:
        raise UploadError(code="EMPTY_FILE", message="Empty upload")

    detected = sniff(head)
    if detected is None:
        raise UploadError(code="UNSUPPORTED_TYPE", message="Unsupported file type")
    content_type, ext = detected
    if content_type not in allowed:
        raise UploadError(code="UNSUPPORTED_TYPE", message="Unsupported file type")

    # 用随机名，不沿用原始文件名；扩展名取自嗅探结果而非客户端
    stored_name = f"{uuid.uuid4().hex}{ext}"
    target = _resolve_within(root, stored_name)

    digest = hashlib.sha256()
    size = 0
    try:
        with target.open("xb") as fh:
            chunk = head
            while chunk:
                size += len(chunk)
                if size > MAX_BYTES:
                    raise UploadError(
                        code="FILE_TOO_LARGE",
                        message="File exceeds size limit",
                        status_code=413,
                    )
                digest.update(chunk)
                fh.write(chunk)
                chunk = await upload.read(CHUNK)
    except Exception:
        target.unlink(missing_ok=True)
        raise

    # 显式收掉组/其他权限；进一步收紧由部署环境 umask 与目录 ACL 负责
    target.chmod(0o640)
    return StoredFile(path=target, content_type=content_type, size=size, sha256=digest.hexdigest())
