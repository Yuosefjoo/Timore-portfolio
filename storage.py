import json
from pathlib import Path
from typing import Any, Dict, Optional
import httpx

from config import DATA_DIR, SUPABASE_BUCKET, SUPABASE_SERVICE_KEY, SUPABASE_URL, UPLOADS_DIR

PORTFOLIO_FILE = DATA_DIR / "portfolio.json"


def _supabase_enabled() -> bool:
    return bool(SUPABASE_URL and SUPABASE_SERVICE_KEY)


def load_portfolio() -> Dict[str, Any]:
    """Load portfolio JSON from Supabase (if configured) or local data/portfolio.json."""
    if _supabase_enabled():
        try:
            headers = {
                "apikey": SUPABASE_SERVICE_KEY,
                "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
            }
            url = f"{SUPABASE_URL}/rest/v1/portfolio_state?id=eq.main&select=payload"
            resp = httpx.get(url, headers=headers, timeout=8.0)
            if resp.status_code == 200:
                rows = resp.json()
                if rows and isinstance(rows[0].get("payload"), dict):
                    return rows[0]["payload"]
        except Exception:
            pass

    if not PORTFOLIO_FILE.exists():
        return {}
    return json.loads(PORTFOLIO_FILE.read_text(encoding="utf-8"))


def save_portfolio(data: Dict[str, Any]) -> Dict[str, Any]:
    """Persist portfolio JSON locally and optionally sync to Supabase."""
    PORTFOLIO_FILE.parent.mkdir(parents=True, exist_ok=True)
    PORTFOLIO_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if _supabase_enabled():
        try:
            headers = {
                "apikey": SUPABASE_SERVICE_KEY,
                "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates",
            }
            url = f"{SUPABASE_URL}/rest/v1/portfolio_state"
            httpx.post(url, headers=headers, json={"id": "main", "payload": data}, timeout=8.0)
        except Exception:
            pass

    return data


def save_uploaded_media(filename: str, content: bytes, content_type: str = "image/png") -> str:
    """Save uploaded image to Supabase Storage (if configured) or local uploads/ folder."""
    if _supabase_enabled():
        try:
            headers = {
                "apikey": SUPABASE_SERVICE_KEY,
                "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
                "Content-Type": content_type,
                "x-upsert": "true",
            }
            upload_url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{filename}"
            resp = httpx.post(upload_url, headers=headers, content=content, timeout=15.0)
            if resp.status_code in (200, 201):
                return f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_BUCKET}/{filename}"
        except Exception:
            pass

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOADS_DIR / filename
    dest.write_bytes(content)
    return f"/uploads/{filename}"
