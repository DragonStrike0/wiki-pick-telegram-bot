"""Résolution locale du défi « Es-tu un robot ? » de Wiki-Pick.

Le site envoie une consigne en français (« Clique sur la clé ») et six pictogrammes SVG.
La bonne réponse est celle dont le dessin correspond au mot de la consigne. Les dessins
sont tournés d'un angle aléatoire (±24°), ce qui interdit toute comparaison directe :
on annule la rotation déclarée dans le SVG, puis on compare les silhouettes.

Aucune requête réseau, aucun modèle : le vocabulaire du site est fermé (dix formes), donc
une table de silhouettes de référence suffit. Le module reste prudent — en cas de doute
(forme inconnue, deux candidats proches, consigne incomprise) il refuse plutôt que de
deviner, et l'appelant retombe alors sur la vérification manuelle.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

# Silhouettes de référence : le tracé exact des pictogrammes servis par le site.
GLYPHS: dict[str, str] = {
    "goutte": "M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z",
    "eclair": "M23 3L9 22h8l-4 15 16-20h-9l3-14z",
    "croix": "M16 4h8v12h12v8H24v12h-8V24H4v-8h12z",
    "lune": "M27 4a17 17 0 100 32 19 19 0 010-32z",
    "maison": "M20 5l15 13h-4v17H9V18H5z",
    "etoile": "M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z",
    "triangle": "M20 5l16 29H4z",
    "coeur": "M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z",
    "cle": "M27 5a9 9 0 00-8 12L5 31v5h6v-4h4v-4h4l2-2a9 9 0 006-21z",
    "carre": "M7 7h26v26H7z",
}

# Mot de la consigne -> forme. Les consignes observées sont « Clique sur la clé »,
# « Clique sur l'étoile »… ; on accepte aussi le mot seul et les variantes sans accent.
WORDS: dict[str, str] = {
    "goutte": "goutte",
    "eclair": "eclair",
    "croix": "croix",
    "lune": "lune",
    "maison": "maison",
    "etoile": "etoile",
    "triangle": "triangle",
    "coeur": "coeur",
    "cle": "cle",
    "carre": "carre",
    # synonymes plausibles si le site reformule un jour
    "rond": "lune",
    "soleil": "etoile",
    "etoilebrillante": "etoile",
    "baton": "cle",
}

# Un pictogramme est accepté au-delà de ce recouvrement ; deux candidats plus proches
# que cet écart rendent la réponse ambiguë. Mesures sur 60 défis réels : la bonne forme
# dépasse 0.98, la meilleure forme étrangère reste sous 0.80.
MATCH_MIN = 0.90
MARGIN_MIN = 0.15

GRID = 64          # côté de la silhouette normalisée, en pixels
RENDER_PX = 256    # résolution de rendu avant rotation : à 160 px, une forme tournée pouvait
                   # tomber à 0.917 de son modèle ; à 256 px elle reste au-dessus de 0.98


LIGATURES = {"œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE", "ß": "ss"}


def normalize_text(text: str) -> str:
    """Minuscules, sans accent ni ponctuation : « Clique sur l'étoile » -> « clique sur l etoile ».

    « cœur » s'écrit avec la ligature œ, que la décomposition NFD laisse intacte : sans la
    table ci-dessus, la consigne la plus fréquente du site serait illisible.
    """
    text = "".join(LIGATURES.get(c, c) for c in text)
    folded = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", folded.lower()).strip()


def wanted_shape(consigne: str) -> str | None:
    """La forme nommée dans la consigne, ou None si le texte ne dit rien d'exploitable."""
    words = normalize_text(consigne).split()
    for word in reversed(words):  # le nom est en fin de phrase
        if word in WORDS:
            return WORDS[word]
    for word in words:  # repli : le mot peut être au milieu
        if word in WORDS:
            return WORDS[word]
    return None


def _svg(inner: str) -> str:
    return ('<svg viewBox="0 0 40 40" xmlns="http://www.w3.org/2000/svg">'
            f'<path d="{inner}" fill="#000000"/></svg>')


def _rotation(svg: str) -> float:
    m = re.search(r"rotate\(\s*(-?[\d.]+)", svg)
    return float(m.group(1)) if m else 0.0


def _silhouette(png: "Any") -> bytes | None:
    """Silhouette normalisée : rotation annulée, recadrée, mise à l'échelle, centrée."""
    from PIL import Image

    bb = png.getbbox()
    if not bb:
        return None
    image = png.crop(bb)
    scale = GRID / max(image.width, image.height)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    image = image.resize(size, Image.BOX).point(lambda v: 255 if v >= 110 else 0)
    canvas = Image.new("L", (GRID, GRID), 0)
    canvas.paste(image, ((GRID - image.width) // 2, (GRID - image.height) // 2))
    return canvas.tobytes()


def _mask_of(svg: str) -> bytes | None:
    from PIL import Image

    from .images import _svg_png

    png = _svg_png(svg, RENDER_PX)
    angle = _rotation(svg)
    if angle:
        png = png.rotate(angle, resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0))
    return _silhouette(png.getchannel("A").point(lambda v: 255 if v >= 110 else 0))


def _templates() -> dict[str, bytes]:
    cache = getattr(_templates, "_cache", None)
    if cache is None:
        cache = {}
        for name, path in GLYPHS.items():
            mask = _mask_of(_svg(path))
            if mask:
                cache[name] = mask
        _templates._cache = cache  # type: ignore[attr-defined]
    return cache


def _iou(a: bytes, b: bytes) -> float:
    inter = union = 0
    for x, y in zip(a, b):
        if x and y:
            inter += 1
        if x or y:
            union += 1
    return inter / union if union else 0.0


def match(svg: str, shape: str) -> float:
    """Recouvrement (IoU) entre un pictogramme du site et la silhouette de référence."""
    template = _templates().get(shape)
    if not template:
        return 0.0
    mask = _mask_of(svg)
    return _iou(mask, template) if mask else 0.0


def solve(defi: dict[str, Any]) -> tuple[int | None, str]:
    """Index du pictogramme qui répond à la consigne.

    Renvoie (index, raison) ; index None quand la réponse n'est pas fiable, avec la raison
    en clair pour les logs. Ne devine jamais : mieux vaut une vérification manuelle qu'un
    échec qui consomme une tentative et retarde le paquet.
    """
    consigne = str(defi.get("consigne") or "")
    choix = defi.get("choix") or []
    if not isinstance(choix, list) or not choix:
        return None, "défi sans pictogramme"
    if any(not isinstance(svg, str) or "<svg" not in svg for svg in choix):
        return None, "pictogramme illisible"

    shape = wanted_shape(consigne)
    if not shape:
        return None, f"consigne inconnue « {consigne} »"
    if shape not in _templates():
        return None, "modèle de forme indisponible"

    try:
        scores = [match(svg, shape) for svg in choix]
    except Exception as e:  # noqa: BLE001 - un SVG exotique ne doit pas casser la boucle
        return None, f"rendu impossible : {e!r}"

    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    best = scores[order[0]]
    second = scores[order[1]] if len(order) > 1 else 0.0
    if best < MATCH_MIN:
        return None, f"forme « {shape} » non reconnue (meilleur {best:.2f})"
    if len(order) > 1 and best - second < MARGIN_MIN:
        return None, f"deux formes se ressemblent (index {order[0]} et {order[1]}, {best:.2f} / {second:.2f})"
    return order[0], f"{shape} reconnu ({best:.2f}, écart {best - second:.2f})"


def describe(defi: dict[str, Any]) -> str:
    """Résumé lisible du défi, pour les logs."""
    return f"{str(defi.get('consigne') or '?')} · {len(defi.get('choix') or [])} formes"
