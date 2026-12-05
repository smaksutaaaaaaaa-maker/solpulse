"""Post the recap to a Telegram channel or chat via the Bot API."""
from .http import request_json


def send_message(token, chat_id, text, fetch=request_json):
    resp = fetch(
        f"https://api.telegram.org/bot{token}/sendMessage",
        payload={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
    )
    if not resp.get("ok"):
        raise RuntimeError(f"Telegram error: {resp.get('description')}")
    return resp["result"]["message_id"]
