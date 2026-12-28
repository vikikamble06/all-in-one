"""Optional backend AI Vision/LLM layout advisory analyzer (never regenerates documents)."""

import base64
import json
from typing import Any, Dict, Optional

import fitz
import httpx

from app.config import get_settings

settings = get_settings()


def analyze_page_with_vision(page: fitz.Page, page_ir: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Optionally call a configured vision-capable model (OpenAI-compatible) to enrich structural hints.
    Returns None cleanly if AI_API_KEY is not configured or request fails."""
    if not settings.ai_api_key:
        return None
    try:
        pix = page.get_pixmap(dpi=96, alpha=False)
        img_b64 = base64.b64encode(pix.tobytes("jpeg")).decode("ascii")
        url = settings.ai_base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {settings.ai_api_key}", "Content-Type": "application/json"}
        prompt = (
            "Analyze this PDF page layout briefly and return strict JSON with keys: "
            '{"columns": int, "has_header": bool, "has_footer": bool, "has_chart": bool, "layout_type": "report|form|slides|table|mixed", "notes": str}. '
            "Do not rewrite or invent document text."
        )
        payload = {
            "model": settings.ai_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                    ],
                }
            ],
            "max_tokens": 300,
            "temperature": 0.0,
        }
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                return None
            content = resp.json()["choices"][0]["message"]["content"]
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                return json.loads(content[start : end + 1])
    except Exception:
        return None
    return None

