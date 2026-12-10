import hmac
import io
import uuid
from pathlib import Path
from typing import Optional

import httpx
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from PIL import Image
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from ai_service import answer_client_question, apply_ai_admin_command
from config import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    ALLOWED_IMAGE_EXTS,
    MAX_UPLOAD_BYTES,
    SESSION_SECRET,
    STATIC_DIR,
    UPLOADS_DIR,
    WHATSAPP_ACCESS_TOKEN,
    WHATSAPP_ALLOWED_NUMBERS,
    WHATSAPP_PHONE_NUMBER_ID,
    WHATSAPP_VERIFY_TOKEN,
)
from storage import load_portfolio, save_portfolio, save_uploaded_media

SESSION_COOKIE = "timore_session"
SESSION_MAX_AGE = 60 * 60 * 24 * 7  # 7 days
serializer = URLSafeTimedSerializer(SESSION_SECRET, salt="timore-admin-auth")


def _get_session_user(request: Request) -> Optional[str]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        data = serializer.loads(token, max_age=SESSION_MAX_AGE)
        return data.get("u")
    except (BadSignature, SignatureExpired):
        return None


def _require_admin(request: Request) -> Optional[JSONResponse]:
    if not _get_session_user(request):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    return None


async def home_page(request: Request):
    return FileResponse(STATIC_DIR / "index.html")


async def admin_page(request: Request):
    return FileResponse(STATIC_DIR / "admin.html")


async def get_portfolio(request: Request):
    return JSONResponse(load_portfolio())


async def auth_me(request: Request):
    user = _get_session_user(request)
    return JSONResponse({"authenticated": bool(user), "username": user})


async def auth_login(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))

    valid_user = hmac.compare_digest(username.encode("utf-8"), ADMIN_USERNAME.encode("utf-8"))
    valid_pass = hmac.compare_digest(password.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8"))

    if not (valid_user and valid_pass):
        return JSONResponse({"error": "Invalid credentials"}, status_code=401)

    token = serializer.dumps({"u": username})
    resp = JSONResponse({"ok": True, "username": username})
    resp.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return resp


async def auth_logout(request: Request):
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


async def update_portfolio(request: Request):
    if err := _require_admin(request):
        return err

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    if not isinstance(payload, dict) or "profile" not in payload or "projects" not in payload:
        return JSONResponse({"error": "Invalid portfolio schema"}, status_code=400)

    saved = save_portfolio(payload)
    return JSONResponse({"ok": True, "portfolio": saved})


async def upload_media(request: Request):
    if err := _require_admin(request):
        return err

    form = await request.form()
    file = form.get("file")
    if file is None or not hasattr(file, "read"):
        return JSONResponse({"error": "No file uploaded"}, status_code=400)

    orig_name = Path(getattr(file, "filename", "image.png")).name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        return JSONResponse({"error": f"Unsupported file type: {ext}"}, status_code=400)

    raw = await file.read()
    if len(raw) == 0 or len(raw) > MAX_UPLOAD_BYTES:
        return JSONResponse({"error": "File size must be between 1B and 10MB"}, status_code=400)

    # Verify raster images via Pillow to ensure valid image payload
    if ext != ".svg":
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img.verify()
        except Exception:
            return JSONResponse({"error": "Invalid or corrupted image file"}, status_code=400)

    safe_name = f"{uuid.uuid4().hex}{ext}"
    content_type = getattr(file, "content_type", None) or "image/png"
    url = save_uploaded_media(safe_name, raw, content_type=content_type)
    return JSONResponse({"ok": True, "url": url, "filename": safe_name})


async def chat_concierge(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    message = str(body.get("message", "")).strip()
    lang = str(body.get("lang", "ar")).strip()
    if not message:
        return JSONResponse({"error": "Empty message"}, status_code=400)

    portfolio = load_portfolio()
    result = answer_client_question(message, lang, portfolio)
    return JSONResponse(result)


async def admin_whatsapp_simulate(request: Request):
    if err := _require_admin(request):
        return err

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    command = str(body.get("command", "")).strip()
    image_url = body.get("imageUrl")
    if not command and not image_url:
        return JSONResponse({"error": "Provide a command or image"}, status_code=400)

    portfolio = load_portfolio()
    result = apply_ai_admin_command(command, portfolio, uploaded_image_url=image_url)
    if result.get("applied"):
        save_portfolio(result["portfolio"])
    return JSONResponse(result)


async def whatsapp_webhook_verify(request: Request):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge", "")
    if mode == "subscribe" and hmac.compare_digest(token or "", WHATSAPP_VERIFY_TOKEN):
        return PlainTextResponse(challenge, status_code=200)
    return PlainTextResponse("Verification failed", status_code=403)


async def _send_whatsapp_reply(to_number: str, text: str) -> None:
    if not (WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID):
        return
    url = f"https://graph.facebook.com/v21.0/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text},
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        await client.post(url, headers=headers, json=payload)


async def whatsapp_webhook_receive(request: Request):
    """Phase 2 WhatsApp Cloud API receiver: verifies sender phone, runs AI command, persists edits."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"status": "ignored"}, status_code=200)

    entries = body.get("entry", [])
    for entry in entries:
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                sender = str(msg.get("from", "")).strip()
                if WHATSAPP_ALLOWED_NUMBERS and sender not in WHATSAPP_ALLOWED_NUMBERS:
                    continue

                text_body = ""
                if msg.get("type") == "text":
                    text_body = msg.get("text", {}).get("body", "")
                elif msg.get("type") == "image":
                    text_body = msg.get("image", {}).get("caption", "إضافة تصميم جديد")

                if text_body:
                    portfolio = load_portfolio()
                    res = apply_ai_admin_command(text_body, portfolio)
                    if res.get("applied"):
                        save_portfolio(res["portfolio"])
                    await _send_whatsapp_reply(sender, res.get("messageAr", "تم الاستلام"))

    return JSONResponse({"status": "ok"}, status_code=200)


routes = [
    Route("/", home_page, methods=["GET"]),
    Route("/admin", admin_page, methods=["GET"]),
    Route("/api/portfolio", get_portfolio, methods=["GET"]),
    Route("/api/auth/me", auth_me, methods=["GET"]),
    Route("/api/auth/login", auth_login, methods=["POST"]),
    Route("/api/auth/logout", auth_logout, methods=["POST"]),
    Route("/api/admin/portfolio", update_portfolio, methods=["PUT"]),
    Route("/api/admin/upload", upload_media, methods=["POST"]),
    Route("/api/admin/whatsapp-simulate", admin_whatsapp_simulate, methods=["POST"]),
    Route("/api/chat", chat_concierge, methods=["POST"]),
    Route("/api/whatsapp/webhook", whatsapp_webhook_verify, methods=["GET"]),
    Route("/api/whatsapp/webhook", whatsapp_webhook_receive, methods=["POST"]),
    Mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads"),
    Mount("/assets", StaticFiles(directory=str(STATIC_DIR / "assets")), name="assets"),
    Mount("/css", StaticFiles(directory=str(STATIC_DIR / "css")), name="css"),
    Mount("/js", StaticFiles(directory=str(STATIC_DIR / "js")), name="js"),
]

app = Starlette(routes=routes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
