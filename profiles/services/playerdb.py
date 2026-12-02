from urllib.parse import quote, unquote, urlsplit

import requests
from django.conf import settings

from profiles.exceptions import (
    ExternalServiceError,
    ExternalServiceTimeout,
    ProfileNotFound,
)

PLAYERDB_URL = "https://playerdb.co/api/player/steam/"
USER_AGENT = "PlayerStalker/1.0"
STEAM64_BASE = 76561197960265728


def normalize_query(query):
    cleaned = query.strip().strip("/")
    if not cleaned:
        raise ValueError("El identificador de Steam no puede estar vacio.")

    path = cleaned
    if "://" in cleaned:
        path = urlsplit(cleaned).path
    elif cleaned.lower().startswith("steamcommunity.com/"):
        path = cleaned.split("/", 1)[1]

    parts = [unquote(part) for part in path.split("/") if part]
    normalized = parts[-1].strip() if parts else cleaned
    if not normalized:
        raise ValueError("El identificador de Steam no puede estar vacio.")
    return normalized


def _first_value(sources, keys):
    for source in sources:
        for key in keys:
            value = source.get(key)
            if value not in (None, ""):
                return value
    return None


def _steam_ids(steam64id, sources):
    steam2id = _first_value(sources, ("steam2id", "steamid2", "steam_id2"))
    steam3id = _first_value(sources, ("steam3id", "steamid3", "steam_id3"))
    account_id = int(steam64id) - STEAM64_BASE

    if account_id >= 0:
        steam2id = steam2id or f"STEAM_0:{account_id % 2}:{account_id // 2}"
        steam3id = steam3id or f"[U:1:{account_id}]"

    return steam2id, steam3id


class PlayerDBService:
    def get_profile(self, query):
        normalized_query = normalize_query(query)
        url = PLAYERDB_URL + quote(normalized_query, safe="")
        try:
            response = requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=settings.PLAYERDB_TIMEOUT,
            )
        except requests.Timeout as exc:
            raise ExternalServiceTimeout("PlayerDB no respondio a tiempo.") from exc
        except requests.RequestException as exc:
            raise ExternalServiceError("No fue posible consultar PlayerDB.") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise ExternalServiceError("PlayerDB devolvio JSON no valido.") from exc
        if not isinstance(payload, dict):
            raise ExternalServiceError("PlayerDB devolvio una estructura no valida.")

        if response.status_code == 404:
            raise ProfileNotFound()
        if not response.ok:
            raise ExternalServiceError("PlayerDB devolvio un error HTTP.")
        if payload.get("code") != "player.found":
            raise ProfileNotFound()

        data = payload.get("data")
        player = data.get("player") if isinstance(data, dict) else None
        if not isinstance(player, dict):
            raise ExternalServiceError("PlayerDB devolvio datos de perfil incompletos.")

        meta = player.get("meta")
        if not isinstance(meta, dict):
            meta = {}
        sources = (player, meta)
        steam64id = _first_value(
            sources,
            ("steam64id", "steamid64", "steam_id64", "id"),
        )
        steam64id = str(steam64id) if steam64id is not None else ""
        if len(steam64id) != 17 or not steam64id.isdigit():
            raise ExternalServiceError("PlayerDB no devolvio un SteamID64 valido.")

        username = _first_value(sources, ("username", "name"))
        if username is None:
            raise ExternalServiceError("PlayerDB no devolvio el nombre del perfil.")

        steam2id, steam3id = _steam_ids(steam64id, sources)
        profile_url = _first_value(
            sources,
            ("profile_url", "profileurl", "url"),
        )
        if not profile_url:
            profile_url = f"https://steamcommunity.com/profiles/{steam64id}/"

        visibility = _first_value(
            sources,
            ("communityvisibilitystate", "profilevisibility", "visibility"),
        )
        if isinstance(visibility, str) and visibility.isdigit():
            visibility = int(visibility)
        is_public = visibility == 3 if visibility is not None else None
        explicit_public = _first_value(sources, ("is_public",))
        if isinstance(explicit_public, bool):
            is_public = explicit_public

        created_at = _first_value(sources, ("created_at", "timecreated", "created"))
        try:
            created_at = int(created_at) if created_at is not None else None
        except (TypeError, ValueError):
            created_at = None

        return {
            "steam64id": steam64id,
            "steam2id": str(steam2id) if steam2id is not None else None,
            "steam3id": str(steam3id) if steam3id is not None else None,
            "username": str(username),
            "avatar": _first_value(sources, ("avatar",)),
            "profile_url": profile_url,
            "is_public": is_public,
            "created_at": created_at,
        }
