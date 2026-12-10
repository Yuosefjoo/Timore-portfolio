import json
import re
from typing import Any, Dict, Optional

from config import GEMINI_API_KEY, OPENAI_API_KEY


def _build_portfolio_context(portfolio: Dict[str, Any]) -> str:
    profile = portfolio.get("profile", {})
    packages = portfolio.get("packages", [])
    single_items = portfolio.get("singleItems", [])
    projects = portfolio.get("projects", [])
    how = portfolio.get("howWeWork", [])

    lines = [
        f"Studio: {profile.get('brandName', 'TIMORE')}",
        f"Location: {profile.get('locationEn', '')} / {profile.get('locationAr', '')}",
        f"WhatsApp: {profile.get('displayPhone', '01143193309')}",
        "Monthly Packages:",
    ]
    for p in packages:
        feats = ", ".join(p.get("featuresEn", []))
        lines.append(f"- {p.get('nameEn')} ({p.get('nameAr')}): {p.get('price')} {p.get('currency', 'EGP')} -> {feats}")

    lines.append("Single Item Pricing:")
    for s in single_items:
        lines.append(f"- {s.get('nameEn')} ({s.get('nameAr')}): {s.get('price')}")

    lines.append("Featured Projects:")
    for pr in projects:
        lines.append(f"- {pr.get('titleEn')} ({pr.get('titleAr')}): {pr.get('summaryEn')}")

    lines.append("Workflow:")
    for step in how:
        lines.append(f"- {step.get('step')}: {step.get('titleEn')} - {step.get('descEn')}")

    return "\n".join(lines)


def _rule_based_concierge(message: str, lang: str, portfolio: Dict[str, Any]) -> Dict[str, Any]:
    text = message.lower()
    packages = portfolio.get("packages", [])
    single_items = portfolio.get("singleItems", [])
    profile = portfolio.get("profile", {})
    phone = profile.get("displayPhone", "01143193309")
    is_ar = lang == "ar" or any("\u0600" <= ch <= "\u06ff" for ch in message)

    def fmt_pkg(idx: int) -> str:
        if idx < len(packages):
            p = packages[idx]
            name = p.get("nameAr") if is_ar else p.get("nameEn")
            return f"{name} ({p.get('price')} {p.get('currency', 'EGP')})"
        return ""

    if any(k in text for k in ["سعر", "باقة", "باقات", "بكام", "كم", "price", "package", "cost", "pricing"]):
        pkg_lines = "\n".join(
            f"• {p.get('nameAr' if is_ar else 'nameEn')}: {p.get('price')} {p.get('currency', 'EGP')}"
            for p in packages
        )
        if is_ar:
            return {
                "reply": (
                    f"دي الباقات الشهرية المتاحة حالياً:\n{pkg_lines}\n\n"
                    "لو براند لسه بيبدأ أنصحك بـ Standard (الأكثر طلباً عشان فيها ريلز مع البوستات والستوريز). "
                    "تحب أحجز لك على واتساب أو أشرح لك أسعار القطعة؟"
                ),
                "whatsappPrefill": "أهلاً TIMORE، حابب أستفسر عن الباقات الشهرية وأبدأ مشروع جديد.",
            }
        return {
            "reply": (
                f"Here are our current monthly packages:\n{pkg_lines}\n\n"
                "For most growing brands, Standard is the most popular because it includes 2 short reels alongside posts & stories."
            ),
            "whatsappPrefill": "Hi TIMORE, I would like to inquire about your monthly packages.",
        }

    if any(k in text for k in ["قطعة", "واحد", "لوجو", "هوية", "reel", "post", "logo", "identity", "single"]):
        si_lines = "\n".join(
            f"• {s.get('nameAr' if is_ar else 'nameEn')}: {s.get('price')}"
            for s in single_items
        )
        if is_ar:
            return {
                "reply": f"أسعار التنفيذ بالقطعة:\n{si_lines}\n\nلو عايز هوية كاملة متكاملة زي RAWNAQ أو HOS نقدر نجهزلك عرض مخصص.",
                "whatsappPrefill": "أهلاً TIMORE، محتاج تسعيرة لتصميم هوية بصرية / شغل بالقطعة.",
            }
        return {
            "reply": f"Single-item pricing:\n{si_lines}\n\nFor a complete custom identity like RAWNAQ or HOS, message us for a tailored quote.",
            "whatsappPrefill": "Hi TIMORE, I need a custom brand identity / single item quote.",
        }

    if any(k in text for k in ["خطوات", "دفع", "مقدم", "تسليم", "تعديل", "how", "work", "revision", "deposit"]):
        if is_ar:
            return {
                "reply": (
                    "طريقة الشغل عندنا واضحة ومضمونة:\n"
                    "1) تبعتلي اسم البراند وألوانه والمنتجات.\n"
                    "2) أبعتلك أول تصميم تجريبي.\n"
                    "3) تعدّل وتوافق (معاك لحد تعديلين مجاناً) وبعدها نكمل الباقة.\n"
                    "4) الدفع 50% مقدم و50% عند التسليم النهائي."
                ),
                "whatsappPrefill": "أهلاً TIMORE، جاهز أبعت تفاصيل البراند عشان نبدأ.",
            }
        return {
            "reply": (
                "Our workflow is simple:\n"
                "1) Send your brand brief & colors.\n"
                "2) Receive your first sample design.\n"
                "3) Review & approve (up to 2 free revisions).\n"
                "4) 50% deposit upfront and 50% on final delivery."
            ),
            "whatsappPrefill": "Hi TIMORE, I'm ready to share my brand brief.",
        }

    if is_ar:
        return {
            "reply": (
                f"أهلاً بيك في {profile.get('brandName', 'TIMORE')}! أقدر أساعدك في:\n"
                f"• ترشيح الباقة المناسبة ({fmt_pkg(0)} أو {fmt_pkg(1)} أو {fmt_pkg(2)})\n"
                "• تفاصيل تصميم الهوية البصرية، البوستات، والريلز\n"
                f"• خطوات التنفيذ أو التواصل المباشر على واتساب ({phone}).\n"
                "قولي طبيعة براندك إيه وأنا أرشحلك الأنسب!"
            ),
            "whatsappPrefill": "أهلاً TIMORE، عايز أبدأ شغل جديد لبراند الخاص بي.",
        }
    return {
        "reply": (
            f"Welcome to {profile.get('brandName', 'TIMORE')}! Tell me about your brand (fashion, perfumes, cafe, service...) "
            "and I'll recommend the best package or identity setup for you."
        ),
        "whatsappPrefill": "Hi TIMORE, I'd like to discuss a design project.",
    }


def answer_client_question(message: str, lang: str, portfolio: Dict[str, Any]) -> Dict[str, Any]:
    """Answer visitor questions using Gemini/OpenAI when configured, else grounded fallback."""
    context = _build_portfolio_context(portfolio)
    system_prompt = (
        "You are TIMORE's studio concierge on his graphic design portfolio website. "
        "Reply concisely, warmly, and professionally in the user's language (Egyptian Arabic if Arabic, crisp English if English). "
        "Use ONLY the verified pricing, services, workflow, and projects below—never invent prices or promises.\n\n"
        f"{context}"
    )

    if GEMINI_API_KEY:
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"{system_prompt}\n\nClient message: {message}",
            )
            text = (resp.text or "").strip()
            if text:
                return {
                    "reply": text,
                    "whatsappPrefill": message[:140],
                }
        except Exception:
            pass

    if OPENAI_API_KEY:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message},
                ],
                temperature=0.4,
            )
            text = (resp.choices[0].message.content or "").strip()
            if text:
                return {
                    "reply": text,
                    "whatsappPrefill": message[:140],
                }
        except Exception:
            pass

    return _rule_based_concierge(message, lang, portfolio)


def apply_ai_admin_command(
    command: str,
    portfolio: Dict[str, Any],
    uploaded_image_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Parse natural Arabic/English admin instructions (used by both WhatsApp webhook and Admin Simulator)
    and apply structured mutations to the portfolio state.
    """
    updated = json.loads(json.dumps(portfolio))
    cmd = command.strip()
    lower = cmd.lower()

    # 1. Try LLM structured JSON action if API key is available
    if GEMINI_API_KEY or OPENAI_API_KEY:
        schema_prompt = (
            "Convert this portfolio owner command into a single JSON action object. "
            "Allowed actions:\n"
            '1) {"action":"update_package_price","target":"basic|standard|pro","price":"1800"}\n'
            '2) {"action":"add_project","titleAr":"...","titleEn":"...","category":"identity|social|packaging","summaryAr":"...","summaryEn":"..."}\n'
            '3) {"action":"update_hero","heroTitleAr":"...","heroTitleEn":"..."}\n'
            '4) {"action":"add_single_item","nameAr":"...","nameEn":"...","price":"..."}\n'
            '5) {"action":"unknown","reason":"..."}\n'
            f"Command: {cmd}\n"
            f"Has attached image: {bool(uploaded_image_url)}\n"
            "Return ONLY valid JSON."
        )
        raw_json = ""
        if GEMINI_API_KEY:
            try:
                from google import genai

                client = genai.Client(api_key=GEMINI_API_KEY)
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=schema_prompt)
                raw_json = (resp.text or "").strip()
            except Exception:
                raw_json = ""
        elif OPENAI_API_KEY:
            try:
                from openai import OpenAI

                client = OpenAI(api_key=OPENAI_API_KEY)
                resp = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": schema_prompt}],
                    temperature=0,
                )
                raw_json = (resp.choices[0].message.content or "").strip()
            except Exception:
                raw_json = ""

        if raw_json:
            cleaned = re.sub(r"^```json\s*|\s*```$", "", raw_json, flags=re.IGNORECASE).strip()
            try:
                action_obj = json.loads(cleaned)
                res = _execute_action(action_obj, updated, uploaded_image_url)
                if res["applied"]:
                    return res
            except Exception:
                pass

    # 2. Deterministic Arabic/English fallback parser (works offline with zero API keys!)
    price_match = re.search(r"(\d[\d,]{1,6})", cmd)
    if price_match and any(w in lower for w in ["سعر", "باقة", "price", "basic", "standard", "pro", "اساسي", "أساسي", "ستاندرد", "برو"]):
        new_price = price_match.group(1)
        target = None
        if any(w in lower for w in ["basic", "اساسي", "أساسي", "اساسية", "أساسية"]):
            target = "basic"
        elif any(w in lower for w in ["standard", "ستاندرد", "استندرد"]):
            target = "standard"
        elif any(w in lower for w in ["pro", "برو"]):
            target = "pro"
        if target:
            return _execute_action(
                {"action": "update_package_price", "target": target, "price": new_price},
                updated,
                uploaded_image_url,
            )

    if any(w in lower for w in ["مشروع جديد", "ضيف مشروع", "اضف مشروع", "add project", "new project"]):
        name_part = re.split(r"باسم|بعنوان|named|called|:", cmd, maxsplit=1)
        title = name_part[1].strip() if len(name_part) > 1 and name_part[1].strip() else "مشروع جديد"
        cat = "social" if any(w in lower for w in ["سوشيال", "social", "بوست"]) else "identity"
        return _execute_action(
            {
                "action": "add_project",
                "titleAr": title,
                "titleEn": title,
                "category": cat,
                "summaryAr": f"تصميم وتنفيذ مشروع {title} بهوية بصرية عصرية.",
                "summaryEn": f"Custom visual design & creative execution for {title}.",
            },
            updated,
            uploaded_image_url,
        )

    if uploaded_image_url:
        # Attach uploaded image directly to the Social Campaigns project or first matching project
        projects = updated.get("projects", [])
        if projects:
            target_proj = projects[-1]
            target_proj.setdefault("gallery", []).append(
                {
                    "image": uploaded_image_url,
                    "captionAr": cmd or "تصميم جديد مضاف عبر المساعد",
                    "captionEn": cmd or "New design added via assistant",
                }
            )
            return {
                "applied": True,
                "portfolio": updated,
                "messageAr": f"تم إضافة الصورة الجديدة إلى مشروع ({target_proj.get('titleAr')}) بنجاح.",
                "messageEn": f"Added the uploaded image to project ({target_proj.get('titleEn')}).",
            }

    return {
        "applied": False,
        "portfolio": portfolio,
        "messageAr": "لم أفهم الأمر بدقة. جرب مثلاً: 'غير سعر باقة ستاندرد لـ 1800' أو 'ضيف مشروع جديد باسم براند X'.",
        "messageEn": "Could not parse command. Try: 'Update Standard price to 1800' or 'Add project named Brand X'.",
    }


def _execute_action(
    action_obj: Dict[str, Any],
    updated: Dict[str, Any],
    uploaded_image_url: Optional[str],
) -> Dict[str, Any]:
    act = action_obj.get("action")

    if act == "update_package_price":
        target = str(action_obj.get("target", "")).lower()
        price = str(action_obj.get("price", "")).strip()
        for pkg in updated.get("packages", []):
            if target in pkg.get("id", "").lower() or target in pkg.get("nameEn", "").lower():
                pkg["price"] = price
                return {
                    "applied": True,
                    "portfolio": updated,
                    "messageAr": f"تم تحديث سعر باقة {pkg.get('nameAr')} إلى {price} {pkg.get('currency', 'EGP')}.",
                    "messageEn": f"Updated {pkg.get('nameEn')} package price to {price} {pkg.get('currency', 'EGP')}.",
                }

    if act == "add_project":
        projects = updated.setdefault("projects", [])
        next_num = f"{len(projects) + 1:02d}"
        title_ar = action_obj.get("titleAr", "مشروع جديد")
        title_en = action_obj.get("titleEn", title_ar)
        cat = action_obj.get("category", "identity")
        cover = uploaded_image_url or "/assets/card-hos.svg"
        slug = re.sub(r"[^a-z0-9]+", "-", title_en.lower()).strip("-") or f"project-{len(projects)+1}"
        new_proj = {
            "id": slug,
            "number": next_num,
            "titleAr": title_ar,
            "titleEn": title_en,
            "category": cat,
            "categoryLabelAr": "سوشيال ميديا" if cat == "social" else "هوية بصرية",
            "categoryLabelEn": "Social Media" if cat == "social" else "Brand Identity",
            "year": "2026",
            "client": title_en,
            "summaryAr": action_obj.get("summaryAr", title_ar),
            "summaryEn": action_obj.get("summaryEn", title_en),
            "deliverablesAr": ["تصميم مخصص"],
            "deliverablesEn": ["Custom Design"],
            "coverImage": cover,
            "gallery": [{"image": cover, "captionAr": title_ar, "captionEn": title_en}],
            "featured": True,
        }
        projects.append(new_proj)
        return {
            "applied": True,
            "portfolio": updated,
            "messageAr": f"تم إضافة مشروع جديد ({title_ar}) برقم {next_num}.",
            "messageEn": f"Added new project ({title_en}) #{next_num}.",
        }

    if act == "update_hero":
        prof = updated.setdefault("profile", {})
        if action_obj.get("heroTitleAr"):
            prof["heroTitleAr"] = action_obj["heroTitleAr"]
        if action_obj.get("heroTitleEn"):
            prof["heroTitleEn"] = action_obj["heroTitleEn"]
        return {
            "applied": True,
            "portfolio": updated,
            "messageAr": "تم تحديث عنوان الهيرو بنجاح.",
            "messageEn": "Hero headline updated.",
        }

    if act == "add_single_item":
        items = updated.setdefault("singleItems", [])
        items.append(
            {
                "id": f"si-{len(items)+1}",
                "nameAr": action_obj.get("nameAr", "عنصر جديد"),
                "nameEn": action_obj.get("nameEn", "New Item"),
                "price": action_obj.get("price", "0 EGP"),
            }
        )
        return {
            "applied": True,
            "portfolio": updated,
            "messageAr": "تمت إضافة العنصر لقائمة أسعار القطعة.",
            "messageEn": "Added item to single-item pricing.",
        }

    return {"applied": False, "portfolio": updated, "messageAr": "", "messageEn": ""}
