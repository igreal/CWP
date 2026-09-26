"""Post-proceso PII conservador en prosa HTML del LLM (opcional)."""
from __future__ import annotations

from app.core.config import settings
from app.services.pii_policy import mask_person_patterns_in_text


def sanitize_html_pii(content_html: str) -> str:
    if not settings.PII_POST_SANITIZE_ENABLED:
        return content_html
    if not content_html or "pii-mask" in content_html:
        return content_html
    return mask_person_patterns_in_text(content_html, html=True)
