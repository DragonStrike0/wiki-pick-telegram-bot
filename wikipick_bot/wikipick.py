"""Client minimal de l'API JSON de wiki-pick.com (celle que le site utilise lui-même).

Authentification : le cookie de session de TON compte, copié depuis ton navigateur.
Le bot n'envoie jamais ton mot de passe. La vérification anti-robot est transmise telle
que l'utilisateur la donne, ou résolue localement quand le réglage `defi_auto` est activé.
"""

from __future__ import annotations

from typing import Any

import httpx

# Codes de rareté du site -> libellé. (L'interface affiche « EX » pour UR, « EP » pour SR, « I » pour PC.)
RARITY = {
    "M": "Mythique",
    "L": "Légendaire",
    "UR": "Exceptionnelle",
    "SR": "Épique",
    "R": "Rare",
    "PC": "Inhabituelle",
    "C": "Commune",
}
ORDER = ["M", "L", "UR", "SR", "R", "PC", "C"]
ALIASES = {"EX": "UR", "EP": "SR", "I": "PC"}
TOP = {"M", "L"}


def norm_rarity(code: str) -> str | None:
    code = code.strip().upper()
    code = ALIASES.get(code, code)
    return code if code in RARITY else None


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class SessionExpired(ApiError):
    pass


def is_notable(card: dict[str, Any], rarities: frozenset[str]) -> bool:
    return card.get("r") in rarities or bool(card.get("sh"))


class WikiPick:
    def __init__(self, base_url: str, cookie: str, user_agent: str):
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=30,
            follow_redirects=False,
            headers={"User-Agent": user_agent, "Accept": "application/json"},
        )
        self.cookie = ""
        # appelé quand le site renouvelle le cookie (pour l'enregistrer) : fn(nouveau_cookie)
        self.on_cookie = None
        self.set_cookie(cookie)

    def set_cookie(self, cookie: str) -> None:
        self.cookie = cookie.strip()
        if self.cookie:
            self._http.headers["Cookie"] = self.cookie
        else:
            self._http.headers.pop("Cookie", None)

    async def aclose(self) -> None:
        await self._http.aclose()

    @staticmethod
    def parse_cookie(cookie: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for part in cookie.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                if k.strip():
                    out[k.strip()] = v.strip()
        return out

    def _absorb_set_cookie(self, r: httpx.Response) -> None:
        """Le site renouvelle sa session (Set-Cookie) : on suit, comme un navigateur.
        Sans cela, l'ancien cookie finit par être refusé et le bot se croit déconnecté."""
        fresh = {k: v for k, v in r.cookies.items() if v}
        if not fresh or not self.cookie:
            return
        jar = self.parse_cookie(self.cookie)
        if all(jar.get(k) == v for k, v in fresh.items()):
            return
        jar.update(fresh)
        self.set_cookie("; ".join(f"{k}={v}" for k, v in jar.items()))
        self._http.cookies.clear()
        if self.on_cookie:
            try:
                self.on_cookie(self.cookie)
            except Exception:  # noqa: BLE001
                pass

    async def call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        params: dict | None = None,
    ) -> dict[str, Any]:
        try:
            r = await self._http.request(method, path, json=body, params=params)
        except httpx.HTTPError as e:
            raise ApiError(0, f"Réseau : {e.__class__.__name__}") from e
        self._absorb_set_cookie(r)
        try:
            data = r.json()
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {"_": data}
        if r.status_code == 401:
            raise SessionExpired(401, data.get("error") or "Session expirée")
        if r.status_code >= 400:
            raise ApiError(r.status_code, data.get("error") or f"Erreur {r.status_code}")
        return data

    # ---- compte -----------------------------------------------------------------
    async def me(self) -> dict[str, Any]:
        d = await self.call("GET", "/api/state")
        me = d.get("me")
        if not me:
            raise SessionExpired(401, "Non connecté : cookie invalide ou expiré")
        return me

    # ---- paquets ----------------------------------------------------------------
    async def open_pack(self, proof: dict | None = None) -> list[dict[str, Any]]:
        """proof = {"defi": id, "rep": index} quand le site a demandé « Es-tu un robot ? »."""
        d = await self.call("POST", "/api/open", {"sait": 1, **(proof or {})})
        return d.get("cards") or []

    async def defi(self) -> dict[str, Any]:
        """Le défi « Es-tu un robot ? » : {"id", "consigne", "choix": [svg, ...]}."""
        return await self.call("GET", "/api/defi")

    async def reveal(self, ids: list[int]) -> None:
        """Comme le site après avoir retourné une carte : permet son annonce dans le fil."""
        if ids:
            await self.call("POST", "/api/reveler", {"ids": ids})

    # ---- marché -----------------------------------------------------------------
    async def auctions(
        self,
        scope: str = "live",
        rarities: list[str] | None = None,
        q: str = "",
        page: int = 0,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"scope": scope, "page": page, "tri": "fin"}
        if q:
            params["q"] = q
        if rarities:
            params["r"] = ",".join(rarities)
        d = await self.call("GET", "/api/auctions", params=params)
        return d.get("items") or []

    async def bid(self, auction_id: int, amount: int) -> dict[str, Any]:
        return await self.call("POST", "/api/auction/bid", {"auction_id": auction_id, "amount": amount})

    async def create_auction(self, card_id: int, start_price: int, duration: str) -> dict[str, Any]:
        return await self.call(
            "POST",
            "/api/auction/create",
            {"card_id": card_id, "start_price": start_price, "duration": duration},
        )

    # ---- récompenses ------------------------------------------------------------
    async def serie(self) -> dict[str, Any]:
        return await self.call("POST", "/api/serie", {})

    async def bienvenue(self) -> dict[str, Any]:
        return await self.call("POST", "/api/bienvenue", {})

    async def quete(self, n: int) -> dict[str, Any]:
        return await self.call("POST", "/api/quete", {"n": n})

    async def wbc(self) -> dict[str, Any]:
        return await self.call("GET", "/api/wbc")

    async def wbc_prendre(self, code: str) -> dict[str, Any]:
        return await self.call("POST", "/api/wbc/prendre", {"code": code})

    async def saison_prendre(self, niveau: int) -> dict[str, Any]:
        return await self.call("POST", "/api/saison/prendre", {"niveau": niveau})

    async def objectif_prendre(self, palier: int) -> dict[str, Any]:
        return await self.call("POST", "/api/objectif/prendre", {"palier": palier})

    async def quetes(self) -> dict[str, Any]:
        """{"quete": {...}, "quete2": {...}, "bienvenue": [...]}"""
        return await self.call("GET", "/api/quete")

    async def collection_page(self, vue: str = "doublons", page: int = 0) -> dict[str, Any]:
        params = {"vue": vue, "q": "", "rar": "", "tag": "", "excl": 0, "page": page}
        return await self.call("GET", "/api/collection/page", params=params)

    async def pro_marche(self, cid: str, r: str, sh: bool = False, hw: bool = False) -> dict[str, Any]:
        """Historique des ventes d'une carte (réservé à WIKI-PRO)."""
        return await self.call("GET", "/api/pro/marche",
                               params={"cid": cid, "r": r, "sh": int(sh), "hw": int(hw)})

    async def saison(self) -> dict[str, Any]:
        return await self.call("GET", "/api/saison", params={"p": 3})

    async def relancer(self, card_id: int) -> dict[str, Any]:
        """Relance gratuite d'une carte d'un paquet 100 % communes. Renvoie {"card": nouvelle carte}."""
        return await self.call("POST", "/api/paquet/relancer", {"card_id": card_id})

    # ---- échanges ---------------------------------------------------------------
    async def trades(self, box: str) -> list[dict[str, Any]]:
        """box = received | sent | history"""
        d = await self.call("GET", "/api/trades", params={"box": box})
        return d.get("trades") or []

    async def trade_accept(self, trade_id: int) -> dict[str, Any]:
        return await self.call("POST", "/api/trade/accept", {"trade_id": trade_id})

    async def trade_decline(self, trade_id: int) -> dict[str, Any]:
        return await self.call("POST", "/api/trade/decline", {"trade_id": trade_id})

    async def trade_cancel(self, trade_id: int) -> dict[str, Any]:
        return await self.call("POST", "/api/trade/cancel", {"trade_id": trade_id})

    # ---- notifications, souhaits -----------------------------------------------
    async def notifications(self) -> list[dict[str, Any]]:
        """Lecture seule : ne marque rien comme lu sur le site."""
        d = await self.call("GET", "/api/notifications")
        return d.get("items") or []

    async def wishlist_cids(self) -> set[str]:
        d = await self.call("GET", "/api/wishlist/cids")
        return {str(c) for c in (d.get("cids") or [])}

    # ---- diagnostic -------------------------------------------------------------
    async def raw_get(self, path: str) -> dict[str, Any]:
        return await self.call("GET", path)
