"""Tests hors ligne de la résolution du défi « Es-tu un robot ? ».

Lancer : python tests/test_defi.py

Les défis viennent du site (tests/fixtures_defi.py). Le reste vérifie les garde-fous : un
mot inconnu, une forme absente du vocabulaire ou deux candidats trop proches doivent
refuser plutôt que de deviner, et le bot ne doit jamais insister après un refus du site.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for k in ("MIN_RESERVE", "MAX_BID", "DEFI_AUTO"):
    os.environ.pop(k, None)

import wikipick_bot.bot as botmod  # noqa: E402
from fixtures_defi import CASES  # noqa: E402
from wikipick_bot import defi  # noqa: E402
from wikipick_bot.bot import Bot  # noqa: E402
from wikipick_bot.config import Config  # noqa: E402
from wikipick_bot.settings import Secrets, Settings  # noqa: E402
from wikipick_bot.wikipick import ApiError  # noqa: E402


async def no_sleep(_):
    pass


botmod.asyncio.sleep = no_sleep

# Formes absentes du vocabulaire du site : le solveur doit s'abstenir, pas choisir au hasard.
UNKNOWN = {
    "hexagone": "M20 4l14 8v16l-14 8-14-8V12z",
    "losange": "M20 3l15 17-15 17L5 20z",
    "fleche": "M4 18h20V10l12 10-12 10v-8H4z",
    "anneau": "M20 6a14 14 0 100 28 14 14 0 000-28zm0 6a8 8 0 100 16 8 8 0 000-16z",
}


def svg(path, angle=0.0):
    return (f'<svg viewBox="0 0 40 40" aria-hidden="true"><path d="{path}" fill="#40bd8f" '
            f'transform="rotate({angle:g} 20 20)"/></svg>')


class FakeWP:
    def __init__(self, defi_data, refuse=False):
        self.cookie = "ww_app=a; ww_s=b"
        self.defi_data = defi_data
        self.refuse = refuse
        self.me_data = {"packs": 2, "defi": True, "name": "Moi"}
        self.proofs, self.opens, self.defi_calls = [], 0, 0

    def set_cookie(self, c):
        self.cookie = c

    async def me(self):
        return dict(self.me_data)

    async def defi(self):
        self.defi_calls += 1
        return self.defi_data

    async def open_pack(self, proof=None):
        if self.me_data.get("defi"):
            if self.refuse or not proof or proof.get("rep") != self.defi_data["expected"]:
                self.refuse = True
                raise ApiError(403, "Ce n'est pas la bonne forme.")
            self.proofs.append(proof)
            self.me_data["defi"] = False
        self.opens += 1
        return [{"id": 10 + self.opens, "n": "Paris", "r": "R"}]

    async def relancer(self, cid):
        return {}

    async def reveal(self, ids):
        pass

    async def quetes(self):
        return {}


class FakeTG:
    def __init__(self):
        self.sent, self.photos = [], []

    async def send(self, chat, text, buttons=None):
        self.sent.append((text, buttons))

    async def send_photo(self, chat, png, caption="", buttons=None):
        self.photos.append((png, caption, buttons))

    async def edit(self, *a, **k):
        pass

    async def delete(self, *a):
        return True

    async def answer(self, cid, text=""):
        pass

    async def clear_buttons(self, *a):
        pass

    def texts(self):
        return [t for t, _ in self.sent]


def build(tmp, wp):
    d = Path(tmp)
    cfg = Config("x", "ua", "1:t", 555, "", d)
    s, st = Settings(d / "settings.json"), Secrets(d / "secrets.json")
    s.set("quiet_enabled", False)
    tg = FakeTG()
    return Bot(cfg, s, st, wp, tg), tg, s


def test_normalisation():
    assert defi.normalize_text("Clique sur l'étoile") == "clique sur l etoile"
    assert defi.normalize_text("Clique sur le cœur") == "clique sur le coeur"
    assert defi.normalize_text("CLIQUE SUR LA CLÉ !") == "clique sur la cle"
    assert defi.wanted_shape("Clique sur le cœur") == "coeur"
    assert defi.wanted_shape("Clique sur la clé") == "cle"
    assert defi.wanted_shape("Clique sur le carré") == "carre"
    assert defi.wanted_shape("Clique sur la licorne") is None
    assert defi.wanted_shape("") is None
    # la bonne forme est en fin de phrase : un mot-clé en début ne doit pas l'emporter
    assert defi.wanted_shape("Clique sur la lune et non sur la clé") == "cle"


def test_cases():
    for case in CASES:
        index, why = defi.solve(case)
        assert index == case["expected"], (case["consigne"], index, why)
        assert why


def test_refus():
    # une consigne incompréhensible
    assert defi.solve({"consigne": "Clique sur la licorne", "choix": [svg(defi.GLYPHS["cle"])] * 6})[0] is None
    # des formes que le site n'utilise pas : aucune ne doit passer pour la bonne
    for name, path in UNKNOWN.items():
        choix = [svg(p, a) for p, a in zip(UNKNOWN.values(), (-20, -6, 3, 11, 18, 24))]
        index, why = defi.solve({"consigne": "Clique sur la clé", "choix": choix})
        assert index is None, (name, index, why)
        assert "non reconnue" in why, why
    # deux fois la même forme : la réponse est ambiguë, on s'abstient
    twin = [svg(defi.GLYPHS["cle"], a) for a in (-12, 4)] + [svg(defi.GLYPHS["lune"], a) for a in (-3, 7, 15, 21)]
    index, why = defi.solve({"consigne": "Clique sur la clé", "choix": twin})
    assert index is None and "ressemblent" in why, why
    # défi vide ou malformé
    assert defi.solve({"consigne": "Clique sur la clé", "choix": []})[0] is None
    assert defi.solve({"consigne": "Clique sur la clé", "choix": ["pas du svg"]})[0] is None
    assert defi.solve({"consigne": "Clique sur la clé", "choix": [None]})[0] is None


def test_rotation():
    """La rotation est annulée avant comparaison : le même dessin reste reconnu à tout angle."""
    for angle in (-24, -17, -8, 0, 5, 13, 22, 24):
        case = {"consigne": "Clique sur la goutte",
                "choix": [svg(defi.GLYPHS["goutte"], angle)] + [svg(p, -angle) for p in
                                                               (defi.GLYPHS["carre"], defi.GLYPHS["croix"],
                                                                defi.GLYPHS["eclair"], defi.GLYPHS["lune"],
                                                                defi.GLYPHS["triangle"])]}
        index, why = defi.solve(case)
        assert index == 0, (angle, why)


async def test_bot(tmp):
    # --- réglage par défaut : désactivé, le défi reste manuel
    wp = FakeWP(CASES[0])
    bot, tg, s = build(tmp, wp)
    assert s["defi_auto"] is False
    await bot.pack_tick()
    assert wp.opens == 0 and len(tg.photos) == 1          # image envoyée, rien d'ouvert

    # --- activé : le bot répond seul et ouvre le paquet
    wp2 = FakeWP(CASES[0])
    bot2, tg2, s2 = build(tmp, wp2)
    s2.set("defi_auto", True)
    await bot2.pack_tick()
    assert wp2.proofs == [{"defi": CASES[0]["id"], "rep": CASES[0]["expected"]}]
    assert wp2.opens == 1 and tg2.photos == []            # pas d'image : rien à demander
    assert any("résolu tout seul" in t for t in tg2.texts()), tg2.texts()

    # --- défi incompris : repli sur la vérification manuelle, et une seule lecture
    wp3 = FakeWP({"id": "x", "consigne": "Clique sur la licorne", "expected": 0,
                  "choix": [svg(p) for p in defi.GLYPHS.values()]})
    bot3, tg3, s3 = build(tmp, wp3)
    s3.set("defi_auto", True)
    await bot3.pack_tick()
    assert wp3.defi_calls == 1 and wp3.opens == 0 and len(tg3.photos) == 1

    # --- le site refuse la réponse : pas de nouvelle tentative, la main passe à l'utilisateur
    wp4 = FakeWP(CASES[1], refuse=True)
    bot4, tg4, s4 = build(tmp, wp4)
    s4.set("defi_auto", True)
    await bot4.pack_tick()
    assert bot4.defi_auto_failed and wp4.opens == 0
    calls = wp4.defi_calls
    await bot4.pack_tick()                                # deuxième tick : aucune requête de défi
    assert wp4.defi_calls == calls
    assert len(tg4.photos) == 1                            # la vérification manuelle a pris le relais
    # une fois la vérification franchie, le drapeau retombe
    wp4.me_data["defi"] = False
    await bot4.pack_tick()
    assert not bot4.defi_auto_failed

    # --- désactivé : le défi reste manuel, aucune preuve envoyée
    wp5 = FakeWP(CASES[2])
    bot5, tg5, s5 = build(tmp, wp5)
    s5.set("defi_auto", False)
    await bot5.pack_tick()
    assert wp5.opens == 0 and wp5.proofs == [] and len(tg5.photos) == 1

    # --- /defi annonce le mode automatique
    wp6 = FakeWP(CASES[3])
    bot6, tg6, s6 = build(tmp, wp6)
    s6.set("defi_auto", True)
    await bot6.handle_message({"chat": {"id": 555}, "text": "/defi", "message_id": 5})
    assert any("résolution automatique est active" in t for t in tg6.texts())

    # --- /statut montre le mode retenu
    await bot6.handle_message({"chat": {"id": 555}, "text": "/statut", "message_id": 6})
    assert "résolu par le bot" in tg6.texts()[-1]
    s6.set("defi_auto", False)
    await bot6.handle_message({"chat": {"id": 555}, "text": "/statut", "message_id": 7})
    assert "dans Telegram" in tg6.texts()[-1]

    # --- le réglage apparaît dans les rubriques, et /set le change
    assert s6.is_custom("defi_auto") and s6["defi_auto"] is False
    await bot6.handle_message({"chat": {"id": 555}, "text": "/set defi_auto oui", "message_id": 8})
    assert s6["defi_auto"] is True
    text, kb = bot6.setting_view("defi_auto")
    assert "Résolution automatique" in text
    assert all(len(b["callback_data"].encode()) <= 64 for r in kb for b in r)


async def main():
    test_normalisation()
    test_cases()
    test_refus()
    test_rotation()
    with tempfile.TemporaryDirectory() as tmp:
        await test_bot(tmp)
    print("TOUS LES TESTS DU DÉFI PASSENT")


asyncio.run(main())
