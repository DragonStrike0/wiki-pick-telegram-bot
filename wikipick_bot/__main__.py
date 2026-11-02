from __future__ import annotations

import asyncio
import logging

from . import __version__, config
from .bot import Bot
from .settings import Secrets, Settings
from .telegram import Telegram
from .wikipick import WikiPick


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # httpx journalise les URL complètes : celle de Telegram contient le token du bot.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    log = logging.getLogger("wikipick")

    cfg = config.load()
    settings = Settings(cfg.data_dir / "settings.json")
    store = Secrets(cfg.data_dir / "secrets.json")
    cookie = store.cookie or cfg.env_cookie  # un cookie donné par /cookie remplace celui du .env
    log.info("Wiki-Pick bot %s — données dans %s", __version__, cfg.data_dir.resolve())

    wp = WikiPick(cfg.base_url, cookie, cfg.user_agent)
    tg = Telegram(cfg.tg_token)
    try:
        await Bot(cfg, settings, store, wp, tg).run()
    finally:
        await wp.aclose()
        await tg.aclose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
