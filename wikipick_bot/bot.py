from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import secrets
import time
from datetime import datetime
from typing import Any, Awaitable, Callable

from . import defi
from .config import Config
from .extras import INTERACTIVE, Extras
from .features import Features
from .settings import BY_KEY, SECTION_ICON, SECTIONS, SPECS, Secrets, Settings, fmt
from .telegram import Keyboard, Telegram, esc
from .wikipick import (ALL_CODES, CATS, ORDER, RARITY, TOP, ApiError, SessionExpired, WikiPick, card_cat,
                       card_kind, card_matches, card_rank, cat_code, norm_rarity)

log = logging.getLogger("wikipick")

EMOJI = {"M": "🌌", "L": "🟡", "UR": "🟣", "SR": "🔵", "R": "🟢", "PC": "⚪", "C": "⚫"}
COOKIE_HOWTO = (
    "<b>Comment récupérer ton cookie</b> (sur ordinateur) :\n"
    "1. Connecte-toi sur wiki-pick.com\n"
    "2. Appuie sur <b>F12</b> → onglet <b>Réseau</b> (Network)\n"
    "3. Recharge la page (F5), clique sur la ligne <b>state</b>\n"
    "4. Dans <b>En-têtes de requête</b>, copie toute la valeur de <b>Cookie</b>\n"
    "5. Envoie ici : <code>/cookie ww_app=…; ww_s=…</code>\n\n"
    "Je supprime ton message tout de suite après l'avoir lu. "
    "Ce cookie donne accès à ton compte : ne le donne à personne d'autre."
)

HELP = """<b>🤖 Wiki-Pick bot — aide</b>

<b>⚙️ Configuration</b>
/reglages — tous les réglages, avec boutons et explications
/cookie — relier (ou re-relier) ton compte Wiki-Pick
/statut — état du bot et de ton compte

<b>📦 Paquets</b>
/ouvrir 3 — ouvrir 3 paquets maintenant
/pause · /reprise — couper / relancer l'ouverture automatique
/stats — bilan de tes ouvertures

<b>💰 Marché</b>
/marche — enchères en direct (raretés réglables)
/marche R SR — recherche ponctuelle par rareté
/mesencheres — enchères où tu as misé
/mesventes — tes cartes en vente
/miser 1234 500 — miser 500 Wikiki sur l'enchère 1234
/vendre 5678 300 1h — vendre la carte 5678, départ 300, durée 1 h

<b>🔁 Échanges et alertes</b>
/echanges — échanges en attente, avec boutons Accepter / Refuser / Annuler
Les alertes (échange reçu, surenchère, carte souhaitée en vente, raretés au marché) se règlent dans /reglages → 🚨 Alertes.

<b>🏆 Récompenses</b>
/recompenses — série, quêtes : tout récupérer maintenant
/saison — Season Pass : récupérer les niveaux atteints
/wbc — défis WBC : progression, et réclamation des cartes gagnées
/resume — le résumé de la journée, à tout moment
/quetes — où tu en es dans tes quêtes
/graphique — l'image de ta semaine

<b>🃏 Collection</b>
/doublons — tes cartes en double, avec un bouton Vendre et un prix conseillé
/defi — répondre à la vérification « Es-tu un robot ? » depuis Telegram

Raretés : M mythique · L légendaire · UR exceptionnelle · SR épique · R rare · PC inhabituelle · C commune.
Toute mise ou vente demande une confirmation par bouton."""


# --------------------------------------------------------------------------- helpers
def card_label(c: dict[str, Any]) -> str:
    emoji, kind = card_kind(c)
    shiny = " ✨chromatique" if c.get("sh") and card_cat(c) != "SOU" else ""
    base = f" ({esc(RARITY.get(c.get('r'), c.get('r')))})" if card_cat(c) and c.get("r") in RARITY else ""
    return f"{emoji} <b>{esc(kind)}</b>{base}{shiny} — {esc(c.get('n', '?'))} <i>(id {c.get('id', '?')})</i>"


def _first(*vals: Any) -> Any:
    for v in vals:
        if v not in (None, "", []):
            return v
    return None


def auction_view(a: dict[str, Any]) -> dict[str, Any]:
    """Extraction tolérante : les noms de champs exacts se vérifient avec /debug."""
    card = a.get("card") if isinstance(a.get("card"), dict) else {}
    cards = a.get("cards") if isinstance(a.get("cards"), list) and a.get("cards") else [{}]
    first = cards[0] if isinstance(cards[0], dict) else {}
    return {
        "id": a.get("id"),
        "name": _first(a.get("n"), a.get("name"), a.get("title"), card.get("n"), first.get("n"), "?"),
        "r": _first(a.get("r"), card.get("r"), first.get("r")),
        "price": a.get("price"),
        "min": _first(a.get("min"), a.get("price")),
        "ends": a.get("endsAt"),
        "leading": bool(a.get("leading")),
    }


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


Action = Callable[[], Awaitable[str]]


class Bot(Extras, Features):
    def __init__(self, cfg: Config, settings: Settings, store: Secrets, wp: WikiPick, tg: Telegram):
        self.cfg = cfg
        self.s = settings
        self.store = store
        self.wp = wp
        self.tg = tg
        self.lock = asyncio.Lock()
        self.defi_last: float = 0.0
        self.waiting_defi = False
        self.defi_image_sent = False
        self.defi_auto_failed = False  # une seule tentative automatique par vérification
        self.last_rewards: float = 0.0
        self.pending: dict[str, tuple[float, Action]] = {}
        self._alerts: dict[str, float] = {}
        self.pair_code = ""
        self.pair_fails = 0
        self.stats_path = cfg.data_dir / "state.json"
        self.stats = self._load_stats()
        self._load_mem()
        self.wp.on_cookie = self._cookie_renewed
        if not self.owner:
            self.new_pair_code()

    # ------------------------------------------------------------------ identité
    @property
    def owner(self) -> int | None:
        return self.cfg.env_chat_id or self.store.owner

    def new_pair_code(self) -> None:
        self.pair_code = f"{secrets.randbelow(1_000_000):06d}"
        self.pair_fails = 0
        bar = "=" * 60
        log.warning(
            "\n%s\n  CODE D'APPAIRAGE : %s\n  Sur Telegram, envoie à ton bot :  /start %s\n%s",
            bar, self.pair_code, self.pair_code, bar,
        )

    # ------------------------------------------------------------------ stats
    def _load_stats(self) -> dict[str, Any]:
        try:
            d = json.loads(self.stats_path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and "opened" in d:
                return d
        except (OSError, ValueError):
            pass
        return {"since": datetime.now().strftime("%d/%m/%Y"), "opened": 0, "cards": 0, "rarities": {}, "shiny": 0,
                "cats": {}}

    def _save_stats(self) -> None:
        try:
            self.stats_path.parent.mkdir(parents=True, exist_ok=True)
            self.stats_path.write_text(json.dumps(self.stats, ensure_ascii=False), encoding="utf-8")
        except OSError as e:
            log.warning("Sauvegarde des stats impossible : %s", e)

    # ------------------------------------------------------------------ notifications
    async def notify(self, text: str, buttons: Keyboard | None = None, urgent: bool = False) -> None:
        if not self.owner:
            return
        if self.should_hold(urgent):  # heures silencieuses : gardé pour le réveil
            self.hold(text, buttons)
            return
        try:
            await self.tg.send(self.owner, text, buttons)
        except Exception as e:  # noqa: BLE001 - une notification ratée ne doit jamais tuer une boucle
            log.warning("Envoi Telegram échoué : %r", e)

    async def alert_once(self, key: str, text: str, cooldown: int = 3600) -> None:
        now = time.time()
        if now - self._alerts.get(key, 0) >= cooldown:
            self._alerts[key] = now
            await self.notify(text)

    # ------------------------------------------------------------------ paquets
    async def open_one(self, proof: dict | None = None) -> list[dict[str, Any]]:
        async with self.lock:
            cards = await (self.wp.open_pack(proof) if proof else self.wp.open_pack())
            cards = await self.maybe_relance(cards)
        self.day_cards(cards)
        self.stats["opened"] += 1
        self.stats["cards"] += len(cards)
        for c in cards:
            r = c.get("r", "?")
            self.stats["rarities"][r] = self.stats["rarities"].get(r, 0) + 1
            if card_cat(c):
                cats = self.stats.setdefault("cats", {})
                cats[card_cat(c)] = cats.get(card_cat(c), 0) + 1
            if c.get("sh"):
                self.stats["shiny"] += 1
        self._save_stats()

        if self.s["share_feed"]:
            # Comme le site après avoir retourné les cartes : annonce des plus belles prises dans le fil.
            ids = [c["id"] for c in cards
                   if (c.get("r") in TOP or c.get("r") == "UR" or c.get("sh")) and (c.get("id") or 0) > 0]
            if ids:
                try:
                    await self.wp.reveal(ids)
                except ApiError as e:
                    log.info("reveler ignoré : %s", e.message)

        notable = [c for c in cards if card_matches(c, self.s["notify_rarities"])
                   or (c.get("sh") and self.s["notify_shiny"])]
        key = card_rank
        if notable:
            lines = "\n".join(card_label(c) for c in sorted(notable, key=key))
            cats = {card_cat(c) for c in notable}
            head = ("🚨📺✨ <b>CULTE ULTRA RARE !</b>" if "SOU" in cats else
                    "📺 <b>Carte Culte !</b>" if "SO" in cats else
                    "♪ <b>Carte Musicale !</b>" if "MU" in cats else "🎴 <b>Belle prise !</b>")
            await self.notify(f"{head}\n{lines}")
        elif self.s["pack_summary"] and cards:
            lines = "\n".join(card_label(c) for c in sorted(cards, key=key))
            await self.notify(f"📦 Paquet ouvert :\n{lines}")
        return cards

    async def auto_defi(self) -> tuple[bool, dict[str, Any] | None]:
        """Répond au défi « Es-tu un robot ? » sans passer par Telegram.

        Renvoie (résolu, défi). « résolu » vaut vrai quand la vérification est franchie et le
        paquet ouvert. Sinon le défi déjà téléchargé est rendu à l'appelant, pour qu'il n'ait
        pas à le redemander avant de l'afficher. Un refus du site n'est jamais rejoué tout
        seul : insister sur un captcha est le meilleur moyen de se faire remarquer.
        """
        try:
            d = await self.wp.defi()
        except SessionExpired:
            raise
        except ApiError as e:
            log.info("Défi illisible (%s) : vérification manuelle.", e.message)
            return False, None
        index, why = defi.solve(d)
        log.info("Défi : %s -> %s", defi.describe(d), why)
        if index is None:
            return False, d
        try:
            cards = await self.open_one(proof={"defi": d.get("id"), "rep": index})
        except SessionExpired:
            raise
        except ApiError as e:
            log.warning("Défi résolu (%s) mais refusé par le site : %s", why, e.message)
            self.defi_auto_failed = True
            return False, d
        self.waiting_defi = self.defi_image_sent = False
        await self.notify(f"🧩 Défi « Es-tu un robot ? » résolu tout seul ({esc(why)}), "
                          f"paquet ouvert ({len(cards)} cartes).")
        return True, None

    async def _pause_between(self) -> None:
        d = self.s["pack_delay"]
        await asyncio.sleep(random.uniform(d * 0.7, d * 1.5))

    async def pack_tick(self) -> None:
        if not self.owner:
            return
        if not self.wp.cookie:
            await self.alert_once("nocookie", "🔑 Il me manque ton compte Wiki-Pick.\n\n" + COOKIE_HOWTO, 6 * 3600)
            return
        if not self.s["auto_open"]:
            return
        me = await self.wp.me()

        if me.get("defi"):
            # Vérification « Es-tu un robot ? » exigée par le site : c'est à toi de la passer.
            now = time.time()
            remind = self.s["defi_reminder_h"]
            packs = int(me.get("packs") or 0)
            # Réglage « Résolution automatique » : le bot répond lui-même quand il est sûr.
            # Une seule tentative par vérification : si le site refuse, on rend la main pour de bon.
            prefetched = None
            if self.s["defi_auto"] and not self.defi_auto_failed and packs:
                solved, prefetched = await self.auto_defi()
                if solved:
                    return
            if self.s["defi_telegram"]:
                # On ne répond au défi qu'en ouvrant un paquet : sans paquet, on attend le prochain
                # (le site pose souvent la question juste avant qu'il arrive) au lieu d'envoyer le
                # message « ouvre-le toi-même ».
                if packs == 0:
                    return
                due = not self.defi_image_sent or (remind and now - self.defi_last >= remind * 3600)
                if not due or self.should_hold():  # la nuit, on attend le réveil
                    return
                try:
                    await self.send_defi(reminder=self.defi_image_sent, d=prefetched)
                    self.defi_image_sent = self.waiting_defi = True
                    self.defi_last = now
                    return
                except SessionExpired:
                    raise
                except Exception as e:  # noqa: BLE001
                    log.warning("Défi non relayé, message texte à la place : %r", e)
            due = not self.waiting_defi or (remind and now - self.defi_last >= remind * 3600)
            if due and not self.should_hold():  # la nuit, on attend le réveil
                again = " (rappel)" if self.waiting_defi else ""
                self.waiting_defi, self.defi_last = True, now
                await self.notify(
                    f"🧩 <b>Vérification humaine demandée{again}</b>\n"
                    "Wiki-Pick veut vérifier que tu n'es pas un robot. Ouvre un paquet toi-même sur "
                    "wiki-pick.com et réponds au petit défi : je reprends tout seul juste après."
                )
            return
        if self.waiting_defi:
            self.waiting_defi = self.defi_image_sent = False
            await self.notify("▶️ Vérification faite, je reprends l'ouverture automatique.")
        self.defi_auto_failed = False  # vérification franchie : la suivante retentera toute seule

        to_open = min(max(0, int(me.get("packs") or 0) - self.s["min_reserve"]), self.s["max_per_cycle"])
        for i in range(to_open):
            try:
                await self.open_one()
            except SessionExpired:
                raise
            except ApiError as e:
                await self.alert_once(f"open:{e.message}", f"⚠️ Ouverture impossible : {esc(e.message)}", 1800)
                return
            if i < to_open - 1:
                await self._pause_between()

    def _cookie_renewed(self, cookie: str) -> None:
        self.store.cookie = cookie
        try:
            self.store.save()
            log.info("Cookie renouvelé par le site et enregistré.")
        except OSError as e:
            log.warning("Cookie renouvelé mais non enregistré : %s", e)

    async def session_really_expired(self) -> bool:
        """Un appel refusé (401) ne veut pas forcément dire session expirée : on vérifie avec /api/state."""
        if not self.wp.cookie:
            return True
        try:
            await self.wp.me()
            return False
        except SessionExpired:
            return True
        except ApiError:
            return False  # site injoignable : on ne conclut rien

    async def session_expired(self) -> None:
        if not await self.session_really_expired():
            log.warning("Un appel a été refusé (401) mais la session est valide : alerte ignorée.")
            return
        await self.alert_once(
            "session",
            "🔒 <b>Ta session Wiki-Pick a expiré</b> (ou le cookie est invalide).\n"
            "Je suis en pause jusqu'à ce que tu m'envoies un nouveau cookie.\n\n" + COOKIE_HOWTO,
            6 * 3600,
        )

    async def pack_loop(self) -> None:
        while True:
            try:
                await self.pack_tick()
            except SessionExpired:
                await self.session_expired()
            except ApiError as e:
                log.warning("API : %s", e.message)
                await self.alert_once(f"api:{e.message}", f"⚠️ Wiki-Pick : {esc(e.message)}", 1800)
            except Exception:  # noqa: BLE001
                log.exception("Erreur inattendue dans pack_loop")
            await asyncio.sleep(self.s["poll_seconds"])

    # ------------------------------------------------------------------ récompenses
    async def claim_all(self) -> list[str]:
        got: list[str] = []

        async def attempt(fn: Callable[[], Awaitable[dict]], fmt_ok: Callable[[dict], str]) -> None:
            try:
                got.append(fmt_ok(await fn()))
            except SessionExpired:
                raise
            except ApiError:
                pass  # rien à récupérer pour l'instant

        await attempt(self.wp.serie, lambda d: f"🔥 Série de connexion : jour {d.get('jour', '?')}")
        await attempt(self.wp.bienvenue, lambda d: f"🎁 Bienvenue : {esc(', '.join(d.get('titres') or []) or 'quêtes')} (+{d.get('gain', '?')} Wikiki)")
        for n in (1, 2):
            await attempt(
                lambda n=n: self.wp.quete(n),
                lambda d: f"✅ Quête « {esc(d.get('titre', '?'))} » : "
                          + (f"{d.get('gain')} paquet(s)" if d.get("packs") else f"+{d.get('gain')} Wikiki"),
            )
        return got

    async def rewards_loop(self) -> None:
        while True:
            try:
                due = time.time() - self.last_rewards >= self.s["rewards_interval_h"] * 3600
                if self.owner and self.wp.cookie and self.s["auto_rewards"] and due:
                    self.last_rewards = time.time()
                    got = await self.claim_all()
                    for line in got:
                        self.day_note("rewards", re.sub(r"<[^>]+>", "", line))
                    if got and self.s["rewards_notify"]:
                        await self.notify("🏆 <b>Récompenses récupérées</b>\n" + "\n".join(got))
            except SessionExpired:
                await self.session_expired()
            except Exception:  # noqa: BLE001
                log.exception("Erreur dans rewards_loop")
            await asyncio.sleep(60)

    # ------------------------------------------------------------------ confirmations
    def confirm_buttons(self, action: Action) -> Keyboard:
        token = secrets.token_hex(4)
        now = time.time()
        self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
        self.pending[token] = (now + 300, action)
        return [[{"text": "✅ Confirmer", "callback_data": f"ok:{token}"},
                 {"text": "❌ Annuler", "callback_data": f"no:{token}"}]]

    async def propose_bid(self, auction_id: int, amount: int) -> None:
        cap = self.s["max_bid"]
        if cap <= 0:
            await self.notify("🚫 Les mises sont bloquées. Choisis un plafond dans /reglages → 💰 Plafond de mise.")
            return
        if amount > cap:
            await self.notify(f"🚫 {amount} Wikiki dépasse ton plafond de {cap}. Modifiable dans /reglages.")
            return

        async def run() -> str:
            r = await self.wp.bid(auction_id, amount)
            extra = " Le chrono repart à 1 minute." if r.get("extended") else ""
            return f"✅ Mise de {amount} Wikiki placée sur l'enchère {auction_id}.{extra}"

        await self.notify(f"Miser <b>{amount} Wikiki</b> sur l'enchère <b>{auction_id}</b> ?", self.confirm_buttons(run))

    # ------------------------------------------------------------------ menu des réglages
    def settings_menu(self) -> tuple[str, Keyboard]:
        rows: Keyboard = []
        for i, section in enumerate(SECTIONS):
            n = sum(1 for s in SPECS if s.section == section)
            custom = sum(1 for s in SPECS if s.section == section and self.s.is_custom(s.key))
            rows.append([{"text": f"{SECTION_ICON[section]} {section} ({n} réglages{f', {custom} perso' if custom else ''})",
                          "callback_data": f"s:g:{i}"}])
        rows.append([{"text": "✖️ Fermer", "callback_data": "s:x"}])
        text = ("⚙️ <b>Réglages</b>\nChoisis une rubrique, puis touche un réglage pour voir à quoi il sert et le modifier.\n"
                "Tout est enregistré et conservé après un redémarrage.")
        return text, rows

    def section_view(self, i: int) -> tuple[str, Keyboard]:
        section = SECTIONS[i]
        rows: Keyboard = []
        for spec in (s for s in SPECS if s.section == section):
            star = " •" if self.s.is_custom(spec.key) else ""
            rows.append([{"text": f"{spec.label} : {fmt(spec, self.s[spec.key])}{star}"[:60],
                          "callback_data": f"s:s:{spec.key}"}])
        rows.append([{"text": "⬅️ Rubriques", "callback_data": "s:m"}, {"text": "✖️ Fermer", "callback_data": "s:x"}])
        text = (f"{SECTION_ICON[section]} <b>{section}</b>\nTouche un réglage pour le modifier.\n"
                "Un point • indique un réglage que tu as personnalisé.")
        return text, rows

    def setting_view(self, key: str, note: str = "") -> tuple[str, Keyboard]:
        spec = BY_KEY[key]
        cur = self.s[key]
        text = (f"{SECTION_ICON[spec.section]} <b>{esc(spec.label)}</b>\n\n{esc(spec.help)}\n\n"
                f"Valeur actuelle : <b>{esc(fmt(spec, cur))}</b>\n"
                f"Par défaut : {esc(fmt(spec, self.s.base(key)))}")
        rows: Keyboard = []
        if spec.kind == "bool":
            rows.append([
                {"text": ("● " if cur else "") + "✅ Activer", "callback_data": f"s:v:{key}:1"},
                {"text": ("● " if not cur else "") + "❌ Désactiver", "callback_data": f"s:v:{key}:0"},
            ])
        elif spec.kind in ("int", "choice"):
            btns = [{"text": ("● " if p == cur else "") + fmt(spec, p).replace(" (mises bloquées)", ""),
                     "callback_data": f"s:v:{key}:{p}"} for p in spec.presets]
            rows += [btns[i:i + 3] for i in range(0, len(btns), 3)]
            if spec.kind == "int":
                text += f"\n\nAutre valeur ({spec.min} à {spec.max}) : envoie <code>/set {key} 42</code>"
        elif spec.kind in ("rarities", "multi"):
            opts = [(r, RARITY[r]) for r in ALL_CODES] if spec.kind == "rarities" else list(spec.options)
            btns = [{"text": ("✅ " if c in cur else "▫️ ") + label, "callback_data": f"s:t:{key}:{c}"} for c, label in opts]
            rows += [btns[i:i + 2] for i in range(0, len(btns), 2)]
        rows.append([{"text": "↩️ Valeur par défaut", "callback_data": f"s:r:{key}"},
                     {"text": "⬅️ Retour", "callback_data": f"s:g:{SECTIONS.index(spec.section)}"}])
        if note:
            text += f"\n\n{note}"
        return text, rows

    async def settings_callback(self, data: str, chat: int, mid: int) -> str:
        parts = data.split(":")
        op = parts[1] if len(parts) > 1 else ""
        key = parts[2] if len(parts) > 2 else ""
        if op == "x":
            await self.tg.edit(chat, mid, "⚙️ Réglages enregistrés. /reglages pour y revenir.")
            return "Fermé"
        if op == "g" and key.isdigit() and int(key) < len(SECTIONS):
            await self.tg.edit(chat, mid, *self.section_view(int(key)))
            return ""
        if op == "m" or key not in BY_KEY:
            await self.tg.edit(chat, mid, *self.settings_menu())
            return ""
        toast = ""
        try:
            if op == "v":
                self.s.set(key, parts[3])
                toast = "Enregistré"
            elif op == "t":
                cur = set(self.s[key])
                cur ^= {parts[3]}
                self.s.set(key, list(cur))
                toast = "Enregistré"
            elif op == "r":
                self.s.reset(key)
                toast = "Valeur par défaut remise"
        except (ValueError, IndexError) as e:
            toast = f"Refusé : {e}"
        await self.tg.edit(chat, mid, *self.setting_view(key))
        return toast

    # ------------------------------------------------------------------ commandes
    async def cmd_reglages(self, args: list[str], msg: dict) -> None:
        await self.notify(*self.settings_menu())

    async def cmd_set(self, args: list[str], msg: dict) -> None:
        if not args or args[0] not in BY_KEY:
            keys = "\n".join(f"<code>{s.key}</code> — {esc(s.label)}" for s in SPECS)
            await self.notify(f"Usage : <code>/set nom valeur</code>\n\n{keys}\n\nPlus simple : /reglages")
            return
        spec = BY_KEY[args[0]]
        if len(args) < 2:
            await self.notify(*self.setting_view(spec.key))
            return
        try:
            val = self.s.set(spec.key, " ".join(args[1:]))
        except ValueError as e:
            await self.notify(f"🚫 {esc(spec.label)} : {esc(e)}")
            return
        await self.notify(f"✅ {esc(spec.label)} : <b>{esc(fmt(spec, val))}</b>")

    async def cmd_cookie(self, args: list[str], msg: dict) -> None:
        if not args:
            await self.notify(COOKIE_HOWTO)
            return
        deleted = await self.tg.delete(msg["chat"]["id"], msg.get("message_id", 0))
        warn = "" if deleted else "\n⚠️ Je n'ai pas pu effacer ton message : supprime-le toi-même."
        cookie = " ".join(args)
        if "=" not in cookie:
            await self.notify("🚫 Ça ne ressemble pas à un cookie (il doit contenir ww_app=… et ww_s=…)." + warn)
            return
        old = self.wp.cookie
        self.wp.set_cookie(cookie)
        try:
            me = await self.wp.me()
        except ApiError as e:
            self.wp.set_cookie(old)
            await self.notify(f"🚫 Ce cookie ne marche pas ({esc(e.message)}). Recopie-le en entier.{warn}")
            return
        self.store.cookie = self.wp.cookie  # peut déjà avoir été renouvelé par le site
        self.store.save()
        self._alerts.pop("session", None)
        self._alerts.pop("nocookie", None)
        name = me.get("name") or me.get("pseudo") or "?"
        await self.notify(
            f"✅ Compte relié : <b>{esc(name)}</b> · {me.get('packs', '?')} paquet(s) en réserve.{warn}\n\n"
            "Je commence à travailler. Jette un œil à /reglages pour tout ajuster."
        )

    async def cmd_statut(self, args: list[str], msg: dict) -> None:
        if not self.wp.cookie:
            await self.notify("🔑 Aucun compte Wiki-Pick relié.\n\n" + COOKIE_HOWTO)
            return
        me = await self.wp.me()
        if not self.s["auto_open"]:
            etat = "⏸ ouverture auto coupée"
        elif me.get("defi"):
            etat = "🧩 attend ta vérification : /defi" if not self.s["defi_auto"] else "🧩 vérification en cours"
        else:
            etat = "▶️ actif"
        await self.notify(
            f"<b>Statut</b> : {etat}\n"
            f"Compte : <b>{esc(me.get('name') or '?')}</b>\n"
            f"Paquets en réserve : <b>{me.get('packs', '?')}</b> (j'en garde {self.s['min_reserve']})\n"
            f"Annonces : {esc(fmt(BY_KEY['notify_rarities'], self.s['notify_rarities']))}\n"
            f"Récompenses auto : {fmt(BY_KEY['auto_rewards'], self.s['auto_rewards'])}\n"
            f"Plafond de mise : {esc(fmt(BY_KEY['max_bid'], self.s['max_bid']))}\n"
            f"Défi anti-robot : {'🤖 résolu par le bot' if self.s['defi_auto'] else '🧩 dans Telegram'}\n"
            + (f"🌙 Heures silencieuses : {self.s['quiet_start']} h → {self.s['quiet_end']} h\n"
               if self.s["quiet_enabled"] else "")
            + (f"\n{quests}\n" if (quests := await self.quests_text()) else "")
            + "\nModifier : /reglages"
        )

    async def cmd_pause(self, args: list[str], msg: dict) -> None:
        self.s.set("auto_open", False)
        await self.notify("⏸ Ouverture automatique coupée (même après un redémarrage). /reprise pour relancer.")

    async def cmd_reprise(self, args: list[str], msg: dict) -> None:
        self.s.set("auto_open", True)
        await self.notify("▶️ Ouverture automatique relancée.")

    async def cmd_ouvrir(self, args: list[str], msg: dict) -> None:
        n = int(args[0]) if args and args[0].isdigit() else 1
        n = max(1, min(n, 20))
        me = await self.wp.me()
        if me.get("defi"):
            await self.notify("🧩 Le site demande une vérification humaine : ouvre un paquet toi-même d'abord.")
            return
        opened = 0
        for i in range(n):
            try:
                await self.open_one()
                opened += 1
            except SessionExpired:
                raise
            except ApiError as e:
                await self.notify(f"⚠️ Arrêt après {opened} paquet(s) : {esc(e.message)}")
                return
            if i < n - 1:
                await self._pause_between()
        await self.notify(f"📦 {opened} paquet(s) ouvert(s).")

    async def cmd_stats(self, args: list[str], msg: dict) -> None:
        s = self.stats
        total = s["cards"] or 1
        lines = [f"{EMOJI[r]} {RARITY[r]} : {s['rarities'].get(r, 0)} ({s['rarities'].get(r, 0) * 100 / total:.1f} %)"
                 for r in ORDER if s["rarities"].get(r)]
        cats = s.get("cats") or {}
        special = [f"{e} {n} : {cats[k]}" for k, e, n in (("SOU", "📺✨", "Culte ultra rare"), ("SO", "📺", "Culte"),
                                                          ("MU", "♪", "Musicale")) if cats.get(k)]
        if special:
            lines = special + lines
        await self.notify(
            f"📊 <b>Stats depuis le {esc(s['since'])}</b>\n"
            f"Paquets : {s['opened']} · cartes : {s['cards']} · chromatiques : {s['shiny']}\n\n"
            + ("\n".join(lines) or "Aucune carte pour l'instant.")
        )

    async def _list_auctions(self, scope: str, rarities: list[str] | None, title: str, bid_buttons: bool) -> None:
        cats = [r for r in (rarities or []) if r in CATS]
        real = [r for r in (rarities or []) if r not in CATS]
        if cats:
            # le site ne filtre pas Culte / Musicale : on regarde les enchères et on trie nous-mêmes
            pool: dict = {}
            for filt in ([real] if real else []) + [None]:
                for page in range(3):
                    got = await self.wp.auctions(scope=scope, rarities=filt, page=page)
                    pool.update({a.get("id"): a for a in got})
                    if not got:
                        break
            items = [a for a in pool.values() if card_matches(a.get("card") or {}, rarities)]
        else:
            items = await self.wp.auctions(scope=scope, rarities=rarities)
        if not items:
            await self.notify(f"{title} : aucune enchère.")
            return
        lines, buttons = [], []
        for a in items[:10]:
            v = auction_view(a)
            lead = " 👑" if v["leading"] else ""
            lines.append(f"{card_kind(a.get('card') or {'r': v['r']})[0]} <b>{esc(v['name'])}</b> — {v['price']} W "
                         f"(mise min {v['min']}) · {remaining(v['ends'])}{lead} <i>#{v['id']}</i>")
            if bid_buttons and v["id"] is not None and isinstance(v["min"], (int, float)) and len(buttons) < 5:
                buttons.append([{"text": f"Miser {int(v['min'])} · {str(v['name'])[:22]}",
                                 "callback_data": f"bid:{v['id']}:{int(v['min'])}"}])
        await self.notify(f"<b>{title}</b> ({len(items)})\n" + "\n".join(lines), buttons or None)

    async def cmd_marche(self, args: list[str], msg: dict) -> None:
        rar = [x for x in (norm_rarity(a) for a in args) if x] or list(self.s["market_rarities"])
        await self._list_auctions("live", rar, "Marché · " + ", ".join(RARITY[r] for r in rar), True)

    async def cmd_mesencheres(self, args: list[str], msg: dict) -> None:
        await self._list_auctions("bidding", None, "Mes enchères", True)

    async def cmd_mesventes(self, args: list[str], msg: dict) -> None:
        await self._list_auctions("mine", None, "Mes ventes", False)

    async def cmd_miser(self, args: list[str], msg: dict) -> None:
        if len(args) != 2 or not all(a.isdigit() for a in args):
            await self.notify("Usage : <code>/miser id_enchère montant</code> (l'id est le #nombre affiché par /marche)")
            return
        await self.propose_bid(int(args[0]), int(args[1]))

    async def cmd_vendre(self, args: list[str], msg: dict) -> None:
        if len(args) < 2 or not args[0].isdigit() or not args[1].isdigit():
            await self.notify("Usage : <code>/vendre id_carte prix_départ [durée]</code>\n"
                              "Durées : 10m 30m 1h 3h 6h 12h 24h. L'id de la carte est indiqué dans mes annonces.")
            return
        card_id, price = int(args[0]), int(args[1])
        duration = args[2].lower() if len(args) > 2 else self.s["sale_duration"]
        if duration not in BY_KEY["sale_duration"].presets:
            await self.notify("Durée invalide. Choix : 10m 30m 1h 3h 6h 12h 24h")
            return

        async def run() -> str:
            await self.wp.create_auction(card_id, price, duration)
            return f"✅ Enchère lancée : carte {card_id}, départ {price} Wikiki, durée {duration}."

        await self.notify(f"Mettre la carte <b>{card_id}</b> aux enchères à partir de <b>{price} Wikiki</b> "
                          f"pendant <b>{duration}</b> ?", self.confirm_buttons(run))

    async def cmd_recompenses(self, args: list[str], msg: dict) -> None:
        got = await self.claim_all()
        self.last_rewards = time.time()
        await self.notify("🏆 <b>Récompenses</b>\n" + ("\n".join(got) if got else "Rien à récupérer pour le moment."))

    async def cmd_wbc_prendre(self, args: list[str], msg: dict) -> None:
        if not args:
            await self.notify("Usage : <code>/wbc_prendre code</code>")
            return
        d = await self.wp.wbc_prendre(args[0])
        await self.notify(f"🌟 Carte exclusive débloquée : <b>{esc((d.get('card') or {}).get('n', 'carte exclusive'))}</b>")

    async def cmd_objectif(self, args: list[str], msg: dict) -> None:
        if not args or not args[0].isdigit():
            await self.notify("Usage : <code>/objectif palier</code>")
            return
        d = await self.wp.objectif_prendre(int(args[0]))
        await self.notify(f"🎯 Palier {args[0]} récupéré." + (" Le paquet obtenu est visible sur le site." if d.get("cards") else ""))

    async def cmd_debug(self, args: list[str], msg: dict) -> None:
        if not args or not re.fullmatch(r"/api/[A-Za-z0-9_/\-?=&.,%]*", args[0]) or "admin" in args[0]:
            await self.notify("Usage : <code>/debug /api/state</code> (lecture seule, chemins /api/ uniquement)")
            return
        d = await self.wp.raw_get(args[0])
        await self.notify(f"<pre>{esc(json.dumps(d, ensure_ascii=False, indent=1)[:3500])}</pre>")

    async def cmd_aide(self, args: list[str], msg: dict) -> None:
        await self.notify(HELP)

    # (commande, méthode, description affichée dans le menu Telegram ou None pour la cacher)
    COMMANDS: list[tuple[str, Callable, str | None]] = [
        ("statut", cmd_statut, "État du bot et de ton compte"),
        ("reglages", cmd_reglages, "Tous les réglages, avec explications"),
        ("ouvrir", cmd_ouvrir, "Ouvrir des paquets maintenant (ex : /ouvrir 3)"),
        ("pause", cmd_pause, "Couper l'ouverture automatique"),
        ("reprise", cmd_reprise, "Relancer l'ouverture automatique"),
        ("stats", cmd_stats, "Bilan de tes ouvertures"),
        ("marche", cmd_marche, "Enchères en direct (ex : /marche L M)"),
        ("mesencheres", cmd_mesencheres, "Enchères où tu as misé"),
        ("mesventes", cmd_mesventes, "Tes cartes en vente"),
        ("miser", cmd_miser, "Miser : /miser id montant"),
        ("vendre", cmd_vendre, "Vendre : /vendre id_carte prix [durée]"),
        ("echanges", Features.cmd_echanges, "Échanges en attente, avec boutons"),
        ("doublons", Extras.cmd_doublons, "Tes cartes en double, avec un bouton Vendre"),
        ("quetes", Extras.cmd_quetes, "Progression de tes quêtes"),
        ("graphique", Extras.cmd_graphique, "Graphique de ta semaine"),
        ("defi", Extras.cmd_defi, "Répondre à la vérification « Es-tu un robot ? »"),
        ("recompenses", cmd_recompenses, "Récupérer les récompenses maintenant"),
        ("saison", Features.cmd_saison, "Season Pass : récupérer les niveaux atteints"),
        ("wbc", Features.cmd_wbc, "Défis WBC : progression et réclamation"),
        ("resume", Features.cmd_resume, "Résumé depuis le dernier résumé du soir"),
        ("wbc_prendre", cmd_wbc_prendre, None),
        ("objectif", cmd_objectif, None),
        ("cookie", cmd_cookie, "Relier ton compte Wiki-Pick"),
        ("set", cmd_set, None),
        ("debug", cmd_debug, None),
        ("aide", cmd_aide, "Aide et liste des commandes"),
        ("help", cmd_aide, None),
        ("status", cmd_statut, None),
    ]
    HANDLERS = {name: fn for name, fn, _ in COMMANDS}

    # ------------------------------------------------------------------ Telegram
    async def welcome(self) -> None:
        intro = ("👋 <b>C'est relié !</b> Ce bot ne répondra plus qu'à toi.\n\n"
                 "Ce qu'il fait pour toi :\n"
                 "📦 ouvre tes paquets dès qu'ils arrivent\n"
                 "🔔 t'annonce les cartes rares\n"
                 "🏆 récupère tes récompenses\n"
                 "💰 te laisse miser et vendre depuis ici\n\n")
        if self.wp.cookie:
            await self.notify(intro + "Ton compte Wiki-Pick est déjà configuré. Vérifie avec /statut, puis règle tout dans /reglages.")
        else:
            await self.notify(intro + "<b>Dernière étape : relier ton compte Wiki-Pick.</b>\n\n" + COOKIE_HOWTO)

    async def handle_message(self, msg: dict[str, Any]) -> None:
        chat = msg["chat"]["id"]
        text = (msg.get("text") or "").strip()
        parts = text.split()

        if not self.owner:
            if parts[:1] and parts[0].split("@")[0] == "/start" and parts[1:2] == [self.pair_code]:
                self.store.owner = chat
                self.store.save()
                log.info("Bot relié au chat %s", chat)
                await self.welcome()
            else:
                if parts[:1] and parts[0].startswith("/start") and len(parts) > 1:
                    self.pair_fails += 1
                    if self.pair_fails >= 5:
                        self.new_pair_code()
                await self.tg.send(chat, "🔐 Ce bot n'est pas encore relié.\nEnvoie <code>/start CODE</code> avec le code "
                                         "à 6 chiffres affiché dans les logs du bot (<code>docker compose logs</code>).")
            return
        if chat != self.owner or not text.startswith("/"):
            return

        cmd = parts[0].lstrip("/").split("@")[0].lower()
        if cmd == "start":
            await self.notify(HELP)
            return
        handler = self.HANDLERS.get(cmd)
        if not handler:
            await self.notify("Commande inconnue. /aide pour la liste.")
            return
        try:
            await handler(self, parts[1:], msg)
        except SessionExpired as e:
            if await self.session_really_expired():
                await self.notify("🔒 Wiki-Pick refuse ta session : envoie un nouveau cookie avec "
                                  "<code>/cookie ww_app=…; ww_s=…</code> (comment faire : /cookie).")
            else:
                await self.notify(f"⚠️ Wiki-Pick a refusé cette action ({esc(e.message)}), mais ta session est valide.")
        except ApiError as e:
            await self.notify(f"⚠️ Wiki-Pick : {esc(e.message)}")

    async def handle_callback(self, cb: dict[str, Any]) -> None:
        msg = cb.get("message") or {}
        chat = (msg.get("chat") or {}).get("id")
        mid = msg.get("message_id", 0)
        if not self.owner or chat != self.owner:
            await self.tg.answer(cb["id"])
            return
        data = cb.get("data", "")
        if data.startswith("s:"):
            await self.tg.answer(cb["id"], await self.settings_callback(data, chat, mid))
            return
        kind, _, rest = data.partition(":")
        if kind in ("df", "dv", "sv"):
            toast = ""
            try:
                if kind == "df":
                    toast = await self.defi_callback(rest, chat, mid)
                elif kind == "dv":
                    await self.tg.answer(cb["id"], "Je cherche un prix…")
                    await self.dup_sell_callback(int(rest))
                    return
                else:
                    toast = await self.sell_callback(rest, chat, mid)
            except SessionExpired:
                await self.session_expired()
            except ApiError as e:
                await self.notify(f"⚠️ Wiki-Pick : {esc(e.message)}")
                toast = "Échec"
            await self.tg.answer(cb["id"], toast)
            return
        if kind == "tr":
            op, _, tid = rest.partition(":")
            await self.tg.clear_buttons(chat, mid)
            try:
                toast = await self.trade_callback(op, int(tid))
            except SessionExpired:
                await self.session_expired()
                toast = ""
            except ApiError as e:
                await self.notify(f"⚠️ Échange #{tid} : {esc(e.message)}")
                toast = "Échec"
            await self.tg.answer(cb["id"], toast)
            return
        if kind == "au":
            await self.tg.answer(cb["id"])
            try:
                await self.auction_callback(int(rest))
            except ApiError as e:
                await self.notify(f"⚠️ Enchère #{rest} : {esc(e.message)}")
            return
        if kind == "bid":
            auction_id, _, amount = rest.partition(":")
            await self.tg.answer(cb["id"])
            await self.propose_bid(int(auction_id), int(amount))
            return
        entry = self.pending.pop(rest, None)
        await self.tg.clear_buttons(chat, mid)
        if kind == "no" or not entry or entry[0] < time.time():
            await self.tg.answer(cb["id"], "Annulé" if kind == "no" else "Expiré, recommence")
            return
        await self.tg.answer(cb["id"], "Envoi…")
        try:
            await self.notify(await entry[1]())
        except SessionExpired:
            await self.session_expired()
        except ApiError as e:
            await self.notify(f"⚠️ Échec : {esc(e.message)}")

    async def telegram_loop(self) -> None:
        offset = 0
        while True:
            try:
                for upd in await self.tg.updates(offset):
                    offset = upd["update_id"] + 1
                    token = INTERACTIVE.set(True)  # une réponse à l'utilisateur n'est jamais retenue
                    try:
                        if "message" in upd:
                            await self.handle_message(upd["message"])
                        elif "callback_query" in upd:
                            await self.handle_callback(upd["callback_query"])
                    except Exception:  # noqa: BLE001 - un message qui plante ne doit pas bloquer les suivants
                        log.exception("Erreur en traitant un message Telegram")
                    finally:
                        INTERACTIVE.reset(token)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("Boucle Telegram : %r", e)
                await asyncio.sleep(5)

    async def migrate_v33(self) -> None:
        """Une seule fois : les cartes Culte et Musicale (nov. 2026) rejoignent les annonces, même pour qui
        avait personnalisé la liste avant qu'elles existent."""
        if self.mem.get("v33_sons"):
            return
        self.mem["v33_sons"] = True
        self._save_mem()
        if self.s.is_custom("notify_rarities"):
            self.s.set("notify_rarities", list(set(self.s["notify_rarities"]) | {"SO", "MU"}))
        await self.notify("🆕 <b>Nouveau sur Wiki-Pick : les cartes sonores</b>\n"
                          "📺 <b>Culte</b> (avec leur vidéo, 1 chance sur 400 par paquet, 1 sur 600 en ultra rare) "
                          "et ♪ <b>Musicale</b> (avec leur extrait, 1 sur 400).\n"
                          "Je les reconnais, je te les annonce, je ne les relance jamais, et tu peux les "
                          "surveiller au marché : /reglages → 🚨 Alertes. Pour les chercher : /marche culte")

    # ------------------------------------------------------------------ run
    async def run(self) -> None:
        try:
            await self.tg.set_commands([(n, d) for n, _, d in self.COMMANDS if d])
        except Exception as e:  # noqa: BLE001
            log.warning("Menu des commandes non installé : %r", e)
        if self.owner:
            await self.notify("🤖 Bot Wiki-Pick démarré. /statut pour vérifier, /reglages pour régler.")
            await self.migrate_v33()
        await asyncio.gather(self.telegram_loop(), self.pack_loop(), self.rewards_loop(), self.watch_loop())
