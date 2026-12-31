"""Telegram message through the Hermes bot (token from Hermes' config, chat id from config.local.toml)."""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

HERMES_CONFIG = Path.home() / ".hermes" / "config.yaml"


def telegram(cfg: dict, text: str) -> None:
    chat = cfg.get("notify", {}).get("telegram_chat")
    if not chat:
        return
    token = yaml.safe_load(HERMES_CONFIG.read_text())["platforms"]["telegram"]["token"]
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "disable_web_page_preview": "true"}).encode()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=30) as r:
                json.load(r)
            return
        except OSError as e:   # network hiccup: retry, but a missed ping never fails a finished run
            print(f"telegram attempt {attempt + 1} failed: {type(e).__name__}")   # not the URL: it holds the token
            if attempt < 3:
                time.sleep(5 * (attempt + 1))
