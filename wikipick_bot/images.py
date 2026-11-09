"""Images envoyées sur Telegram : formes du défi « Es-tu un robot ? » et graphique de la semaine.

Dépendances : Pillow et resvg-py (paquets précompilés pour Windows, Mac, Linux et Raspberry Pi).
Si elles manquent, le bot continue sans images (IMAGES_OK = False).
"""

from __future__ import annotations

import io
import re
import unicodedata
from datetime import date, timedelta
from typing import Any

try:
    import resvg_py
    from PIL import Image, ImageDraw, ImageFont
    IMAGES_OK = True
except Exception:  # noqa: BLE001
    IMAGES_OK = False

RARITY_COLORS = {  # du plus rare au plus commun
    "M": (236, 72, 128), "L": (255, 196, 0), "UR": (167, 112, 255), "SR": (64, 140, 255),
    "R": (64, 196, 120), "PC": (190, 196, 205), "C": (110, 116, 128),
}
RARITY_SHORT = {"M": "Mythique", "L": "Légendaire", "UR": "Exceptionnelle", "SR": "Épique",
                "R": "Rare", "PC": "Inhabituelle", "C": "Commune"}
DAYS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]


FONT_FILES = [
    "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",   # Linux / Docker
    "arial.ttf", "C:/Windows/Fonts/arial.ttf", "segoeui.ttf",            # Windows
    "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",                                 # Mac
]
_FONT_PATH: str | None = None
_FONT_CHECKED = False


def _font(size: int):
    """Une police avec accents si le système en a une, sinon celle de Pillow (sans accents)."""
    global _FONT_PATH, _FONT_CHECKED
    if not _FONT_CHECKED:
        _FONT_CHECKED = True
        for path in FONT_FILES:
            try:
                ImageFont.truetype(path, 12)
                _FONT_PATH = path
                break
            except OSError:
                continue
    if _FONT_PATH:
        return ImageFont.truetype(_FONT_PATH, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def _t(text: str) -> str:
    """Sans police système, la police de secours n'a pas d'accents : on les retire."""
    if _FONT_PATH:
        return text
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _svg_png(svg: str, px: int) -> "Image.Image":
    if "xmlns=" not in svg[:200]:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    svg = svg.replace("currentColor", "#222222")
    # largeur / hauteur retirées de la seule balise <svg> (pas des formes qu'elle contient)
    svg = re.sub(r"<svg\b[^>]*>", lambda m: re.sub(r'\s(width|height)="[^"]*"', "", m.group(0)), svg, count=1)
    data = resvg_py.svg_to_bytes(svg_string=svg, width=px, height=px)
    return Image.open(io.BytesIO(bytes(data))).convert("RGBA")


def render_defi(choix: list[str], cell: int = 170) -> bytes:
    """Les formes du défi, numérotées 1..n, sur une grille de 3 colonnes."""
    cols = 3
    rows = (len(choix) + cols - 1) // cols
    pad, label_h = 14, 34
    w = cols * cell + (cols + 1) * pad
    h = rows * (cell + label_h) + (rows + 1) * pad
    img = Image.new("RGB", (w, h), (24, 26, 32))
    draw = ImageDraw.Draw(img)
    font = _font(26)
    for i, svg in enumerate(choix):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + label_h + pad)
        draw.rounded_rectangle([x, y, x + cell, y + cell + label_h], radius=14, fill=(245, 246, 248))
        try:
            shape = _svg_png(svg, cell - 30)
            img.paste(shape, (x + 15, y + 8), shape)
        except Exception:  # noqa: BLE001 - une forme illisible n'empêche pas les autres
            draw.text((x + cell // 2, y + cell // 2), "?", fill=(0, 0, 0), font=font, anchor="mm")
        draw.rounded_rectangle([x + cell // 2 - 22, y + cell - 14, x + cell // 2 + 22, y + cell + label_h - 6],
                               radius=10, fill=(40, 44, 54))
        draw.text((x + cell // 2, y + cell + label_h // 2 - 9), str(i + 1), fill=(255, 255, 255), font=font, anchor="mm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def render_week(history: dict[str, dict[str, Any]], end: date | None = None) -> bytes:
    """Barres empilées par jour (7 derniers jours) : cartes obtenues par rareté, paquets au-dessus."""
    end = end or date.today()
    days = [end - timedelta(days=6 - i) for i in range(7)]
    rows = [history.get(d.isoformat(), {}) for d in days]
    order = ["C", "PC", "R", "SR", "UR", "L", "M"]  # empilement : communes en bas
    totals = [sum((r.get("rar") or {}).get(k, 0) for k in order) for r in rows]
    top = max(max(totals + [1]) * 1.15, 4)

    W, H = 900, 560
    left, right, top_m, bottom = 70, 210, 80, 70
    img = Image.new("RGB", (W, H), (24, 26, 32))
    d = ImageDraw.Draw(img)
    f_title, f_axis, f_small = _font(28), _font(18), _font(16)
    d.text((left, 24), _t("Ta semaine sur Wiki-Pick"), fill=(255, 255, 255), font=f_title)
    packs_total = sum(r.get("packs", 0) for r in rows)
    sons = {k: sum((r.get("cats") or {}).get(k, 0) for r in rows) for k in ("SOU", "SO", "MU")}
    extra = "".join(f" · {n} {lbl}" for k, lbl in (("SOU", "culte ultra rare"), ("SO", "culte"), ("MU", "musicale"))
                    if (n := sons[k]))
    d.text((left, 58), _t(f"{packs_total} paquets · {sum(totals)} cartes{extra}"), fill=(170, 176, 190), font=f_small)

    plot_w, plot_h = W - left - right, H - top_m - bottom
    base_y = top_m + plot_h
    for frac in (0.25, 0.5, 0.75, 1.0):
        y = base_y - plot_h * frac
        d.line([left, y, left + plot_w, y], fill=(48, 52, 62), width=1)
        d.text((left - 10, y), str(round(top * frac)), fill=(130, 136, 150), font=f_small, anchor="rm")
    d.line([left, base_y, left + plot_w, base_y], fill=(110, 116, 128), width=2)

    slot = plot_w / 7
    bar_w = slot * 0.58
    for i, (day, row) in enumerate(zip(days, rows)):
        x0 = left + slot * i + (slot - bar_w) / 2
        y = base_y
        rar = row.get("rar") or {}
        for k in order:
            n = rar.get(k, 0)
            if not n:
                continue
            hgt = plot_h * n / top
            d.rectangle([x0, y - hgt, x0 + bar_w, y], fill=RARITY_COLORS[k])
            y -= hgt
        if totals[i]:
            d.text((x0 + bar_w / 2, y - 6), f"{row.get('packs', 0)} p.", fill=(220, 224, 232), font=f_small, anchor="mb")
        label = _t(DAYS[day.weekday()] + f" {day.day}")
        d.text((x0 + bar_w / 2, base_y + 12), label, fill=(200, 204, 214), font=f_axis, anchor="mt")

    lx, ly = W - right + 30, top_m
    d.text((lx, ly - 4), _t("Cartes obtenues"), fill=(255, 255, 255), font=f_axis)
    for j, k in enumerate(reversed(order)):
        yy = ly + 34 + j * 30
        n = sum((r.get("rar") or {}).get(k, 0) for r in rows)
        d.rounded_rectangle([lx, yy, lx + 18, yy + 18], radius=4, fill=RARITY_COLORS[k])
        d.text((lx + 28, yy + 9), _t(f"{RARITY_SHORT[k]} {n}"), fill=(210, 214, 222), font=f_small, anchor="lm")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
