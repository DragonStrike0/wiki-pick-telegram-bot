"""Tests hors ligne des fonctions v3.2 : défi dans Telegram, heures silencieuses, quêtes,
doublons et vente assistée, historique et graphique. Lancer : python tests/test_extras.py"""
import asyncio
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for k in ("MIN_RESERVE", "MAX_BID"):
    os.environ.pop(k, None)

import wikipick_bot.bot as botmod  # noqa: E402
import wikipick_bot.extras as extmod  # noqa: E402
import wikipick_bot.features as featmod  # noqa: E402
from wikipick_bot import images  # noqa: E402
from wikipick_bot.bot import Bot  # noqa: E402
from wikipick_bot.config import Config  # noqa: E402
from wikipick_bot.extras import INTERACTIVE, nice_price  # noqa: E402
from wikipick_bot.settings import Secrets, Settings  # noqa: E402
from wikipick_bot.wikipick import ApiError  # noqa: E402


async def no_sleep(_):
    pass


botmod.asyncio.sleep = no_sleep
featmod.asyncio.sleep = no_sleep

SVG = '<svg viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="12" fill="#e2852f"/></svg>'


class FakeTG:
    def __init__(self):
        self.sent, self.photos, self.answers = [], [], []

    async def send(self, chat, text, buttons=None): self.sent.append((text, buttons))
    async def send_photo(self, chat, png, caption="", buttons=None): self.photos.append((png, caption, buttons))
    async def edit(self, *a, **k): pass
    async def delete(self, *a): return True
    async def answer(self, cid, text=""): self.answers.append(text)
    async def clear_buttons(self, *a): pass
    async def set_commands(self, cmds): pass

    def texts(self):
        return [t for t, _ in self.sent]


class FakeWP:
    def __init__(self):
        self.cookie = "ww_app=a; ww_s=b"
        self.me_data = {"packs": 2, "defi": True, "name": "Moi"}
        self.opens, self.proofs, self.sales = 0, [], []
        self.good_answer = 4
        self.defis = 0

    def set_cookie(self, c): self.cookie = c
    async def me(self): return dict(self.me_data)
    async def reveal(self, ids): pass

    async def defi(self):
        self.defis += 1
        return {"id": f"d{self.defis}", "consigne": "Clique sur la goutte", "choix": [SVG] * 6}

    async def open_pack(self, proof=None):
        if self.me_data.get("defi"):
            if not proof or proof.get("rep") != self.good_answer:
                raise ApiError(403, "Ce n'est pas la bonne forme.")
            self.proofs.append(proof)
            self.me_data["defi"] = False
        self.opens += 1
        return [{"id": 10 + self.opens, "n": "Paris", "r": "R"}, {"id": 20 + self.opens, "n": "Lyon", "r": "C"}]

    async def relancer(self, cid): return {}

    async def quetes(self):
        return {"quete": {"titre": "Collectionneur", "quoi": "Ouvre 5 paquets", "fait": 3, "cible": 5,
                          "packs": True, "gain": 2},
                "quete2": {"titre": "Riche", "quoi": "Vends une carte", "fait": 1, "cible": 1, "fini": True, "gain": 300},
                "bienvenue": [{"pris": True}, {"pris": False}, {"pris": False}]}

    async def collection_page(self, vue="doublons", page=0):
        champs = ["n", "r", "cid"]
        return {"champs": champs, "pages": 1, "aVendre": [103],
                "lignes": [["Napoléon", "L", "c1", [100, 101, 102], [], {"sh": True}],
                           ["Rome", "R", "c2", [200, 201], []],
                           ["Seule", "C", "c3", [300], []],
                           ["Bloquée", "SR", "c4", [400, 401], [], {"locked": True}],
                           ["Vendue", "UR", "c5", [500, 103], []]]}

    async def pro_marche(self, cid, r, sh=False, hw=False):
        if cid == "c1":
            return {"stats": {"n": 4, "last": 900, "moy": 812}}
        raise ApiError(403, "Réservé à WIKI-PRO")

    async def auctions(self, scope="live", rarities=None, q="", page=0):
        if q == "Rome":
            return [{"id": 1, "card": {"cid": "c2", "n": "Rome"}, "price": 60},
                    {"id": 2, "card": {"cid": "c2"}, "price": 45},
                    {"id": 3, "card": {"cid": "zz"}, "price": 5}]
        if rarities == ["SR"]:
            return [{"card": {}, "price": p} for p in (100, 140, 120, 300)]
        return []

    async def create_auction(self, kid, price, dur):
        self.sales.append((kid, price, dur))
        return {}


def build(tmp):
    d = Path(tmp)
    cfg = Config("x", "ua", "1:t", 555, "", d)
    s, st = Settings(d / "settings.json"), Secrets(d / "secrets.json")
    wp, tg = FakeWP(), FakeTG()
    return Bot(cfg, s, st, wp, tg), wp, tg, s


def cb(data):
    return {"id": "q", "data": data, "message": {"chat": {"id": 555}, "message_id": 1}}


async def interactive(coro):
    token = INTERACTIVE.set(True)
    try:
        return await coro
    finally:
        INTERACTIVE.reset(token)


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        bot, wp, tg, s = build(tmp)
        s.set("quiet_enabled", False)

        # --- défi dans Telegram : image + 6 boutons + « autre défi »
        await bot.pack_tick()
        assert len(tg.photos) == 1, tg.texts()
        png, caption, kb = tg.photos[0]
        assert png[:8] == b"\x89PNG\r\n\x1a\n" and "Clique sur la goutte" in caption
        assert [b["callback_data"] for row in kb for b in row] == [f"df:{i}" for i in range(6)] + ["df:new"]
        await bot.pack_tick()
        assert len(tg.photos) == 1                       # pas de nouvel envoi avant le rappel
        # mauvaise réponse -> message + nouveau défi ; bonne réponse -> paquet ouvert avec la preuve
        await interactive(bot.handle_callback(cb("df:1")))
        assert "pas la bonne forme" in tg.texts()[-1] and len(tg.photos) == 2 and wp.opens == 0
        await interactive(bot.handle_callback(cb("df:4")))
        assert wp.proofs == [{"defi": "d2", "rep": 4}] and wp.opens == 1
        assert "Vérification réussie" in tg.texts()[-1] and not bot.waiting_defi
        await interactive(bot.handle_callback(cb("df:new")))
        assert len(tg.photos) == 3
        # réglage désactivé -> ancien message texte
        wp.me_data["defi"] = True; bot.waiting_defi = False; s.set("defi_telegram", False)
        await bot.pack_tick()
        assert len(tg.photos) == 3 and "Ouvre un paquet toi-même" in tg.texts()[-1]
        s.set("defi_telegram", True)
        # sans paquet : on attend en silence, puis l'image part dès qu'un paquet arrive (bug du 05/11)
        wp.me_data.update(packs=0); bot.waiting_defi = bot.defi_image_sent = False
        n_txt = len(tg.sent)
        await bot.pack_tick(); await bot.pack_tick()
        assert len(tg.photos) == 3 and len(tg.sent) == n_txt          # ni image ni message texte
        wp.me_data.update(packs=1)
        await bot.pack_tick()
        assert len(tg.photos) == 4 and bot.defi_image_sent
        await bot.pack_tick(); assert len(tg.photos) == 4               # pas de doublon
        # résolu sur le site : message de reprise, et le prochain défi repartira en image
        wp.me_data.update(defi=False, packs=0)
        await bot.pack_tick()
        assert "Vérification faite" in tg.texts()[-1] and not bot.defi_image_sent

        # --- heures silencieuses
        s.set("quiet_enabled", True); s.set("quiet_start", 23); s.set("quiet_end", 8)
        assert bot.is_quiet(datetime(2026, 1, 1, 23, 30)) and bot.is_quiet(datetime(2026, 1, 1, 3))
        assert not bot.is_quiet(datetime(2026, 1, 1, 8)) and not bot.is_quiet(datetime(2026, 1, 1, 22, 59))
        s.set("quiet_start", 13); s.set("quiet_end", 15)
        assert bot.is_quiet(datetime(2026, 1, 1, 14)) and not bot.is_quiet(datetime(2026, 1, 1, 15))
        # forcer « c'est la nuit »
        h = datetime.now().hour
        s.set("quiet_start", h); s.set("quiet_end", (h + 1) % 24)
        assert bot.is_quiet()
        tg.sent.clear()
        await bot.notify("Belle prise la nuit")
        await bot.notify("Échange reçu", [[{"text": "✅", "callback_data": "tr:a:1"}]])
        await bot.notify("Surenchère, fin dans 10 min", urgent=True)
        assert tg.texts() == ["Surenchère, fin dans 10 min"]          # seule l'urgence passe
        s.set("quiet_urgent", False); await bot.notify("urgent mais coupé", urgent=True)
        assert len(tg.sent) == 1
        await interactive(bot.notify("réponse à /statut"))
        assert tg.texts()[-1] == "réponse à /statut"                    # une commande répond toujours
        # le défi n'est pas envoyé la nuit
        wp.me_data.update(defi=True, packs=3); bot.waiting_defi = False
        await bot.pack_tick(); assert len(tg.photos) == 4 and not bot.waiting_defi
        wp.me_data.update(defi=False)
        # la file survit à un redémarrage, puis est envoyée au réveil
        bot2, _, tg2, s2 = build(tmp)
        assert len(bot2.mem["quiet_queue"]) == 3
        await bot2.flush_quiet(); assert tg2.sent == []                 # toujours la nuit
        s2.set("quiet_enabled", False)
        await bot2.flush_quiet()
        assert "3 message(s)" in tg2.sent[0][0]
        assert any("Échange reçu" in t and b for t, b in tg2.sent)       # boutons conservés
        assert bot2.mem["quiet_queue"] == []
        s.set("quiet_enabled", False); bot.mem["quiet_queue"] = []

        # --- quêtes dans /statut
        tg.sent.clear()
        await interactive(bot.handle_message({"chat": {"id": 555}, "text": "/statut", "message_id": 5}))
        t = tg.texts()[-1]
        assert "Collectionneur" in t and "▰▰▰▰▰▰▱▱▱▱ 3/5" in t and "2 paquet(s)" in t, t
        assert "🎁 prête" in t and "2 restante(s)" in t

        # --- doublons
        tg.sent.clear()
        await interactive(bot.handle_message({"chat": {"id": 555}, "text": "/doublons", "message_id": 6}))
        text, kb = tg.sent[-1]
        assert "4 carte(s) en double, 5 exemplaire(s) en trop" in text, text
        assert text.index("Napoléon") < text.index("Rome") and "Seule" not in text
        assert "Bloquée ×2 <i>(verrouillées" in text and "Vendue ×2 <i>" in text
        datas = [r[0]["callback_data"] for r in kb]
        assert datas == ["dv:102", "dv:201"], datas                       # jamais le 1er exemplaire
        # vente : prix WIKI-PRO pour Napoléon
        await interactive(bot.handle_callback(cb("dv:102")))
        text, kb = tg.sent[-1]
        assert "810 Wikiki" in text and "4 dernière(s) vente(s)" in text, text
        prices = [b["callback_data"] for b in kb[0]]
        assert prices == ["sv:102:650", "sv:102:810", "sv:102:970"], prices
        await interactive(bot.handle_callback(cb("sv:102:810")))
        assert wp.sales == [(102, 810, "30m")] and "Enchère lancée" in tg.texts()[-1]
        # prix depuis le marché en direct (Rome : 45 le moins cher -> 43)
        price, why = await bot.suggest_price({"cid": "c2", "n": "Rome", "r": "R"})
        assert price == 43 and "45" in why
        # prix médian de la rareté
        price, why = await bot.suggest_price({"cid": "c9", "n": "X", "r": "SR"})
        assert price == 130 and "épiques" in why, why
        # aucune donnée
        price, why = await bot.suggest_price({"cid": "c9", "n": "X", "r": "M"})
        assert price is None
        await interactive(bot.handle_callback(cb("sv:no"))); assert len(wp.sales) == 1
        bot.dup_cache = {}
        await interactive(bot.handle_callback(cb("dv:999"))); assert "périmée" in tg.texts()[-1]

        # --- historique et graphique
        today = date.today().isoformat()
        assert bot.mem["history"][today]["packs"] >= 1 and bot.mem["history"][today]["rar"]["R"] >= 1
        await interactive(bot.handle_message({"chat": {"id": 555}, "text": "/graphique", "message_id": 7}))
        assert tg.photos[-1][0][:4] == b"\x89PNG" and "semaine" in tg.photos[-1][1]
        for i in range(60):
            bot.history_add([], True) if i == 0 else None
            bot.mem["history"][f"2020-01-{i % 28 + 1:02d}-{i}"] = {"packs": 0, "rar": {}}
        bot.history_add([], False)
        assert len(bot.mem["history"]) <= 40

        # --- divers
        assert nice_price(812) == 810 and nice_price(1234) == 1250 and nice_price(43.4) == 43 and nice_price(0.2) == 1
        assert images.IMAGES_OK

    print("TOUS LES TESTS v3.2 PASSENT")


asyncio.run(main())
