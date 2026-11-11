"""Tests hors ligne v3.3 : cartes Culte et Musicale (novembre 2026).
Lancer : python tests/test_sonores.py"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for k in ("MIN_RESERVE", "MAX_BID", "NOTIFY_RARITIES", "MARKET_ALERT_RARITIES"):
    os.environ.pop(k, None)

import wikipick_bot.bot as botmod  # noqa: E402
import wikipick_bot.features as featmod  # noqa: E402
from wikipick_bot import images  # noqa: E402
from wikipick_bot.bot import Bot, card_label  # noqa: E402
from wikipick_bot.config import Config  # noqa: E402
from wikipick_bot.extras import INTERACTIVE  # noqa: E402
from wikipick_bot.settings import BY_KEY, Secrets, Settings, parse  # noqa: E402
from wikipick_bot.wikipick import card_cat, card_kind, card_matches, card_rank, norm_rarity  # noqa: E402


async def no_sleep(_):
    pass


botmod.asyncio.sleep = no_sleep
featmod.asyncio.sleep = no_sleep

CULTE = {"id": 1, "n": "Le Loft", "r": "C", "isNew": False, "perso": {"son": "/perso/0123456789abcdef.mp4"}}
ULTRA = {"id": 2, "n": "Zidane 2006", "r": "R", "sh": True,
         "perso": {"son": "/perso/0123456789abcdef.webm", "chroma": True}}
MUSIC = {"id": 3, "n": "Hymne", "r": "UR", "perso": {"son": "/perso/0123456789abcdef.mp3"}}
COMMON = lambda i, new=True: {"id": 10 + i, "n": f"Commune {i}", "r": "C", "isNew": new}  # noqa: E731


class FakeTG:
    def __init__(self):
        self.sent, self.photos, self.answers = [], [], []

    async def send(self, chat, text, buttons=None): self.sent.append((text, buttons))
    async def send_photo(self, chat, png, caption="", buttons=None): self.photos.append((png, caption))
    async def edit(self, chat, mid, text, buttons=None): self.sent.append((text, buttons))
    async def delete(self, *a): return True
    async def answer(self, cid, text=""): self.answers.append(text)
    async def clear_buttons(self, *a): pass
    async def set_commands(self, cmds): pass

    def texts(self):
        return [t for t, _ in self.sent]


class FakeWP:
    def __init__(self):
        self.cookie = "ww_app=a; ww_s=b"
        self.pack, self.relanced, self.auction_calls = [], [], []

    def set_cookie(self, c): self.cookie = c
    async def me(self): return {"packs": 0, "defi": False, "name": "Moi"}
    async def open_pack(self, proof=None): return [dict(c) for c in self.pack]
    async def reveal(self, ids): pass

    async def relancer(self, cid):
        self.relanced.append(cid)
        return {"card": {"id": 99, "n": "Relancée", "r": "R"}}

    async def wishlist_cids(self): return set()

    async def auctions(self, scope="live", rarities=None, q="", page=0):
        self.auction_calls.append(rarities)
        if page:
            return []
        items = [{"id": 501, "card": dict(CULTE, cid="k1"), "price": 900, "min": 945, "endsAt": 9e9, "seller": "A"},
                 {"id": 502, "card": {"cid": "k2", "n": "Banale", "r": "C"}, "price": 5, "min": 6, "endsAt": 9e9},
                 {"id": 503, "card": dict(MUSIC, cid="k3"), "price": 300, "min": 315, "endsAt": 9e9, "seller": "B"},
                 {"id": 504, "card": {"cid": "k4", "n": "Mytho", "r": "M"}, "price": 2000, "min": 2100, "endsAt": 9e9}]
        if rarities:
            return [a for a in items if a["card"].get("r") in rarities]
        return items

    async def pro_marche(self, *a, **k):
        from wikipick_bot.wikipick import ApiError
        raise ApiError(403, "pro")


def build(tmp):
    d = Path(tmp)
    cfg = Config("x", "ua", "1:t", 555, "", d)
    s, st = Settings(d / "settings.json"), Secrets(d / "secrets.json")
    s.set("quiet_enabled", False)
    wp, tg = FakeWP(), FakeTG()
    return Bot(cfg, s, st, wp, tg), wp, tg, s


async def main():
    # --- détection
    assert card_cat(CULTE) == "SO" and card_cat(ULTRA) == "SOU" and card_cat(MUSIC) == "MU"
    assert card_cat({"r": "L"}) is None and card_cat({"perso": {"son": "x.png"}}) is None
    assert card_cat({"perso": {"son": "/perso/a.MP4?v=2"}}) == "SO"
    assert card_kind(ULTRA) == ("📺✨", "Culte ultra rare") and card_kind({"r": "L"}) == ("🟡", "Légendaire")
    assert card_matches(ULTRA, ["SO"]) and card_matches(MUSIC, ["MU"]) and not card_matches(MUSIC, ["SO"])
    assert card_matches(MUSIC, ["UR"])                                  # garde sa rareté pour les règles
    assert sorted([COMMON(1), MUSIC, {"r": "M"}, CULTE, ULTRA], key=card_rank)[0] is ULTRA
    assert [norm_rarity(x) for x in ("culte", "Musicale", "so", "EX")] == ["SO", "MU", "SO", "UR"]
    assert parse(BY_KEY["notify_rarities"], "musicale M culte") == ("SO", "MU", "M")
    assert "📺 <b>Culte</b> (Commune)" in card_label(CULTE)
    assert "✨chromatique" not in card_label(ULTRA) and "Culte ultra rare" in card_label(ULTRA)

    with tempfile.TemporaryDirectory() as tmp:
        bot, wp, tg, s = build(tmp)
        assert s["notify_rarities"] == ("SO", "MU", "M", "L", "UR")

        # --- relance : jamais la Culte, même si c'est le doublon
        wp.pack = [CULTE, COMMON(1), COMMON(2, new=False)]
        cards = await bot.open_one()
        assert wp.relanced == [12], wp.relanced                         # le doublon ordinaire
        assert any(c["n"] == "Le Loft" for c in cards)
        wp.pack = [CULTE, dict(CULTE, id=5)]                             # que des cartes spéciales
        await bot.open_one(); assert wp.relanced == [12]

        # --- annonces
        assert any("📺 <b>Carte Culte !</b>" in t and "Le Loft" in t for t in tg.texts())
        tg.sent.clear(); wp.pack = [ULTRA, COMMON(3)]
        await bot.open_one()
        assert "CULTE ULTRA RARE" in tg.texts()[-1]
        tg.sent.clear(); wp.pack = [MUSIC, COMMON(4)]
        await bot.open_one()
        assert "♪ <b>Carte Musicale !</b>" in tg.texts()[-1] and "(Exceptionnelle)" in tg.texts()[-1]
        s.set("notify_rarities", ["M"]); tg.sent.clear(); wp.pack = [CULTE, COMMON(5)]
        await bot.open_one(); assert not any("Culte" in t for t in tg.texts())   # décoché = pas d'annonce

        # --- stats, résumé, graphique
        assert bot.stats["cats"] == {"SO": 4, "SOU": 1, "MU": 1}, bot.stats["cats"]
        assert "📺✨ 1 · 📺 4 · ♪ 1" in bot.summary_text(), bot.summary_text()
        assert any(c.get("cat") == "SOU" for c in bot.day["best"]) and "Culte ultra rare" in bot.summary_text()
        token = INTERACTIVE.set(True)
        try:
            await bot.handle_message({"chat": {"id": 555}, "text": "/stats", "message_id": 1})
        finally:
            INTERACTIVE.reset(token)
        assert "📺✨ Culte ultra rare : 1" in tg.texts()[-1] and "♪ Musicale : 1" in tg.texts()[-1]
        if images.IMAGES_OK:
            png = images.render_week(bot.mem["history"])
            assert png[:4] == b"\x89PNG"

        # --- alertes marché : SO repéré sans le demander au site
        s.set("market_alert_rarities", ["SO", "M"]); s.set("market_wishlist", False)
        wp.auction_calls.clear(); tg.sent.clear()
        await bot.market_tick()
        assert ["M"] in wp.auction_calls and None in wp.auction_calls          # jamais « SO » envoyé au site
        assert all(c is None or "SO" not in c for c in wp.auction_calls)
        t = " | ".join(tg.texts())
        assert "Culte aux enchères" in t and "Mythique aux enchères" in t and "Hymne" not in t and "Banale" not in t

        # --- /marche culte
        tg.sent.clear(); token = INTERACTIVE.set(True)
        try:
            await bot.handle_message({"chat": {"id": 555}, "text": "/marche culte", "message_id": 2})
        finally:
            INTERACTIVE.reset(token)
        t = tg.texts()[-1]
        assert "Le Loft" in t and "Banale" not in t and "Hymne" not in t and "Marché · Culte" in t, t

        # --- prix conseillé : pas de médiane de rareté pour une carte sonore
        price, why = await bot.suggest_price({"cid": "zz", "n": "Inconnue", "r": "C",
                                              "perso": {"son": "/perso/x.mp4"}})
        assert price is None

        # --- réglage : bouton Culte / Musicale
        text, kb = bot.setting_view("notify_rarities")
        datas = [b["callback_data"] for row in kb for b in row]
        assert "s:t:notify_rarities:SO" in datas and "s:t:notify_rarities:MU" in datas

    # --- migration : liste personnalisée avant v3.3 -> Culte et Musicale ajoutées une fois
    with tempfile.TemporaryDirectory() as tmp:
        bot, wp, tg, s = build(tmp)
        s.set("notify_rarities", ["L"])
        await bot.migrate_v33()
        assert s["notify_rarities"] == ("SO", "MU", "L") and "cartes sonores" in tg.texts()[-1]
        s.set("notify_rarities", ["L"]); n = len(tg.sent)
        await bot.migrate_v33()
        assert s["notify_rarities"] == ("L",) and len(tg.sent) == n          # une seule fois

    print("TOUS LES TESTS v3.3 PASSENT")


asyncio.run(main())
