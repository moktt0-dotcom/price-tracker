"""Telegram Bot API and optional SMTP Email alert delivery."""

from __future__ import annotations

import html
import json
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage
from typing import Any

from config import create_ssl_context


def format_drop_telegram_message(
    product: dict[str, Any],
    old_price: float,
    new_price: float,
    reason: str = "Price Drop Detected",
    is_test: bool = False,
) -> str:
    """Build a crisp HTML-formatted Telegram notification."""
    drop_amount = max(0.0, old_price - new_price)
    drop_pct = (drop_amount / old_price * 100.0) if old_price > 0 else 0.0
    title = html.escape(product.get("title", product.get("asin", "Amazon.sa Product")))
    asin = html.escape(product.get("asin", ""))
    url = product.get("url", "https://www.amazon.sa")
    currency = html.escape(product.get("currency", "SAR"))
    target_price = product.get("target_price")

    badge = "🧪 <b>[TEST ALERT]</b> " if is_test else "🚨 "
    lines = [
        f"{badge}<b>{html.escape(reason)}</b>",
        "",
        f"📦 <b>{title}</b>",
        f"🔖 ASIN: <code>{asin}</code>",
        f"💰 Old Price: <s>{currency} {old_price:,.2f}</s>",
        f"🔥 <b>New Price: {currency} {new_price:,.2f}</b>",
        f"📉 Savings: <b>{currency} {drop_amount:,.2f} (-{drop_pct:.2f}%)</b>",
    ]
    if target_price is not None:
        target_hit = "✅ Target reached!" if new_price <= float(target_price) else f"🎯 Target: {currency} {float(target_price):,.2f}"
        lines.append(target_hit)
    lines.extend(["", f"🛒 <a href=\"{html.escape(url)}\">View on Amazon.sa</a>"])
    return "\n".join(lines)


def send_telegram_message(
    bot_token: str,
    chat_id: str,
    html_text: str,
) -> tuple[bool, str]:
    """Send an HTML message via Telegram Bot API."""
    token = (bot_token or "").strip()
    chat = (chat_id or "").strip()
    if not token or not chat:
        return False, "Missing Telegram bot token or chat ID."

    endpoint = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat,
        "text": html_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    try:
        ctx = create_ssl_context()
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, context=ctx, timeout=15.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if resp.status == 200 and data.get("ok"):
                return True, ""
            desc = data.get("description") or f"HTTP {resp.status}"
            if "chat not found" in desc.lower():
                desc = f"{desc} — Open your bot in Telegram (@moktt_bot) and press /start first."
            return False, desc
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode("utf-8"))
            desc = data.get("description") or f"HTTP {exc.code}"
        except Exception:
            desc = f"HTTP {exc.code}"
        if "chat not found" in desc.lower():
            desc = f"{desc} — Open your bot in Telegram (@moktt_bot) and press /start first."
        return False, desc
    except Exception as exc:
        return False, str(exc)


def send_email_alert(
    settings: dict[str, str],
    subject: str,
    body_text: str,
) -> tuple[bool, str]:
    """Send an SMTP email alert when email notifications are configured."""
    host = settings.get("smtp_host", "").strip()
    port = int(settings.get("smtp_port", "587") or 587)
    user = settings.get("smtp_user", "").strip()
    password = settings.get("smtp_password", "").strip()
    email_to = settings.get("email_to", "").strip()
    if not (host and user and password and email_to):
        return False, "SMTP settings incomplete."

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = email_to
    msg.set_content(body_text)

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, ""
    except Exception as exc:
        return False, str(exc)
