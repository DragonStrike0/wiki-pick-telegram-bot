"""Tests hors ligne des fonctions v3 : échanges, alertes, Season Pass, WBC, relance, résumé.
Lancer : python tests/test_features.py"""
import asyncio
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for k in ("MIN_RESERVE", "MAX_BID", "NOTIF_TYPES"):
    os.environ.pop(k, None)

import wikipick_bot.bot as botmod  # noqa: E402
import wikipick_bot.features as featmod  # noqa: E402
from wikipick_bot.bot import Bot  # noqa: E402
from wikipick_bot.config import Config  # noqa: E402
from wikipick_bot.settings import BY_KEY, SPECS, Secrets, Settings  # noqa: E402
from wikipick_bot.wikipick import ApiError  # noqa: E402


async def no_sleep(_):
    pass


botmod.asyncio.sleep = no_sleep
featmod.asyncio.sleep = no_sleep


class FakeTG:
    def __init__(self):
        self.sent, self.edits, self.answers = [], [], []

    async def send(self, chat, text, buttons=None): self.sent.append((text, buttons))
    async def edit(self, chat, mid, text, buttons=None): self.edits.append((text, buttons))
    async def delete(self, chat, mid): return True
    async def answer(self, cid, text=""): self.answers.append(text)
    async def clear_buttons(self, *a): pass
    async def set_commands(self, cmds): pass

    def texts(self):
        return [t for t, _ in self.sent]


class FakeWP:
    def __init__(self):
        self.cookie = "ww_app=a; ww_s=b"
        self.pack = [{"id": 1, "n": "A", "r": "C", "isNew": True}, {"id": 2, "n": "B", "r": "C", "isNew": False}]
        self.received = [{"id": 10, "incoming": True, "from": "Lea", "to": "Moi", "status": "pending",
                          "give": [{"n": "Louvre", "r": "L"}], "take": [{"n": "Chat", "r": "C"}],
                          "giveCoins": 0, "takeCoins": 200, "message": "salut"}]
        self.sent = [{"id": 20, "incoming": False, "from": "Moi", "to": "Tom", "status": "pending",
                      "give": [{"n": "Rome", "r": "R"}], "take": [], "giveCoins": 0, "takeCoins": 50}]
        self.history = []
        self.accepted, self.declined, self.cancelled, self.relanced, self.claimed = [], [], [], [], []
        self.notifs = [{"id": 1, "ntype": "outbid", "text": "ancienne", "link": "auction:5"}]
        self.auction_list = [
            {"id": 100, "card": {"cid": "c1", "n": "Souhaitée", "r": "R"}, "price": 10, "min": 11, "endsAt": 9e9, "seller": "X"},
            {"id": 101, "card": {"cid": "c2", "n": "Mythe", "r": "M"}, "price": 900, "min": 945, "endsAt": 9e9, "seller": "Y"},
            {"id": 102, "card": {"cid": "c3", "n": "Lot"}, "lot": {"n": 3}, "price": 5, "min": 6},
            {"id": 103, "card": {"cid": "c4", "n": "Mienne", "r": "M"}, "mine": True, "price": 5, "min": 6},
        ]

    def set_cookie(self, c): self.cookie = c
    async def me(self): return {"packs": 1, "defi": False, "name": "Moi"}
    async def open_pack(self): return [dict(c) for c in self.pack]
    async def reveal(self, ids): pass

    async def relancer(self, cid):
        self.relanced.append(cid)
        return {"card": {"id": 50, "n": "Relancée", "r": "L"}}

    async def trades(self, box):
        return {"received": self.received, "sent": self.sent, "history": self.history}[box]

    async def trade_accept(self, tid): self.accepted.append(tid); return {}
    async def trade_decline(self, tid): self.declined.append(tid); return {}
    async def trade_cancel(self, tid): self.cancelled.append(tid); return {}
    async def notifications(self): return list(self.notifs)
    async def wishlist_cids(self): return {"c1"}

    async def auctions(self, scope="live", rarities=None, q="", page=0):
        if page:
            return []
        return [a for a in self.auction_list if not rarities or (a["card"].get("r") in rarities)]

    async def raw_get(self, path):
        return {"auction": {"id": 5, "card": {"n": "Z", "r": "L"}, "price": 30, "min": 32, "status": "live"}}

    async def saison(self):
        return {"saison": {"niveaux": 50, "gratuits": [1, 2, 3, 9]},
                "moi": {"niveau": 3, "pris": [1], "abonne": False},
                "niveaux": [{"niveau": 1, "genre": "paquet"}, {"niveau": 2, "genre": "legende"},
                            {"niveau": 3, "genre": "carte", "carte": None}, {"niveau": 4, "genre": "dos"},
                            {"niveau": 9, "genre": "paquet"}]}

    async def saison_prendre(self, n):
        self.claimed.append(("saison", n))
        return {"cards": [{"id": 70, "n": "Or", "r": "L"}] if n == 2 else []}

    async def wbc(self):
        return {"defis": [
            {"code": "ok", "valeur": 5, "cible": 5, "carte": {"n": "Exclu"}, "objectif": "x", "unite": "cartes"},
            {"code": "pas", "valeur": 2, "cible": 5, "carte": {"n": "Pas"}, "objectif": "Ouvre 5", "unite": "paquets"},
            {"code": "pris", "valeur": 5, "cible": 5, "pris": True},
            {"code": "lock", "etat": "bloque", "valeur": 9, "cible": 1},
            {"code": "exp", "expire": True, "valeur": 9, "cible": 1}]}

    async def wbc_prendre(self, code):
        self.claimed.append(("wbc", code))
        return {"card": {"n": "Exclu"}}


def build(tmp):
    d = Path(tmp)
    cfg = Config("x", "ua", "1:t", 555, "", d)
    s, st = Settings(d / "settings.json"), Secrets(d / "secrets.json")
    if not s.is_custom("quiet_enabled"):
        s.set("quiet_enabled", False)  # tests indépendants de l'heure
    wp, tg = FakeWP(), FakeTG()
    return Bot(cfg, s, st, wp, tg), wp, tg, s


def cb(data):
    return {"id": "q", "data": data, "message": {"chat": {"id": 555}, "message_id": 1}}


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        bot, wp, tg, s = build(tmp)

        # --- relance gratuite : paquet 100 % communes -> relance du doublon (id 2)
        cards = await bot.open_one()
        assert wp.relanced == [2], wp.relanced
        assert any(c["n"] == "Relancée" for c in cards)
        assert bot.day["relances"] == 1 and bot.day["packs"] == 1
        assert any("Belle prise" in t and "Relancée" in t for t in tg.texts())   # la relancée (L) est annoncée
        wp.pack = [{"id": 3, "n": "R1", "r": "R"}, {"id": 4, "n": "C1", "r": "C"}]
        await bot.open_one(); assert wp.relanced == [2]                        # pas 100 % communes
        s.set("auto_relance", False); wp.pack = [{"id": 5, "n": "C", "r": "C"}]
        await bot.open_one(); assert wp.relanced == [2]

        # --- échanges : alerte une seule fois, avertissement Wikiki, boutons
        tg.sent.clear()
        await bot.trades_tick(); await bot.trades_tick()
        alerts = [x for x in tg.sent if "te propose un échange" in x[0]]
        assert len(alerts) == 1
        text, kb = alerts[0]
        assert "Louvre" in text and "toi qui donnes 200 Wikiki" in text and "salut" in text
        assert kb[0][0]["callback_data"] == "tr:a:10" and kb[0][1]["callback_data"] == "tr:d:10"
        # accepter -> demande de confirmation, rien avant
        await bot.handle_callback(cb("tr:a:10"))
        assert wp.accepted == [] and "Confirmer l'échange #10" in tg.sent[-1][0]
        await bot.handle_callback(cb(tg.sent[-1][1][0][0]["callback_data"]))
        assert wp.accepted == [10] and "conclu" in tg.sent[-1][0]
        await bot.handle_callback(cb("tr:d:10")); assert wp.declined == [10]
        await bot.handle_callback(cb("tr:c:20")); assert wp.cancelled == [20]
        # proposition envoyée qui disparaît -> statut annoncé
        wp.sent = []; wp.history = [{"id": 20, "incoming": False, "to": "Tom", "status": "accepted"}]
        tg.sent.clear(); await bot.trades_tick()
        assert any("Tom" in t and "acceptée" in t for t in tg.texts())
        # /echanges
        wp.sent = [dict(wp.history[0], status="pending")]
        tg.sent.clear(); await bot.handle_message({"chat": {"id": 555}, "text": "/echanges", "message_id": 3})
        assert "1 reçu(s), 1 envoyé(s)" in tg.sent[0][0] and len(tg.sent) == 3

        # --- notifications : 1er passage silencieux, puis seulement les types choisis
        tg.sent.clear(); await bot.notifs_tick(); assert tg.sent == []
        wp.notifs = [{"id": 2, "ntype": "outbid", "text": "Surenchéri sur Louvre", "link": "auction:5"},
                     {"id": 3, "ntype": "like", "text": "X aime ta prise"},
                     {"id": 4, "ntype": "sold", "text": "Rome vendue 300"}] + wp.notifs
        await bot.notifs_tick(); await bot.notifs_tick()
        assert sorted(tg.texts()) == sorted(["⚠️ Surenchéri sur Louvre", "💰 Rome vendue 300"]), tg.texts()
        outbid = next(x for x in tg.sent if "Surenchéri" in x[0])
        assert outbid[1][0][0]["callback_data"] == "au:5"
        await bot.handle_callback(cb("au:5"))
        assert tg.sent[-1][1][0][0]["callback_data"] == "bid:5:32"

        # --- alertes marché : souhait + mythique, sans lots ni mes ventes, une seule fois
        tg.sent.clear(); await bot.market_tick(); await bot.market_tick()
        t = tg.texts()
        assert len(t) == 2 and "liste de souhaits" in t[0] + t[1] and "Mythique" in t[0] + t[1], t
        s.set("market_alert_max", 500); bot.mem["auctions_seen"] = []
        tg.sent.clear(); await bot.market_tick()
        assert len(tg.sent) == 1 and "Souhaitée" in tg.sent[0][0]               # le mythique à 900 est filtré
        s.set("market_alert_rarities", []); s.set("market_wishlist", False)
        tg.sent.clear(); await bot.market_tick(); assert tg.sent == []

        # --- Season Pass : niveau 2 (gratuit, atteint) pris ; 1 déjà pris ; 3 carte pas prête ; 4 non gratuit ; 9 non atteint
        tg.sent.clear(); got = await bot.saison_tick()
        assert wp.claimed == [("saison", 2)], wp.claimed
        assert "niveau 2" in tg.sent[0][0] and "Or" in tg.sent[0][0]

        # --- WBC : seul le défi réussi et non pris
        wp.claimed.clear(); tg.sent.clear(); await bot.wbc_tick()
        assert wp.claimed == [("wbc", "ok")] and "Exclu" in tg.sent[0][0]
        txt = bot.wbc_progress_text(await wp.wbc())
        assert "▰▰▰▰▱▱▱▱▱▱ 2/5 paquets" in txt and "🔒" in txt and "⌛" in txt

        # --- résumé du soir
        txt = bot.summary_text()
        for needle in ("paquet(s)", "Relances gratuites : 1", "Season Pass", "Niveau 2", "Défis WBC", "Exclu",
                       "Échanges", "Marché", "Rome vendue 300", "Plus belles cartes"):
            assert needle in txt, needle
        s.set("summary_hour", 0); tg.sent.clear()
        await bot.summary_tick(); await bot.summary_tick()
        assert len(tg.sent) == 1 and "Résumé" in tg.sent[0][0]
        assert bot.day["packs"] == 0 and bot.mem["summary_sent"] == datetime.now().strftime("%Y-%m-%d")

        # --- persistance de la mémoire
        bot2, *_ = build(tmp)
        assert bot2.mem["notif_init"] and "id:2" in bot2.mem["notif_seen"] and 100 in bot2.mem["auctions_seen"]

        # --- menu des réglages : chaque vue se construit, callbacks <= 64 octets
        for i in range(5):
            text, kb = bot.section_view(i)
            assert all(len(b["callback_data"].encode()) <= 64 for r in kb for b in r)
        for spec in SPECS:
            text, kb = bot.setting_view(spec.key)
            assert all(len(b["callback_data"].encode()) <= 64 for r in kb for b in r), spec.key
        await bot.handle_callback(cb("s:t:site_notifs:wish"))
        assert "wish" not in s["site_notifs"]
        await bot.handle_callback(cb("s:t:site_notifs:wish"))
        assert "wish" in s["site_notifs"]

        # --- une erreur d'API dans la surveillance ne fait pas planter
        async def boom(box): raise ApiError(500, "panne")
        wp.trades = boom
        try:
            await bot.watch_once()
        except ApiError:
            pass

        # --- v3.1 : un 401 isolé n'est pas une session expirée ; /statut répond toujours
        from wikipick_bot.wikipick import SessionExpired

        async def refuse(*a, **k): raise SessionExpired(401, "réservé")
        wp.saison = refuse
        tg.sent.clear(); bot._alerts.clear()
        try:
            await bot.saison_tick()
        except SessionExpired:
            await bot.session_expired()
        assert tg.sent == [], tg.texts()                       # session valide : pas d'alerte
        async def dead(): raise SessionExpired(401, "Non connecté")
        wp.me = dead
        await bot.session_expired(); await bot.session_expired()
        assert sum("a expiré" in t for t in tg.texts()) == 1  # alerte une seule fois...
        tg.sent.clear()
        await bot.handle_message({"chat": {"id": 555}, "text": "/statut", "message_id": 9})
        await bot.handle_message({"chat": {"id": 555}, "text": "/statut", "message_id": 10})
        assert len(tg.sent) == 2 and all("refuse ta session" in t for t in tg.texts())  # ...mais /statut répond
        # cookie renouvelé par le site -> enregistré
        bot._cookie_renewed("ww_app=a; ww_s=NEUF")
        assert Secrets(Path(tmp) / "secrets.json").cookie == "ww_app=a; ww_s=NEUF"

    print("TOUS LES TESTS v3 PASSENT")


asyncio.run(main())
