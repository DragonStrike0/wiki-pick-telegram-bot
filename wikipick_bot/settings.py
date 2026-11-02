"""Réglages modifiables depuis Telegram, enregistrés dans data/settings.json.

Ordre de priorité : valeur choisie dans Telegram > valeur du .env > valeur par défaut.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .wikipick import ORDER, RARITY, norm_rarity

log = logging.getLogger("wikipick")

DURATIONS = ("10m", "30m", "1h", "3h", "6h", "12h", "24h")
SECTION_ICON = {"Paquets": "📦", "Annonces": "🔔", "Récompenses": "🏆", "Marché": "💰"}
SECTIONS = list(SECTION_ICON)


@dataclass(frozen=True)
class Spec:
    key: str
    kind: str  # bool | int | rarities | choice
    default: Any
    section: str
    label: str
    help: str
    env: str = ""
    min: int = 0
    max: int = 0
    presets: tuple = ()
    unit: str = ""
    zero_label: str = ""

    @property
    def env_name(self) -> str:
        return self.env or self.key.upper()


SPECS: list[Spec] = [
    # ------------------------------------------------------------------ Paquets
    Spec("auto_open", "bool", True, "Paquets", "Ouverture automatique",
         "Le bot ouvre tes paquets tout seul dès qu'ils arrivent.\n"
         "Désactivé : il n'ouvre plus rien de lui-même, tu ouvres quand tu veux avec /ouvrir.\n"
         "/pause et /reprise changent aussi ce réglage.",
         env="AUTO_OPEN"),
    Spec("min_reserve", "int", 0, "Paquets", "Paquets gardés en réserve",
         "Nombre de paquets que le bot ne touche jamais, pour que tu puisses en ouvrir toi-même "
         "(pour le plaisir, ou pour valider une quête).\n0 = il ouvre tout.",
         env="MIN_RESERVE", min=0, max=1000, presets=(0, 2, 5, 10, 20)),
    Spec("max_per_cycle", "int", 5, "Paquets", "Paquets max par vérification",
         "Combien de paquets au plus le bot ouvre à chaque vérification.\n"
         "Si tu as accumulé beaucoup de paquets, il les ouvre petit à petit au lieu de tout d'un coup.",
         env="MAX_PER_CYCLE", min=1, max=20, presets=(1, 3, 5, 10, 20)),
    Spec("poll_seconds", "int", 60, "Paquets", "Fréquence de vérification",
         "Toutes les combien de secondes le bot regarde si un nouveau paquet est arrivé.\n"
         "Un paquet gratuit arrive toutes les 10 min (3 min avec WIKI-PRO) : 60 s suffit largement. "
         "Plus la valeur est haute, moins le bot sollicite le site.",
         env="POLL_SECONDS", min=30, max=3600, presets=(30, 60, 120, 300, 600), unit=" s"),
    Spec("pack_delay", "int", 3, "Paquets", "Pause entre deux paquets",
         "Temps d'attente entre deux paquets ouverts à la suite (avec un peu d'aléatoire), "
         "pour ne pas enchaîner les requêtes trop vite.",
         min=1, max=60, presets=(2, 3, 5, 10), unit=" s"),
    # ------------------------------------------------------------------ Annonces
    Spec("notify_rarities", "rarities", ("M", "L", "UR"), "Annonces", "Raretés annoncées",
         "Tu reçois un message pour chaque carte de ces raretés.\n"
         "Touche une rareté pour l'ajouter ou la retirer.",
         env="NOTIFY_RARITIES"),
    Spec("notify_shiny", "bool", True, "Annonces", "Annoncer les chromatiques",
         "Un message pour chaque carte chromatique (version brillante, très rare), "
         "quelle que soit sa rareté."),
    Spec("pack_summary", "bool", False, "Annonces", "Résumé de chaque paquet",
         "Un message après chaque paquet ouvert avec toutes ses cartes, même sans belle prise.\n"
         "Pratique pour tout suivre, mais ça fait un message toutes les 10 minutes."),
    Spec("share_feed", "bool", True, "Annonces", "Publier dans le fil du site",
         "Comme quand tu retournes une carte toi-même : tes exceptionnelles, légendaires, mythiques "
         "et chromatiques apparaissent dans le fil de tes amis sur Wiki-Pick.\n"
         "Désactivé : tes prises restent discrètes, tu es seul à les voir passer sur Telegram."),
    Spec("defi_reminder_h", "int", 3, "Annonces", "Rappel de vérification",
         "Quand le site demande la vérification « Es-tu un robot ? », le bot s'arrête et te prévient.\n"
         "Ce réglage te le rappelle toutes les X heures tant que tu ne l'as pas faite.",
         min=0, max=24, presets=(0, 1, 3, 6), unit=" h", zero_label="jamais (un seul message)"),
    # ------------------------------------------------------------------ Récompenses
    Spec("auto_rewards", "bool", True, "Récompenses", "Récompenses automatiques",
         "Récupère tout seul la série de connexion du jour, les quêtes de bienvenue et les "
         "quêtes du jour dès qu'elles sont terminées.",
         env="AUTO_CLAIM_REWARDS"),
    Spec("rewards_interval_h", "int", 6, "Récompenses", "Fréquence des récompenses",
         "Toutes les combien d'heures le bot essaie de récupérer tes récompenses.\n"
         "Les quêtes sont tirées à minuit et se terminent au fil de la journée : 3 à 6 h est un bon compromis.",
         env="REWARDS_INTERVAL_HOURS", min=1, max=24, presets=(1, 3, 6, 12), unit=" h"),
    Spec("rewards_notify", "bool", True, "Récompenses", "Annoncer les récompenses",
         "Un message à chaque récompense récupérée automatiquement."),
    # ------------------------------------------------------------------ Marché
    Spec("max_bid", "int", 0, "Marché", "Plafond de mise",
         "Le montant maximum que le bot accepte de miser en une fois.\n"
         "0 = aucune mise possible (sécurité par défaut). Même avec un plafond, chaque mise "
         "te demande une confirmation par bouton.",
         env="MAX_BID", min=0, max=10_000_000, presets=(0, 100, 500, 1000, 5000, 10000),
         unit=" Wikiki", zero_label="0 (mises bloquées)"),
    Spec("market_rarities", "rarities", ("M", "L", "UR"), "Marché", "Raretés du marché",
         "Les raretés affichées par /marche quand tu ne précises rien.\n"
         "Tu peux toujours chercher autre chose ponctuellement, par exemple /marche R SR."),
    Spec("sale_duration", "choice", "30m", "Marché", "Durée de vente par défaut",
         "Durée d'une enchère lancée avec /vendre quand tu ne précises pas de durée.",
         presets=DURATIONS),
]
BY_KEY = {s.key: s for s in SPECS}

TRUE = {"1", "true", "yes", "oui", "on", "vrai", "o", "y"}
FALSE = {"0", "false", "no", "non", "off", "faux", "n"}


def parse(spec: Spec, raw: Any) -> Any:
    if spec.kind == "bool":
        if isinstance(raw, bool):
            return raw
        s = str(raw).strip().lower()
        if s in TRUE:
            return True
        if s in FALSE:
            return False
        raise ValueError("réponds par oui ou non")
    if spec.kind == "int":
        try:
            v = int(str(raw).strip().replace(" ", "").replace("_", ""))
        except ValueError:
            raise ValueError("il faut un nombre entier") from None
        if not spec.min <= v <= spec.max:
            raise ValueError(f"doit être entre {spec.min} et {spec.max}")
        return v
    if spec.kind == "rarities":
        items = raw if isinstance(raw, (list, tuple)) else str(raw).replace(",", " ").split()
        out = set()
        for item in items:
            code = norm_rarity(str(item))
            if not code:
                raise ValueError(f"rareté inconnue « {item} » (choix : M L UR SR R PC C)")
            out.add(code)
        return tuple(r for r in ORDER if r in out)
    if spec.kind == "choice":
        s = str(raw).strip().lower()
        if s not in spec.presets:
            raise ValueError("choix possibles : " + ", ".join(spec.presets))
        return s
    raise ValueError("type de réglage inconnu")


def fmt(spec: Spec, value: Any) -> str:
    if spec.kind == "bool":
        return "✅ oui" if value else "❌ non"
    if spec.kind == "int":
        if value == 0 and spec.zero_label:
            return spec.zero_label
        return f"{value:,}".replace(",", " ") + spec.unit
    if spec.kind == "rarities":
        return ", ".join(RARITY[r] for r in value) or "aucune"
    return str(value)


def _write_json(path: Path, data: dict, private: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if private else 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class Settings:
    def __init__(self, path: Path):
        self.path = path
        self._base: dict[str, Any] = {}
        for s in SPECS:
            raw = os.environ.get(s.env_name)
            val = s.default
            if raw not in (None, ""):
                try:
                    val = parse(s, raw)
                except ValueError as e:
                    log.warning("%s ignoré dans le .env : %s", s.env_name, e)
            self._base[s.key] = val
        self._saved = {k: v for k, v in _read_json(path).items() if k in BY_KEY}
        self._v = dict(self._base)
        for k, raw in list(self._saved.items()):
            try:
                self._v[k] = parse(BY_KEY[k], raw)
            except ValueError:
                del self._saved[k]

    def __getitem__(self, key: str) -> Any:
        return self._v[key]

    def is_custom(self, key: str) -> bool:
        return key in self._saved

    def base(self, key: str) -> Any:
        return self._base[key]

    def set(self, key: str, raw: Any) -> Any:
        val = parse(BY_KEY[key], raw)
        self._v[key] = val
        self._saved[key] = list(val) if isinstance(val, tuple) else val
        self._save()
        return val

    def reset(self, key: str) -> Any:
        self._saved.pop(key, None)
        self._v[key] = self._base[key]
        self._save()
        return self._v[key]

    def _save(self) -> None:
        try:
            _write_json(self.path, self._saved)
        except OSError as e:
            log.warning("Impossible d'enregistrer les réglages : %s", e)


class Secrets:
    """Identifiant Telegram du propriétaire et cookie Wiki-Pick donnés via Telegram."""

    def __init__(self, path: Path):
        self.path = path
        d = _read_json(path)
        self.owner: int | None = d.get("owner") if isinstance(d.get("owner"), int) else None
        self.cookie: str = d.get("cookie") or ""

    def save(self) -> None:
        _write_json(self.path, {"owner": self.owner, "cookie": self.cookie}, private=True)
