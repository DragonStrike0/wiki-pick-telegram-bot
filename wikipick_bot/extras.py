"""Fonctions v3.2 : vérification « Es-tu un robot ? » dans Telegram, heures silencieuses,
quêtes dans /statut, /doublons avec vente assistée, graphique de la semaine.
Mélangé à la classe Bot (bot.py)."""

from __future__ import annotations

import contextvars
import logging
import statistics
import time
from datetime import date, datetime
from typing import Any

from . import images
from .telegram import Keyboard, esc
from .wikipick import RARITY, ApiError, SessionExpired, card_cat, card_kind, card_rank

log = logging.getLogger("wikipick")

# Vrai pendant le traitement d'une commande ou d'un bouton : la réponse n'est jamais retenue.
INTERACTIVE: contextvars.ContextVar[bool] = contextvars.ContextVar("interactive", default=False)

EMOJI = {"M": "🌌", "L": "🟡", "UR": "🟣", "SR": "🔵", "R": "🟢", "PC": "⚪", "C": "⚫"}
MAX_HELD = 60


rank = card_rank


def nice_price(p: float) -> int:
    p = max(1, int(round(p)))
    if p >= 1000:
        return int(round(p / 50) * 50)
    if p >= 100:
        return int(round(p / 10) * 10)
    return p


def bar(done: float, total: float) -> str:
    pct = 0 if total <= 0 else min(100, round(100 * done / total))
    return "▰" * (pct // 10) + "▱" * (10 - pct // 10)


class Extras:
    # ------------------------------------------------------------------ heures silencieuses
    def is_quiet(self, now: datetime | None = None) -> bool:
        if not self.s["quiet_enabled"]:
            return False
        h = (now or datetime.now()).hour
        a, b = self.s["quiet_start"], self.s["quiet_end"]
        if a == b:
            return False
        return a <= h < b if a < b else (h >= a or h < b)

    def should_hold(self, urgent: bool = False) -> bool:
        if INTERACTIVE.get():
            return False
        return self.is_quiet() and not (urgent and self.s["quiet_urgent"])

    def hold(self, text: str, buttons: Keyboard | None) -> None:
        q = self.mem.setdefault("quiet_queue", [])
        q.append({"t": text, "b": buttons, "at": datetime.now().strftime("%Hh%M")})
        self.mem["quiet_queue"] = q[-MAX_HELD:]
        self._save_mem()

    async def flush_quiet(self) -> None:
        q = self.mem.get("quiet_queue") or []
        if not q or self.is_quiet() or not self.owner:
            return
        self.mem["quiet_queue"] = []
        self._save_mem()
        await self.tg.send(self.owner, f"☀️ <b>Pendant le silence</b> : {len(q)} message(s) gardé(s) pour toi.")
        chunk = ""
        for m in q:
            line = f"<i>{m['at']}</i> · {m['t']}"
            if m.get("b"):
                if chunk:
                    await self.tg.send(self.owner, chunk)
                    chunk = ""
                await self.tg.send(self.owner, line, m["b"])
                continue
            if len(chunk) + len(line) > 3500:
                await self.tg.send(self.owner, chunk)
                chunk = ""
            chunk += ("\n\n" if chunk else "") + line
        if chunk:
            await self.tg.send(self.owner, chunk)

    async def notify_photo(self, png: bytes, caption: str, buttons: Keyboard | None = None) -> None:
        if not self.owner:
            return
        try:
            await self.tg.send_photo(self.owner, png, caption, buttons)
        except Exception as e:  # noqa: BLE001
            log.warning("Image non envoyée : %r", e)
            await self.notify(caption, buttons)

    # ------------------------------------------------------------------ vérification « Es-tu un robot ? »
    async def send_defi(self, reminder: bool = False, d: dict[str, Any] | None = None) -> None:
        """Envoie le défi à l'utilisateur. `d` évite de redemander un défi déjà téléchargé."""
        if d is None:
            d = await self.wp.defi()
        choix = d.get("choix") or []
        self.defi_state = {"id": d.get("id"), "n": len(choix), "ts": time.time()}
        nums = [{"text": str(i + 1), "callback_data": f"df:{i}"} for i in range(len(choix))]
        buttons: Keyboard = [nums[i:i + 3] for i in range(0, len(nums), 3)]
        buttons.append([{"text": "🔄 Autre défi", "callback_data": "df:new"}])
        caption = (f"🧩 <b>Es-tu un robot ?</b>{' (rappel)' if reminder else ''}\n"
                   f"Wiki-Pick demande : <b>{esc(d.get('consigne', '?'))}</b>\n"
                   "Touche le numéro de la bonne forme : je transmets ta réponse et j'ouvre le paquet.")
        if images.IMAGES_OK and choix:
            try:
                png = images.render_defi(choix)
            except Exception as e:  # noqa: BLE001
                log.warning("Défi non dessiné : %r", e)
            else:
                await self.notify_photo(png, caption, buttons)
                return
        await self.notify("🧩 <b>Vérification humaine demandée</b>\nJe ne peux pas afficher les formes ici : ouvre un "
                          "paquet toi-même sur wiki-pick.com et réponds au défi, je reprends juste après.")

    async def defi_callback(self, data: str, chat: int, mid: int) -> str:
        await self.tg.clear_buttons(chat, mid)
        if data == "new":
            await self.send_defi()
            return "Nouveau défi"
        st = getattr(self, "defi_state", None)
        if not st or not st.get("id") or time.time() - st.get("ts", 0) > 3600:
            await self.notify("Ce défi n'est plus valable, en voici un nouveau.")
            await self.send_defi()
            return ""
        self.defi_state = None
        try:
            cards = await self.open_one(proof={"defi": st["id"], "rep": int(data)})
        except SessionExpired:
            raise
        except ApiError as e:
            await self.notify(f"❌ {esc(e.message)}")
            await self.send_defi()
            return "Raté, nouvel essai"
        self.waiting_defi = self.defi_image_sent = False
        await self.notify(f"✅ Vérification réussie, paquet ouvert ({len(cards)} cartes). "
                          "Je reprends l'ouverture automatique.")
        return "Bravo !"

    async def cmd_defi(self, args: list[str], msg: dict) -> None:
        me = await self.wp.me()
        if not me.get("defi"):
            await self.notify("✅ Wiki-Pick ne demande pas de vérification en ce moment.")
            return
        if not int(me.get("packs") or 0):
            await self.notify("🧩 Une vérification est demandée, mais il faut au moins un paquet en réserve pour y répondre.")
            return
        if self.s["defi_auto"]:
            await self.notify("🤖 La résolution automatique est active : le bot répond seul quand il est sûr. "
                              "Ci-dessous, la vérification à la main, au cas où.")
        await self.send_defi()

    # ------------------------------------------------------------------ quêtes
    async def quests_text(self) -> str:
        try:
            d = await self.wp.quetes()
        except SessionExpired:
            raise
        except ApiError:
            return ""
        lines = []
        for q in (d.get("quete"), d.get("quete2")):
            if not isinstance(q, dict):
                continue
            fait, cible = q.get("fait") or 0, q.get("cible") or 1
            if q.get("verrou"):
                state = "🔒 après les quêtes de bienvenue"
            elif q.get("pris"):
                state = "✅ réclamée"
            elif q.get("fini"):
                state = "🎁 prête : /recompenses"
            else:
                state = f"{bar(fait, cible)} {fait}/{cible}"
            gain = f"{q.get('gain')} paquet(s)" if q.get("packs") else f"{q.get('gain')} Wikiki"
            lines.append(f"📜 <b>{esc(q.get('titre', 'Quête'))}</b> — {esc(q.get('quoi', ''))}\n   {state} · {gain}")
        bv = d.get("bienvenue") or []
        reste = sum(1 for x in bv if isinstance(x, dict) and not x.get("pris"))
        if reste:
            lines.append(f"🎁 Quêtes de bienvenue : {reste} restante(s)")
        return "\n".join(lines)

    async def cmd_quetes(self, args: list[str], msg: dict) -> None:
        await self.notify(await self.quests_text() or "Aucune quête en ce moment.")

    # ------------------------------------------------------------------ doublons
    async def fetch_doublons(self) -> list[dict[str, Any]]:
        groups: list[dict[str, Any]] = []
        on_sale: set = set()
        for page in range(10):
            d = await self.wp.collection_page("doublons", page)
            champs = d.get("champs") or []
            n = len(champs)
            on_sale |= set(d.get("aVendre") or [])
            lignes = d.get("lignes") or []
            for l in lignes:
                if not isinstance(l, list):
                    continue
                card = {champs[i]: l[i] for i in range(min(n, len(l)))}
                if len(l) > n + 2 and isinstance(l[n + 2], dict):
                    card.update(l[n + 2])
                ids = l[n] if len(l) > n and isinstance(l[n], list) else []
                groups.append({"card": card, "ids": ids})
            if not lignes or page + 1 >= int(d.get("pages") or 1):
                break
        out = []
        for g in groups:
            ids, card = g["ids"], g["card"]
            if len(ids) < 2:
                continue
            locked = set(card.get("verrous") or []) | (set(ids) if card.get("locked") else set())
            free = [i for i in ids[1:] if i not in locked and i not in on_sale]  # on garde toujours le 1er
            out.append({"card": card, "count": len(ids), "free": free})
        out.sort(key=lambda g: (rank(g["card"]), -g["count"]))
        return out

    async def cmd_doublons(self, args: list[str], msg: dict) -> None:
        groups = await self.fetch_doublons()
        if not groups:
            await self.notify("🃏 Aucun doublon pour le moment.")
            return
        extra = sum(g["count"] - 1 for g in groups)
        lines, buttons = [], []
        self.dup_cache = {}
        for g in groups[:30]:
            c = g["card"]
            sh = " ✨" if c.get("sh") else ""
            emoji, kind = card_kind(c)
            special = f" <i>({esc(kind)})</i>" if card_cat(c) else ""
            lines.append(f"{emoji} {esc(c.get('n', '?'))}{special}{sh} ×{g['count']}"
                         + ("" if g["free"] else " <i>(verrouillées ou déjà en vente)</i>"))
            if g["free"] and len(buttons) < 8:
                kid = g["free"][-1]
                self.dup_cache[kid] = c
                buttons.append([{"text": f"💰 Vendre 1 {str(c.get('n', '?'))[:28]}", "callback_data": f"dv:{kid}"}])
        more = f"\n… et {len(groups) - 30} autre(s)" if len(groups) > 30 else ""
        await self.notify(f"🃏 <b>Tes doublons</b> : {len(groups)} carte(s) en double, {extra} exemplaire(s) en trop.\n"
                          "Le bot garde toujours un exemplaire de chaque carte.\n\n" + "\n".join(lines) + more,
                          buttons or None)

    async def suggest_price(self, card: dict[str, Any]) -> tuple[int | None, str]:
        cid, r, name = card.get("cid"), card.get("r"), card.get("n") or ""
        try:  # 1. historique des ventes (WIKI-PRO)
            d = await self.wp.pro_marche(str(cid), str(r or ""), bool(card.get("sh")), bool(card.get("hw")))
            s = d.get("stats") or {}
            val = s.get("moy") or s.get("avg") or s.get("moyenne") or s.get("mean") or s.get("last")
            if s.get("n") and val:
                return nice_price(val), f"moyenne de ses {s['n']} dernière(s) vente(s)"
        except SessionExpired:
            raise
        except ApiError:
            pass
        same = [a for a in await self.wp.auctions(scope="live", q=name)
                if not a.get("lot") and (a.get("card") or {}).get("cid") == cid and a.get("price")]
        if same:
            p = min(a["price"] for a in same)
            return nice_price(p * 0.95), f"juste sous la même carte en vente en ce moment ({p} Wikiki)"
        if r and not card_cat(card):  # le prix d'une rareté ne dit rien d'une Culte / Musicale
            prices = [a["price"] for a in await self.wp.auctions(scope="live", rarities=[r])
                      if not a.get("lot") and a.get("price")]
            if len(prices) >= 3:
                return nice_price(statistics.median(prices)), \
                    f"prix médian des {RARITY.get(r, r).lower()}s en vente ({len(prices)} enchères)"
        return None, ""

    async def dup_sell_callback(self, kid: int) -> None:
        card = (getattr(self, "dup_cache", None) or {}).get(kid)
        if not card:
            await self.notify("Cette liste est périmée : relance /doublons.")
            return
        price, why = await self.suggest_price(card)
        dur = self.s["sale_duration"]
        emoji, kind = card_kind(card)
        name = f"{emoji} <b>{esc(card.get('n', '?'))}</b> ({esc(kind)})"
        if not price:
            await self.notify(f"{name}\nPas assez de ventes pour proposer un prix.\n"
                              f"Choisis-le toi-même : <code>/vendre {kid} PRIX {dur}</code>")
            return
        options = sorted({nice_price(price * 0.8), price, nice_price(price * 1.2)})
        buttons = [[{"text": f"Vendre à {p}", "callback_data": f"sv:{kid}:{p}"} for p in options],
                   [{"text": "❌ Annuler", "callback_data": "sv:no"}]]
        await self.notify(f"Vendre 1 × {name} ?\nPrix de départ conseillé : <b>{price} Wikiki</b> ({why}).\n"
                          f"Durée : {dur} (réglable dans /reglages).\nToucher un prix lance l'enchère.", buttons)

    async def sell_callback(self, rest: str, chat: int, mid: int) -> str:
        await self.tg.clear_buttons(chat, mid)
        if rest == "no":
            return "Annulé"
        kid, _, price = rest.partition(":")
        dur = self.s["sale_duration"]
        await self.wp.create_auction(int(kid), int(price), dur)
        await self.notify(f"✅ Enchère lancée à partir de {price} Wikiki, pour {dur}. Suivi : /mesventes")
        return "En vente"

    # ------------------------------------------------------------------ historique et graphique
    def history_add(self, cards: list[dict[str, Any]], from_pack: bool) -> None:
        h = self.mem.setdefault("history", {})
        e = h.setdefault(date.today().isoformat(), {"packs": 0, "rar": {}})
        if from_pack:
            e["packs"] += 1
        for c in cards:
            r = c.get("r", "?")
            e["rar"][r] = e["rar"].get(r, 0) + 1
            if card_cat(c):
                e.setdefault("cats", {})
                e["cats"][card_cat(c)] = e["cats"].get(card_cat(c), 0) + 1
        for k in sorted(h)[:-40]:
            del h[k]

    async def send_chart(self) -> bool:
        if not images.IMAGES_OK:
            await self.notify("Les images ne sont pas disponibles sur cette installation (Pillow et resvg-py manquants).")
            return False
        png = images.render_week(self.mem.get("history") or {})
        await self.notify_photo(png, "📊 Ta semaine : paquets et cartes obtenues par jour.")
        return True

    async def cmd_graphique(self, args: list[str], msg: dict) -> None:
        await self.send_chart()
