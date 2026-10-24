"""Cliente HTTP «educado»: robots.txt, intervalo mínimo por host, lista de
exclusión por términos de uso e identificación del bot. Todas las lecturas de
fuentes externas de Argos pasan por aquí; ninguna usa sesión ni login.
"""
from __future__ import annotations

import hashlib
import os
import threading
import time
import urllib.robotparser as rp
from urllib.parse import urlparse

import httpx

UA = os.getenv(
    "IC_USER_AGENT",
    "ArgosIC/1.0 (+https://cognitionworkers.com/bot; inteligencia de fuentes abiertas)",
)


def _deny() -> set[str]:
    return {
        d.strip().lower()
        for d in os.getenv(
            "IC_DENY_HOSTS",
            "linkedin.com,facebook.com,instagram.com,x.com,twitter.com,glassdoor.com,"
            "glassdoor.es,trustpilot.com,indeed.com,infojobs.net",
        ).split(",")
        if d.strip()
    }


# APIs oficiales o con licencia de uso propia: no se consulta robots.txt.
API_HOSTS = {
    "www.boe.es", "boe.es", "api.ted.europa.eu", "www.infosubvenciones.es",
    "efts.sec.gov", "data.sec.gov", "ops.epo.org", "api.openalex.org", "api.github.com",
    "boards-api.greenhouse.io", "api.lever.co", "apply.workable.com",
    "api.smartrecruiters.com", "itunes.apple.com", "api.gdeltproject.org",
    "graph.facebook.com", "tranco-list.eu", "places.googleapis.com", "api.hubapi.com",
    "contrataciondelsectorpublico.gob.es", "api.dataforseo.com",
    "gmail.googleapis.com", "graph.microsoft.com",
}


class FuenteNoPermitida(Exception):
    pass


class PoliteClient:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._robots: dict[str, rp.RobotFileParser | None] = {}
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()
        self.min_interval = float(os.getenv("IC_HOST_MIN_INTERVAL_S", "2.0"))
        self._client = httpx.Client(
            timeout=float(os.getenv("IC_HTTP_TIMEOUT_S", "30")),
            follow_redirects=True,
            headers={"User-Agent": UA},
            transport=transport,
        )

    def permitido(self, url: str) -> tuple[bool, str]:
        u = urlparse(url)
        host = (u.hostname or "").lower()
        if u.scheme not in ("http", "https"):
            return False, "esquema no permitido"
        if u.username or u.password:
            return False, "no se usan credenciales en la URL"
        deny = _deny()
        if host in deny or any(host.endswith("." + d) for d in deny):
            return False, f"{host} está excluido por sus términos de uso"
        if host in API_HOSTS:
            return True, "API oficial"
        robots = self._robots_for(u.scheme, host)
        if robots is not None and not robots.can_fetch(UA, url):
            return False, "robots.txt lo prohíbe"
        return True, "ok"

    def _robots_for(self, scheme: str, host: str):
        if host not in self._robots:
            parser = rp.RobotFileParser()
            try:
                r = self._client.get(f"{scheme}://{host}/robots.txt")
                if r.status_code >= 400:
                    self._robots[host] = None
                else:
                    parser.parse(r.text.splitlines())
                    self._robots[host] = parser
            except httpx.HTTPError:
                self._robots[host] = None
        return self._robots[host]

    def _espera(self, host: str) -> None:
        with self._lock:
            wait = self._last.get(host, 0) + self.min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last[host] = time.monotonic()

    def request(self, method: str, url: str, **kw) -> httpx.Response:
        ok, motivo = self.permitido(url)
        if not ok:
            raise FuenteNoPermitida(motivo)
        self._espera((urlparse(url).hostname or "").lower())
        r = self._client.request(method, url, **kw)
        r.raise_for_status()
        return r

    def get(self, url: str, **kw) -> httpx.Response:
        return self.request("GET", url, **kw)

    def post(self, url: str, **kw) -> httpx.Response:
        return self.request("POST", url, **kw)


_client: PoliteClient | None = None


def client() -> PoliteClient:
    global _client
    if _client is None:
        _client = PoliteClient()
    return _client


def set_client(c: PoliteClient | None) -> None:
    """Para tests."""
    global _client
    _client = c


def sha256(texto: str | bytes) -> str:
    if isinstance(texto, str):
        texto = texto.encode("utf-8")
    return hashlib.sha256(texto).hexdigest()
