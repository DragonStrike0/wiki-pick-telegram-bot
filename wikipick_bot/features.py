"""Fonctions ajoutées en v3 : échanges, alertes (site et marché), Season Pass, défis WBC,
relance gratuite et résumé du soir. Mélangé à la classe Bot (bot.py)."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Any

from .telegram import Keyboard, esc
from .wikipick import (CATS, ORDER, RARITY, TOP, ApiError, SessionExpired, card_cat, card_kind, card_matches,
                       card_rank)

log = logging.getLogger("wikipick")

EMOJI = {"M": "🌌", "L": "🟡", "UR": "🟣", "SR": "🔵", "R": "🟢", "PC": "⚪", "C": "⚫"}
NOTIF_ICON = {"outbid": "⚠️", "won": "🏆", "sold": "💰", "unsold": "📭", "wish": "⭐",
              "fin": "⏱", "friend_request": "👋", "trade": "🔁"}
TRADE_STATUS = {"accepted": "✅ acceptée", "declined": "❌ refusée", "cancelled": "🚫 annulée",
                "canceled": "🚫 annulée", "expired": "⌛ expirée"}
MAX_SEEN = 600


rank = card_rank


def short_card(c: dict[str, Any]) -> str:
    emoji, kind = card_kind(c)
    sh = " ✨" if c.get("sh") and card_cat(c) != "SOU" else ""
    return f"{emoji} {esc(c.get('n', '?'))} <i>({esc(kind)})</i>{sh}"


def remaining(ends: Any) -> str:
    if not isinstance(ends, (int, float)):
        return "?"
    if ends > 1e11:
        ends /= 1000
    s = int(ends - time.time())
    if s <= 0:
        return "terminé"
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    return f"{h}h{m:02d}" if h else f"{m}m{sec:02d}s"


def fresh_day() -> dict[str, Any]:
    return {"since": datetime.now().strftime("%d/%m à %Hh%M"), "packs": 0, "cards": 0, "rar": {}, "shiny": 0, "cats": {},
            "best": [], "relances": 0, "rewards": [], "saison": [], "wbc": [], "trades": [], "market": []}


class Features:
    # ------------------------------------------------------------------ mémoire persistante
    def _load_mem(self) -> None:
        self.mem_path = self.cfg.data_dir / "memory.json"
        try:
            self.mem: dict[str, Any] = json.loads(self.mem_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.mem = {}
        for k, v in (("notif_seen", []), ("auctions_seen", []), ("trades_in", []), ("trades_out", []),
                     ("notif_init", False), ("summary_sent", ""), ("day", None)):
            self.mem.setdefault(k, v)
        if not isinstance(self.mem["day"], dict):
            self.mem["day"] = fresh_day()
        self.last_market = 0.0
        self.last_progress = 0.0

    def _save_mem(self) -> None:
        for k in ("notif_seen", "auctions_seen", "trades_in"):
            self.mem[k] = self.mem[k][-MAX_SEEN:]
        try:
            self.mem_path.parent.mkdir(parents=True, exist_ok=True)
            self.mem_path.write_text(json.dumps(self.mem, ensure_ascii=False), encoding="utf-8")
        except OSError as e:
            log.warning("Mémoire non enregistrée : %s", e)

    @property
    def day(self) -> dict[str, Any]:
        return self.mem["day"]

    def day_cards(self, cards: list[dict[str, Any]], from_pack: bool = True) -> None:
        self.history_add(cards, from_pack)
        d = self.day
        if from_pack:
            d["packs"] += 1
        d["cards"] += len(cards)
        for c in cards:
            r = c.get("r", "?")
            d["rar"][r] = d["rar"].get(r, 0) + 1
            if c.get("sh"):
                d["shiny"] += 1
            if card_cat(c):
                d.setdefault("cats", {})
                d["cats"][card_cat(c)] = d["cats"].get(card_cat(c), 0) + 1
        best = d["best"] + [{"n": c.get("n"), "r": c.get("r"), "sh": bool(c.get("sh")), "cat": card_cat(c)}
                            for c in cards if c.get("r") in TOP or c.get("r") == "UR" or c.get("sh") or card_cat(c)]
        best.sort(key=lambda c: (rank(c), not c["sh"]))
        d["best"] = best[:6]
        self._save_mem()

    def day_note(self, key: str, text: str) -> None:
        self.day[key] = (self.day[key] + [text])[-15:]
        self._save_mem()

    # ------------------------------------------------------------------ relance gratuite
    async def maybe_relance(self, cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Paquet 100 % communes (et sans carte d'événement) : le site offre de relancer une carte."""
        if not self.s["auto_relance"] or not cards:
            return cards
        if not all(c.get("r") == "C" and not c.get("hw") for c in cards):
            return cards
        # Jamais une carte Culte ou Musicale : elle peut être de rareté commune, mais elle est précieuse.
        valid = [c for c in cards if (c.get("id") or 0) > 0 and not card_cat(c)]
        target = next((c for c in valid if c.get("isNew") is False), None) or (valid[0] if valid else None)
        if not target:
            return cards
        try:
            d = await self.wp.relancer(target["id"])
        except SessionExpired:
            raise
        except ApiError as e:
            log.info("Relance refusée : %s", e.message)
            return cards
        new = d.get("card")
        if not isinstance(new, dict):
            return cards
        self.day["relances"] += 1
        log.info("Relance : %s → %s (%s)", target.get("n"), new.get("n"), new.get("r"))
        return [new if c is target else c for c in cards]

    # ------------------------------------------------------------------ échanges
    @staticmethod
    def trade_sides(t: dict[str, Any]) -> tuple[str, list, int, list, int]:
        inc = bool(t.get("incoming"))
        other = t.get("from") if inc else t.get("to")
        give_cards = (t.get("take") if inc else t.get("give")) or []
        get_cards = (t.get("give") if inc else t.get("take")) or []
        give_w = int((t.get("takeCoins") if inc else t.get("giveCoins")) or 0)
        get_w = int((t.get("giveCoins") if inc else t.get("takeCoins")) or 0)
        return str(other or "?"), give_cards, give_w, get_cards, get_w

    def trade_view(self, t: dict[str, Any], title: str = "") -> tuple[str, Keyboard]:
        other, give_cards, give_w, get_cards, get_w = self.trade_sides(t)

        def side(cards: list, w: int) -> str:
            lines = [short_card(c) for c in sorted(cards, key=rank)[:12]]
            if len(cards) > 12:
                lines.append(f"… et {len(cards) - 12} autre(s)")
            if w:
                lines.append(f"🪙 {w} Wikiki")
            return "\n".join(f"  • {x}" for x in lines) or "  • rien"

        inc = bool(t.get("incoming"))
        head = title or (f"🔁 <b>{esc(other)}</b> te propose un échange" if inc
                         else f"🔁 Ta proposition à <b>{esc(other)}</b>")
        text = f"{head} <i>#{t.get('id')}</i>\n\n<b>Tu donnes :</b>\n{side(give_cards, give_w)}\n\n<b>Tu reçois :</b>\n{side(get_cards, get_w)}"
        if t.get("message"):
            text += f"\n\n💬 « {esc(t['message'])} »"
        warn = self.trade_warning(give_w, get_cards, get_w) if inc else ""
        if warn:
            text += f"\n\n{warn}"
        buttons: Keyboard = []
        if t.get("status", "pending") == "pending":
            tid = t.get("id")
            if inc:
                buttons = [[{"text": "✅ Accepter", "callback_data": f"tr:a:{tid}"},
                            {"text": "❌ Refuser", "callback_data": f"tr:d:{tid}"}]]
            else:
                buttons = [[{"text": "🚫 Annuler ma proposition", "callback_data": f"tr:c:{tid}"}]]
        return text, buttons

    @staticmethod
    def trade_warning(give_w: int, get_cards: list, get_w: int) -> str:
        parts = []
        if give_w > 0:
            parts.append(f"c'est <b>toi qui donnes {give_w} Wikiki</b>")
        if not get_cards and not get_w:
            parts.append("<b>tu ne reçois rien</b>")
        return ("⚠️ Attention : dans cet échange, " + ", et ".join(parts) + ". Vérifie bien.") if parts else ""

    async def trades_tick(self) -> None:
        if not self.s["trade_alerts"]:
            return
        received = await self.wp.trades("received")
        seen = set(self.mem["trades_in"])
        for t in received:
            tid = t.get("id")
            if t.get("status", "pending") == "pending" and tid not in seen:
                self.mem["trades_in"].append(tid)
                await self.notify(*self.trade_view(t))
        sent = await self.wp.trades("sent")
        pending_out = [t.get("id") for t in sent if t.get("status", "pending") == "pending"]
        gone = set(self.mem["trades_out"]) - set(pending_out)
        if gone:
            for t in await self.wp.trades("history"):
                if t.get("id") in gone:
                    other = self.trade_sides(t)[0]
                    status = TRADE_STATUS.get(str(t.get("status")), str(t.get("status") or "terminée"))
                    await self.notify(f"🔁 Ta proposition à <b>{esc(other)}</b> a été {status}.")
                    self.day_note("trades", f"Proposition à {other} : {status}")
        self.mem["trades_out"] = pending_out
        self._save_mem()

    async def find_trade(self, tid: int) -> dict[str, Any] | None:
        for box in ("received", "sent"):
            for t in await self.wp.trades(box):
                if t.get("id") == tid:
                    return t
        return None

    async def trade_callback(self, op: str, tid: int) -> str:
        if op == "d":
            await self.wp.trade_decline(tid)
            await self.notify(f"❌ Échange #{tid} refusé.")
            return "Refusé"
        if op == "c":
            await self.wp.trade_cancel(tid)
            await self.notify(f"🚫 Proposition #{tid} annulée.")
            return "Annulée"
        t = await self.find_trade(tid)
        if not t or t.get("status", "pending") != "pending":
            await self.notify(f"Cet échange (#{tid}) n'est plus en attente.")
            return "Plus disponible"
        other, give_cards, give_w, get_cards, get_w = self.trade_sides(t)

        async def run() -> str:
            await self.wp.trade_accept(tid)
            self.day_note("trades", f"Échange accepté avec {other}")
            return f"✅ Échange avec <b>{esc(other)}</b> conclu : les cartes ont changé de main."

        warn = self.trade_warning(give_w, get_cards, get_w)
        await self.notify(f"Confirmer l'échange #{tid} avec <b>{esc(other)}</b> ?\n"
                          f"Tu donnes {len(give_cards)} carte(s){f' + {give_w} Wikiki' if give_w else ''}, "
                          f"tu reçois {len(get_cards)} carte(s){f' + {get_w} Wikiki' if get_w else ''}."
                          + (f"\n\n{warn}" if warn else ""), self.confirm_buttons(run))
        return ""

    async def cmd_echanges(self, args: list[str], msg: dict) -> None:
        received = [t for t in await self.wp.trades("received") if t.get("status", "pending") == "pending"]
        sent = [t for t in await self.wp.trades("sent") if t.get("status", "pending") == "pending"]
        if not received and not sent:
            await self.notify("🔁 Aucun échange en attente.\nPour en proposer un : profil du joueur sur wiki-pick.com → « Proposer un échange ».")
            return
        await self.notify(f"🔁 <b>Échanges en attente</b> : {len(received)} reçu(s), {len(sent)} envoyé(s).")
        for t in (received + sent)[:10]:
            await self.notify(*self.trade_view(t))

    # ------------------------------------------------------------------ notifications du site
    @staticmethod
    def notif_key(n: dict[str, Any]) -> str:
        if n.get("id") is not None:
            return f"id:{n['id']}"
        return f"{n.get('created')}|{n.get('ntype')}|{n.get('text')}"

    async def notifs_tick(self) -> None:
        items = await self.wp.notifications()
        seen = set(self.mem["notif_seen"])
        if not self.mem["notif_init"]:
            # premier passage : on ne renvoie pas tout l'historique
            self.mem["notif_seen"] = [self.notif_key(n) for n in items]
            self.mem["notif_init"] = True
            self._save_mem()
            return
        wanted = set(self.s["site_notifs"])
        for n in reversed(items):  # du plus ancien au plus récent
            key = self.notif_key(n)
            if key in seen:
                continue
            seen.add(key)
            self.mem["notif_seen"].append(key)
            nt = n.get("ntype", "")
            if nt in ("sold", "won", "unsold"):
                self.day_note("market", str(n.get("text", "")))
            if nt not in wanted:
                continue
            buttons = None
            urgent = False
            link = str(n.get("link") or "")
            if link.startswith("auction:") and nt in ("outbid", "wish", "fin"):
                buttons = [[{"text": "🔨 Voir et miser", "callback_data": f"au:{link[8:]}"}]]
                if self.is_quiet() and link[8:].isdigit():
                    urgent = await self.auction_ends_soon(int(link[8:]))
            await self.notify(f"{NOTIF_ICON.get(nt, '🔔')} {esc(n.get('text', ''))}", buttons, urgent=urgent)
        self._save_mem()

    @staticmethod
    def ends_within(ends: Any, seconds: int) -> bool:
        if not isinstance(ends, (int, float)):
            return False
        if ends > 1e11:
            ends /= 1000
        return 0 < ends - time.time() <= seconds

    async def auction_ends_soon(self, auction_id: int) -> bool:
        try:
            d = await self.wp.raw_get(f"/api/auction?id={auction_id}")
        except ApiError:
            return False
        a = d.get("auction") if isinstance(d.get("auction"), dict) else d
        return self.ends_within(a.get("endsAt"), 3600)

    async def auction_callback(self, auction_id: int) -> None:
        d = await self.wp.raw_get(f"/api/auction?id={auction_id}")
        a = d.get("auction") if isinstance(d.get("auction"), dict) else d
        card = a.get("card") or {}
        mn = a.get("min")
        text = (f"🔨 <b>Enchère #{auction_id}</b>\n{short_card(card) if card else esc(a.get('n', '?'))}\n"
                f"Prix actuel : {a.get('price', '?')} Wikiki · mise minimum : {mn if mn is not None else '?'}")
        buttons = [[{"text": f"Miser {int(mn)}", "callback_data": f"bid:{auction_id}:{int(mn)}"}]] \
            if isinstance(mn, (int, float)) and a.get("status", "live") == "live" else None
        await self.notify(text, buttons)

    # ------------------------------------------------------------------ alertes marché
    async def market_tick(self) -> None:
        rar = list(self.s["market_alert_rarities"])
        wish = self.s["market_wishlist"]
        if not rar and not wish:
            return
        cids = await self.wp.wishlist_cids() if wish else set()
        auctions: dict[Any, dict] = {}
        real = [r for r in rar if r not in CATS]          # le site ne filtre que les vraies raretés
        unfiltered = bool(cids) or any(r in CATS for r in rar)
        searches = ([real] if real else []) + ([None] if unfiltered else [])
        for filt in searches:
            for page in range(3):
                items = await self.wp.auctions(scope="live", rarities=filt, page=page)
                for a in items:
                    auctions[a.get("id")] = a
                if len(items) == 0:
                    break
                await asyncio.sleep(1)
        seen = set(self.mem["auctions_seen"])
        cap = self.s["market_alert_max"]
        for aid, a in auctions.items():
            if aid is None or aid in seen or a.get("lot") or a.get("mine") or a.get("status", "live") != "live":
                continue
            card = a.get("card") or {}
            price = a.get("price") or 0
            if cids and str(card.get("cid")) in cids:
                reason = "⭐ <b>Carte de ta liste de souhaits aux enchères</b>"
            elif card_matches(card, rar) and (cap == 0 or price <= cap):
                reason = f"🚨 <b>{esc(card_kind(card)[1])} aux enchères</b>"
            else:
                continue
            seen.add(aid)
            self.mem["auctions_seen"].append(aid)
            mn = a.get("min")
            text = (f"{reason}\n{short_card(card)}\n"
                    f"Prix actuel : {price} Wikiki · mise min : {mn} · fin dans {remaining(a.get('endsAt'))}\n"
                    f"Vendeur : {esc(a.get('seller', '?'))} <i>#{aid}</i>")
            buttons = [[{"text": f"Miser {int(mn)}", "callback_data": f"bid:{aid}:{int(mn)}"}]] \
                if isinstance(mn, (int, float)) else None
            await self.notify(text, buttons, urgent=self.ends_within(a.get("endsAt"), 3600))
        self._save_mem()

    # ------------------------------------------------------------------ Season Pass, WBC
    async def saison_tick(self, manual: bool = False) -> list[str]:
        d = await self.wp.saison()
        moi, sais = d.get("moi") or {}, d.get("saison") or {}
        niveau = int(moi.get("niveau") or 0)
        pris = set(moi.get("pris") or [])
        gratuits = set(sais.get("gratuits") or [])
        abonne = bool(moi.get("abonne"))
        nmax = int(sais.get("niveaux") or 0) or 10**6
        got: list[str] = []
        for x in d.get("niveaux") or []:
            n = x.get("niveau")
            if not isinstance(n, int) or n in pris or niveau < min(n, nmax):
                continue
            if n not in gratuits and not abonne:
                continue
            if x.get("genre") == "carte" and not x.get("carte"):
                continue
            try:
                r = await self.wp.saison_prendre(n)
            except SessionExpired:
                raise
            except ApiError as e:
                log.info("Season Pass niveau %s : %s", n, e.message)
                continue
            cards = r.get("cards") or []
            line = f"🎟 Season Pass niveau {n} récupéré ({esc(x.get('genre', 'récompense'))})"
            if cards:
                self.day_cards(cards, from_pack=False)
                top = [c for c in cards if card_matches(c, self.s["notify_rarities"]) or c.get("sh")]
                if top:
                    line += " :\n" + "\n".join("  • " + short_card(c) for c in sorted(top, key=rank))
            got.append(line)
            self.day_note("saison", f"Niveau {n}")
            await asyncio.sleep(1)
        if got and (manual or self.s["rewards_notify"]):
            await self.notify("\n".join(got))
        return got

    async def wbc_tick(self, manual: bool = False) -> list[str]:
        d = await self.wp.wbc()
        got: list[str] = []
        for p in d.get("defis") or []:
            if p.get("etat") == "bloque" or p.get("pris") or p.get("expire") or not p.get("code"):
                continue
            if (p.get("valeur") or 0) < (p.get("cible") or 1):
                continue
            try:
                r = await self.wp.wbc_prendre(p["code"])
            except SessionExpired:
                raise
            except ApiError as e:
                log.info("WBC %s : %s", p.get("code"), e.message)
                continue
            name = (r.get("card") or {}).get("n") or (p.get("carte") or {}).get("n") or "carte exclusive"
            got.append(f"🌟 Défi WBC réussi : <b>{esc(name)}</b> rejoint ta collection !")
            self.day_note("wbc", str(name))
        if got:
            await self.notify("\n".join(got))
        return got

    def wbc_progress_text(self, d: dict[str, Any]) -> str:
        lines = []
        for p in sorted(d.get("defis") or [], key=lambda x: x.get("ordre", 0)):
            name = esc((p.get("carte") or {}).get("n") or p.get("code") or "?")
            if p.get("pris"):
                lines.append(f"✅ {name} — débloquée")
            elif p.get("expire"):
                lines.append(f"⌛ {name} — défi terminé")
            elif p.get("etat") == "bloque":
                lines.append(f"🔒 {name} — bientôt disponible")
            else:
                v, c = p.get("valeur") or 0, p.get("cible") or 1
                pct = min(100, round(100 * v / c))
                bar = "▰" * (pct // 10) + "▱" * (10 - pct // 10)
                lines.append(f"🎯 {name}\n   {esc(p.get('objectif', ''))}\n   {bar} {v}/{c} {esc(p.get('unite', ''))}")
        return "🏅 <b>Défis WBC</b>\n\n" + ("\n".join(lines) or "Aucun défi en ce moment.")

    async def cmd_wbc(self, args: list[str], msg: dict) -> None:
        got = await self.wbc_tick(manual=True)
        if not got:
            await self.notify(self.wbc_progress_text(await self.wp.wbc()))

    async def cmd_saison(self, args: list[str], msg: dict) -> None:
        if args and args[0].isdigit():
            await self.wp.saison_prendre(int(args[0]))
            await self.notify(f"🎟 Season Pass niveau {args[0]} récupéré.")
            return
        got = await self.saison_tick(manual=True)
        if not got:
            d = await self.wp.saison()
            moi = d.get("moi") or {}
            await self.notify(f"🎟 Season Pass : niveau <b>{moi.get('niveau', '?')}</b>. Rien de nouveau à récupérer.")

    # ------------------------------------------------------------------ résumé du soir
    def summary_text(self) -> str:
        d = self.day
        cats = d.get("cats") or {}
        rar = " · ".join([f"{e} {cats[k]}" for k, e in (("SOU", "📺✨"), ("SO", "📺"), ("MU", "♪")) if cats.get(k)]
                         + [f"{EMOJI[r]} {d['rar'][r]}" for r in ORDER if d["rar"].get(r)])
        out = [f"🌙 <b>Résumé depuis le {esc(d['since'])}</b>", "",
               f"📦 {d['packs']} paquet(s) · {d['cards']} carte(s)" + (f" · ✨ {d['shiny']} chromatique(s)" if d["shiny"] else "")]
        if rar:
            out.append(rar)
        if d["best"]:
            out += ["", "<b>Plus belles cartes :</b>"] + [f"  • {short_card(c)}" for c in d["best"]]
        if d["relances"]:
            out.append(f"\n🎲 Relances gratuites : {d['relances']}")
        for key, title in (("rewards", "🏆 Récompenses"), ("saison", "🎟 Season Pass"), ("wbc", "🌟 Défis WBC"),
                           ("trades", "🔁 Échanges"), ("market", "💰 Marché")):
            if d[key]:
                out += ["", f"<b>{title} :</b>"] + [f"  • {esc(x)}" for x in d[key][-8:]]
        if len(out) <= 4 and not d["packs"]:
            out.append("\nCalme plat aujourd'hui.")
        return "\n".join(out)

    async def summary_tick(self) -> None:
        if not self.s["summary_enabled"]:
            return
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        if now.hour >= self.s["summary_hour"] and self.mem["summary_sent"] != today:
            await self.notify(self.summary_text())
            if now.weekday() == 6 and self.s["weekly_chart"]:
                try:
                    await self.send_chart()
                except Exception as e:  # noqa: BLE001
                    log.warning("Graphique du dimanche : %r", e)
            self.mem["summary_sent"] = today
            self.mem["day"] = fresh_day()
            self._save_mem()

    async def cmd_resume(self, args: list[str], msg: dict) -> None:
        await self.notify(self.summary_text())

    # ------------------------------------------------------------------ boucle de surveillance
    async def watch_once(self) -> None:
        await self.flush_quiet()
        await self.summary_tick()
        if not (self.owner and self.wp.cookie):
            return
        await self.trades_tick()
        await self.notifs_tick()
        now = time.time()
        if now - self.last_market >= self.s["market_scan_min"] * 60:
            self.last_market = now
            await self.market_tick()
        if now - self.last_progress >= 30 * 60:
            self.last_progress = now
            if self.s["auto_saison"]:
                await self.saison_tick()
            if self.s["auto_wbc"]:
                await self.wbc_tick()

    async def watch_loop(self) -> None:
        await asyncio.sleep(20)  # laisse le temps au démarrage
        while True:
            try:
                await self.watch_once()
            except SessionExpired:
                await self.session_expired()
            except ApiError as e:
                log.warning("Surveillance : %s", e.message)
            except Exception:  # noqa: BLE001
                log.exception("Erreur dans watch_loop")
            await asyncio.sleep(60)
