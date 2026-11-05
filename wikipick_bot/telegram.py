"""Client Telegram minimal (Bot API) basé sur httpx."""

from __future__ import annotations

import html
import json
from typing import Any

import httpx

MAX_LEN = 3900
Keyboard = list[list[dict[str, str]]]


def esc(text: Any) -> str:
    return html.escape(str(text), quote=False)


class Telegram:
    def __init__(self, token: str):
        self._http = httpx.AsyncClient(base_url=f"https://api.telegram.org/bot{token}", timeout=45)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _post(self, method: str, **payload: Any) -> Any:
        r = await self._http.post(f"/{method}", json=payload)
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} : {data.get('description', r.status_code)}")
        return data["result"]

    async def send(self, chat_id: int, text: str, buttons: Keyboard | None = None) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text[:MAX_LEN],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": buttons}
        await self._post("sendMessage", **payload)

    async def send_photo(self, chat_id: int, png: bytes, caption: str = "",
                         buttons: Keyboard | None = None) -> None:
        data: dict[str, Any] = {"chat_id": str(chat_id), "caption": caption[:1000], "parse_mode": "HTML"}
        if buttons:
            data["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        r = await self._http.post("/sendPhoto", data=data, files={"photo": ("image.png", png, "image/png")})
        d = r.json()
        if not d.get("ok"):
            raise RuntimeError(f"Telegram sendPhoto : {d.get('description', r.status_code)}")

    async def edit(self, chat_id: int, message_id: int, text: str, buttons: Keyboard | None = None) -> None:
        try:
            await self._post(
                "editMessageText",
                chat_id=chat_id,
                message_id=message_id,
                text=text[:MAX_LEN],
                parse_mode="HTML",
                disable_web_page_preview=True,
                reply_markup={"inline_keyboard": buttons or []},
            )
        except RuntimeError as e:
            if "not modified" not in str(e):
                raise

    async def delete(self, chat_id: int, message_id: int) -> bool:
        try:
            await self._post("deleteMessage", chat_id=chat_id, message_id=message_id)
            return True
        except RuntimeError:
            return False

    async def updates(self, offset: int) -> list[dict[str, Any]]:
        return await self._post(
            "getUpdates", offset=offset, timeout=30, allowed_updates=["message", "callback_query"]
        )

    async def answer(self, callback_id: str, text: str = "") -> None:
        try:
            await self._post("answerCallbackQuery", callback_query_id=callback_id, text=text[:180])
        except RuntimeError:
            pass

    async def clear_buttons(self, chat_id: int, message_id: int) -> None:
        try:
            await self._post(
                "editMessageReplyMarkup",
                chat_id=chat_id,
                message_id=message_id,
                reply_markup={"inline_keyboard": []},
            )
        except RuntimeError:
            pass

    async def set_commands(self, commands: list[tuple[str, str]]) -> None:
        await self._post(
            "setMyCommands", commands=[{"command": c, "description": d[:256]} for c, d in commands]
        )
