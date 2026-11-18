"""Validación de URLs salientes (SSRF): https + host público resoluble."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


def validate_outbound_url(url: str, *, allow_hosts: set[str] | None = None) -> str:
    """Devuelve la URL saneada o lanza ValueError. https obligatorio; si se pasa
    allow_hosts solo se admiten esos dominios (o subdominios); si no, el host se
    resuelve y se rechazan direcciones privadas, loopback y link-local."""
    u = (url or "").strip().rstrip("/")
    p = urlparse(u)
    if p.scheme != "https" or not p.netloc:
        raise ValueError("La URL debe ser https://")
    host = (p.hostname or "").lower()
    if allow_hosts is not None:
        if not any(host == h or host.endswith("." + h) for h in allow_hosts):
            raise ValueError(f"Host no permitido: {host}")
        return u
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"El host no resuelve: {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError(f"Dirección no permitida ({ip}) para {host}")
    return u
