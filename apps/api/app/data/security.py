"""Provider download guards. Network callers must apply these before every hop."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeRemoteURL(ValueError):
    pass


def validate_remote_url(url: str, *, resolve: bool = True) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port:
        raise UnsafeRemoteURL("Only HTTPS URLs without credentials or explicit ports are allowed")
    host = parsed.hostname.rstrip(".").casefold()
    if host in {"localhost", "metadata.google.internal", "metadata", "instance-data"}:
        raise UnsafeRemoteURL("Private or metadata host is not allowed")
    addresses = []
    if resolve:
        try:
            addresses = [item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
        except OSError as exc:
            raise UnsafeRemoteURL("Host could not be resolved") from exc
    for value in set(addresses):
        address = ipaddress.ip_address(value)
        if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved or address.is_multicast or address.is_unspecified:
            raise UnsafeRemoteURL("Private, link-local, or metadata address is not allowed")
    return parsed.geturl()


def validate_download_headers(*, content_type: str | None, content_length: int | None, max_bytes: int = 20_000_000) -> None:
    if content_length is not None and (content_length < 1 or content_length > max_bytes):
        raise ValueError("Remote object exceeds the configured size limit")
    if content_type and not content_type.casefold().startswith("image/"):
        raise ValueError("Remote object is not an image")


def validate_image_signature(prefix: bytes) -> bool:
    return prefix.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a", b"RIFF"))
