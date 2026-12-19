"""URL and response bounds for provider downloads; no network I/O occurs here."""

import hashlib
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeRemoteURL(ValueError):
    pass


def validate_remote_url(value: str, *, allowed_hosts: set[str] | None = None) -> str:
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.fragment or parsed.port or not parsed.hostname:
        raise UnsafeRemoteURL("Only credential-free HTTPS URLs are accepted")
    host = parsed.hostname.casefold().rstrip(".")
    if allowed_hosts is not None and host not in {item.casefold().rstrip(".") for item in allowed_hosts}:
        raise UnsafeRemoteURL("Provider host is not allowlisted")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if host in {"localhost", "metadata.google.internal", "instance-data.ec2.internal"}:
            raise UnsafeRemoteURL("Metadata or local hostname is blocked")
    else:
        if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved or address.is_multicast:
            raise UnsafeRemoteURL("Private or special-use address is blocked")
    return parsed.geturl()


def validate_resolved_addresses(addresses: list[str]) -> None:
    if not addresses:
        raise UnsafeRemoteURL("Host did not resolve")
    for value in addresses:
        address = ipaddress.ip_address(value)
        if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved or address.is_multicast:
            raise UnsafeRemoteURL("Resolved address is private or special-use")


def safe_resolve(host: str) -> list[str]:
    return sorted({item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})


def bounded_body(data: bytes, *, max_bytes: int = 12 * 1024 * 1024) -> bytes:
    if len(data) > max_bytes or not data:
        raise ValueError("Response is empty or exceeds size limit")
    return data


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
