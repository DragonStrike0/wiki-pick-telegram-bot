"""Configuration fixe, lue au démarrage dans le .env.

Seul TELEGRAM_TOKEN est obligatoire. Tout le reste se règle depuis Telegram.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: str = ".env") -> None:
    """Lit le .env quand le bot est lancé sans Docker (Docker le fournit lui-même)."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


@dataclass(frozen=True)
class Config:
    base_url: str
    user_agent: str
    tg_token: str
    env_chat_id: int
    env_cookie: str
    data_dir: Path


def load() -> Config:
    _load_dotenv()
    token = os.environ.get("TELEGRAM_TOKEN", "").strip().strip("'\"")
    if not token or ":" not in token:
        raise SystemExit(
            "TELEGRAM_TOKEN manquant ou invalide dans le .env.\n"
            "Crée un bot avec @BotFather sur Telegram et colle son token (forme 123456:ABC...)."
        )
    chat_raw = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    try:
        chat_id = int(chat_raw) if chat_raw else 0
    except ValueError:
        raise SystemExit("TELEGRAM_CHAT_ID doit être un nombre (ou laisse-le vide).") from None

    data_dir = os.environ.get("DATA_DIR") or (
        str(Path(os.environ["STATE_FILE"]).parent) if os.environ.get("STATE_FILE") else "data"
    )
    return Config(
        base_url=os.environ.get("WIKIPICK_URL", "https://wiki-pick.com").rstrip("/"),
        user_agent=os.environ.get("USER_AGENT", "wikipick-bot/3.2 (usage personnel)"),
        tg_token=token,
        env_chat_id=chat_id,
        env_cookie=os.environ.get("WIKIPICK_COOKIE", "").strip().strip("'\""),
        data_dir=Path(data_dir),
    )
