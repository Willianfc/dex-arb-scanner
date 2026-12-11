from __future__ import annotations

import logging

import requests

from config import AppConfig

LOGGER = logging.getLogger("TELEGRAM")


class TelegramAlertClient:
    def __init__(self, settings: AppConfig) -> None:
        self.settings = settings

    def send_telegram_message(self, text: str) -> bool:
        return _send_telegram_message(text, self.settings)


def send_telegram_message(text: str) -> bool:
    from config import load_settings

    settings = load_settings()
    return _send_telegram_message(text, settings)


def _send_telegram_message(text: str, settings: AppConfig) -> bool:
    if not settings.telegram_enabled:
        LOGGER.info("Telegram não configurado; alerta apenas logado localmente")
        LOGGER.info(text)
        return False

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    payload = {
        "chat_id": settings.telegram_chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        response = requests.post(url, json=payload, timeout=15)
        response.raise_for_status()
        return True
    except requests.RequestException as exc:
        LOGGER.error("Falha ao enviar Telegram: %s", exc)
        return False
