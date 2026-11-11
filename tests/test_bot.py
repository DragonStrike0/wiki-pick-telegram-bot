"""Tests hors ligne : faux Wiki-Pick et faux Telegram. Lancer : python tests/test_bot.py"""
import asyncio, json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

for k in list(os.environ):
    if k in ("MIN_RESERVE", "MAX_BID", "NOTIFY_RARITIES"): del os.environ[k]
os.environ["MIN_RESERVE"] = "1"       # valeur de départ depuis le .env
os.environ["MAX_BID"] = "abc"         # invalide -> ignorée

import wikipick_bot.bot as botmod
from wikipick_bot.bot import Bot
from wikipick_bot.config import Config
from wikipick_bot.settings import Secrets, Settings, SPECS, BY_KEY, parse
from wikipick_bot.wikipick import ApiError, SessionExpired

async def no_sleep(_): pass
botmod.asyncio.sleep = no_sleep


class FakeTG:
    def __init__(self): self.sent, self.edits, self.deleted, self.answers = [], [], [], []
    async def send(self, chat, text, buttons=None): self.sent.append((chat, text, buttons))
    async def edit(self, chat, mid, text, buttons=None): self.edits.append((text, buttons))
    async def delete(self, chat, mid): self.deleted.append(mid); return True
    async def answer(self, cid, text=""): self.answers.append(text)
    async def clear_buttons(self, *a): pass
    async def set_commands(self, cmds): self.cmds = cmds


class FakeWP:
    def __init__(self, cookie=""):
        self.cookie = cookie; self.me_data = {"packs": 3, "defi": False, "name": "Alice"}
        self.revealed, self.bids, self.opens = [], [], 0
    def set_cookie(self, c): self.cookie = c
    async def me(self):
        if self.cookie != "ww_app=a; ww_s=b": raise SessionExpired(401, "Non connecté")
        return self.me_data
    async def open_pack(self):
        self.opens += 1
        return [{"id": 1, "n": "Paris", "r": "C"}, {"id": 2, "n": "Napoléon", "r": "L"},
                {"id": 3, "n": "Chat", "r": "R", "sh": True}]
    async def reveal(self, ids): self.revealed += ids
    async def bid(self, i, a): self.bids.append((i, a)); return {}
    async def auctions(self, **k): return [{"id": 7, "n": "Louvre", "r": "L", "price": 100, "min": 105, "endsAt": 9e9}]
    async def serie(self): return {"jour": 2}
    async def relancer(self, cid): return {"card": {"id": 99, "n": "Relancée", "r": "R"}}
    async def bienvenue(self): raise ApiError(400, "x")
    async def quete(self, n): raise ApiError(400, "x")


def build(tmp, env_chat=0, cookie=""):
    d = Path(tmp)
    cfg = Config("x", "ua", "1:t", env_chat, "", d)
    s, st = Settings(d / "settings.json"), Secrets(d / "secrets.json")
    if not s.is_custom("quiet_enabled"):
        s.set("quiet_enabled", False)  # tests indépendants de l'heure
    wp, tg = FakeWP(cookie or st.cookie), FakeTG()
    return Bot(cfg, s, st, wp, tg), wp, tg, s, st


def msg(chat, text, mid=10): return {"chat": {"id": chat}, "text": text, "message_id": mid}


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        bot, wp, tg, s, st = build(tmp)
        # --- valeurs : .env pris en compte, valeur invalide ignorée
        assert s["min_reserve"] == 1 and s["max_bid"] == 0

        # --- appairage
        code = bot.pair_code
        await bot.handle_message(msg(555, "/start 000000" if code != "000000" else "/start 111111"))
        assert bot.owner is None and "pas encore relié" in tg.sent[-1][1]
        await bot.handle_message(msg(555, f"/start {code}"))
        assert bot.owner == 555 and "Dernière étape" in tg.sent[-1][1]
        await bot.handle_message(msg(999, "/statut"))          # un inconnu est ignoré
        assert tg.sent[-1][0] == 555

        # --- sans cookie : alerte, aucune ouverture
        await bot.pack_tick(); assert wp.opens == 0 and "manque ton compte" in tg.sent[-1][1]

        # --- /cookie faux puis bon (message effacé)
        await bot.handle_message(msg(555, "/cookie ww_app=zzz; ww_s=y", mid=20))
        assert 20 in tg.deleted and "ne marche pas" in tg.sent[-1][1] and wp.cookie == ""
        await bot.handle_message(msg(555, "/cookie ww_app=a; ww_s=b", mid=21))
        assert "Compte relié : <b>Alice</b>" in tg.sent[-1][1]
        assert json.loads((Path(tmp) / "secrets.json").read_text())["cookie"] == "ww_app=a; ww_s=b"
        assert oct((Path(tmp) / "secrets.json").stat().st_mode)[-3:] == "600"

        # --- ouverture : 3 paquets, réserve 1 -> 2
        tg.sent.clear(); await bot.pack_tick()
        assert wp.opens == 2 and sum("Belle prise" in t for _, t, _ in tg.sent) == 2
        assert wp.revealed == [2, 3, 2, 3]

        # --- menu réglages : afficher, toggle rareté, valeur preset, reset
        await bot.handle_message(msg(555, "/reglages"))
        from wikipick_bot.settings import SECTIONS
        rows = tg.sent[-1][2]; assert len(rows) == len(SECTIONS) + 1
        assert all(len(b["callback_data"]) <= 64 for r in rows for b in r)
        cb = lambda d: {"id": "q", "data": d, "message": {"chat": {"id": 555}, "message_id": 1}}
        await bot.handle_callback(cb("s:g:0"))
        assert "Paquets" in tg.edits[-1][0] and any("s:s:auto_open" == r[0]["callback_data"] for r in tg.edits[-1][1])
        await bot.handle_callback(cb("s:s:notify_rarities"))
        await bot.handle_callback(cb("s:t:notify_rarities:UR"))
        assert s["notify_rarities"] == ("SO", "MU", "M", "L") and tg.answers[-1] == "Enregistré"
        await bot.handle_callback(cb("s:v:min_reserve:5")); assert s["min_reserve"] == 5
        await bot.handle_callback(cb("s:r:min_reserve")); assert s["min_reserve"] == 1
        await bot.handle_callback(cb("s:v:poll_seconds:5"))   # hors limites
        assert tg.answers[-1].startswith("Refusé") and s["poll_seconds"] == 60
        for spec in SPECS:  # toutes les vues se construisent, callbacks < 64 octets
            text, kb = bot.setting_view(spec.key)
            assert all(len(b["callback_data"].encode()) <= 64 for r in kb for b in r), spec.key

        # --- /set
        await bot.handle_message(msg(555, "/set max_bid 500")); assert s["max_bid"] == 500
        await bot.handle_message(msg(555, "/set max_bid -3")); assert "🚫" in tg.sent[-1][1]
        await bot.handle_message(msg(555, "/set pack_summary oui")); assert s["pack_summary"] is True

        # --- persistance : un nouveau bot relit tout
        bot2, wp2, tg2, s2, st2 = build(tmp)
        assert s2["notify_rarities"] == ("SO", "MU", "M", "L") and s2["max_bid"] == 500
        assert bot2.owner == 555 and wp2.cookie == "ww_app=a; ww_s=b" and bot2.pair_code == ""

        # --- pause persistante
        await bot2.handle_message(msg(555, "/pause"))
        assert Settings(Path(tmp) / "settings.json")["auto_open"] is False
        o = wp2.opens; await bot2.pack_tick(); assert wp2.opens == o

        # --- résumé de paquet quand rien de notable + feed désactivé
        s2.set("auto_open", True); s2.set("notify_rarities", []); s2.set("notify_shiny", False); s2.set("share_feed", False)
        tg2.sent.clear(); await bot2.pack_tick()
        assert all("Paquet ouvert" in t for _, t, _ in tg2.sent) and wp2.revealed == []

        # --- vérification humaine + rappel
        wp2.me_data = {"packs": 3, "defi": True}; s2.set("defi_reminder_h", 1)
        tg2.sent.clear(); await bot2.pack_tick(); await bot2.pack_tick()
        assert len(tg2.sent) == 1
        bot2.defi_last -= 3601; await bot2.pack_tick()
        assert len(tg2.sent) == 2 and "rappel" in tg2.sent[-1][1]

        # --- mise : plafond + confirmation
        tg2.sent.clear()
        await bot2.handle_message(msg(555, "/miser 7 900")); assert "dépasse" in tg2.sent[-1][1]
        await bot2.handle_message(msg(555, "/miser 7 200"))
        tok = tg2.sent[-1][2][0][0]["callback_data"]
        await bot2.handle_callback({"id": "z", "data": tok, "message": {"chat": {"id": 555}, "message_id": 3}})
        assert wp2.bids == [(7, 200)]

        # --- /vendre utilise la durée réglée
        s2.set("sale_duration", "3h")
        await bot2.handle_message(msg(555, "/vendre 5 300")); assert "3h" in tg2.sent[-1][1]

        # --- session expirée pendant une commande
        wp2.cookie = "bad"; await bot2.handle_message(msg(555, "/statut"))
        assert "refuse ta session" in tg2.sent[-1][1]

        # --- appairage : 5 mauvais codes -> nouveau code
        bot3, *_ = build(tempfile.mkdtemp())
        first = bot3.pair_code
        for _ in range(5): await bot3.handle_message(msg(1, "/start 99999x"))
        assert bot3.pair_code != first or first == "99999x"

        # --- commandes du menu Telegram valides
        cmds = [(n, d) for n, _, d in Bot.COMMANDS if d]
        import re
        assert all(re.fullmatch(r"[a-z0-9_]{1,32}", n) for n, _ in cmds)

    # --- .env lu sans Docker, apostrophes retirées
    with tempfile.TemporaryDirectory() as tmp:
        old_cwd = os.getcwd(); os.chdir(tmp)
        Path(".env").write_text("﻿TELEGRAM_TOKEN='12:abc'\nWIKIPICK_COOKIE='ww_app=a; ww_s=b'\n")
        for k in ("TELEGRAM_TOKEN", "WIKIPICK_COOKIE", "DATA_DIR", "STATE_FILE"): os.environ.pop(k, None)
        from wikipick_bot import config
        c = config.load()
        assert c.tg_token == "12:abc" and c.env_cookie == "ww_app=a; ww_s=b"
        os.chdir(old_cwd)
    print("TOUS LES TESTS PASSENT")

asyncio.run(main())
