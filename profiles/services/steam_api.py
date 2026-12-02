from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

import requests
from django.conf import settings

from profiles.exceptions import ExternalServiceError, ExternalServiceTimeout

STEAM_API_BASE = "https://api.steampowered.com"
ICON_BASE = "https://media.steampowered.com/steamcommunity/public/images/apps"


class SteamAPIService:
    def __init__(self):
        self.api_key = settings.STEAM_API_KEY
        self.timeout = settings.STEAM_API_TIMEOUT
        if not self.api_key:
            raise ExternalServiceError("STEAM_API_KEY no esta configurada.")

    def _get_json(self, endpoint, steam64id, extra_params=None):
        params = {"key": self.api_key, "format": "json"}
        if extra_params:
            params.update(extra_params)
        if "steamid" not in params and "steamids" not in params:
            params["steamid"] = steam64id

        try:
            response = requests.get(
                f"{STEAM_API_BASE}/{endpoint}",
                params=params,
                timeout=self.timeout,
                headers={"User-Agent": "PlayerStalker/1.0"},
            )
            response.raise_for_status()
            return response.json()
        except requests.Timeout as exc:
            raise ExternalServiceTimeout("Steam Web API excedio el tiempo de espera.") from exc
        except requests.RequestException as exc:
            raise ExternalServiceError("No fue posible consultar Steam Web API.") from exc
        except ValueError as exc:
            raise ExternalServiceError("Steam Web API devolvio JSON no valido.") from exc

    def get_details(self, steam64id):
        calls = {
            "owned": (
                "IPlayerService/GetOwnedGames/v0001/",
                {"include_appinfo": 1, "include_played_free_games": 1},
            ),
            "recent": ("IPlayerService/GetRecentlyPlayedGames/v0001/", {}),
            "bans": (
                "ISteamUser/GetPlayerBans/v1/",
                {"steamids": steam64id},
            ),
            "level": ("IPlayerService/GetSteamLevel/v1/", {}),
        }

        try:
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {
                    name: executor.submit(self._get_json, endpoint, steam64id, params)
                    for name, (endpoint, params) in calls.items()
                }
                responses = {
                    name: future.result(timeout=self.timeout + 1)
                    for name, future in futures.items()
                }
        except FutureTimeout as exc:
            raise ExternalServiceTimeout("Steam Web API excedio el tiempo de espera.") from exc

        return self._build_details(steam64id, responses)

    @staticmethod
    def _hours(minutes):
        try:
            return round(int(minutes or 0) / 60, 1)
        except (TypeError, ValueError) as exc:
            raise ExternalServiceError("Steam devolvio minutos de juego no validos.") from exc

    @staticmethod
    def _integer(value, field_name):
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ExternalServiceError(
                f"Steam devolvio un valor no valido para {field_name}."
            ) from exc

    @staticmethod
    def _icon_url(appid, icon_hash):
        if not icon_hash:
            return None
        return f"{ICON_BASE}/{appid}/{icon_hash}.jpg"

    def _build_details(self, steam64id, responses):
        owned_response = responses["owned"].get("response")
        if not isinstance(owned_response, dict):
            raise ExternalServiceError("Steam no devolvio la respuesta de biblioteca esperada.")

        games_private = "games" not in owned_response and "game_count" not in owned_response
        games = owned_response.get("games") or []
        if not isinstance(games, list):
            raise ExternalServiceError("Steam devolvio una biblioteca no valida.")

        normalized_games = []
        for game in games:
            if not isinstance(game, dict) or "appid" not in game:
                continue
            minutes = game.get("playtime_forever", 0)
            normalized_games.append(
                {
                    "appid": self._integer(game["appid"], "appid"),
                    "name": str(game.get("name") or ""),
                    "playtime_hours": self._hours(minutes),
                    "icon_url": self._icon_url(
                        game["appid"],
                        game.get("img_icon_url"),
                    ),
                    "_minutes": self._integer(minutes or 0, "playtime_forever"),
                }
            )

        total_games = owned_response.get("game_count", len(games))
        total_playtime_hours = self._hours(
            sum(game["_minutes"] for game in normalized_games)
        )
        top_games = sorted(
            normalized_games,
            key=lambda game: game["_minutes"],
            reverse=True,
        )[:10]
        for game in top_games:
            game.pop("_minutes")

        recent_response = responses["recent"].get("response")
        if not isinstance(recent_response, dict):
            raise ExternalServiceError("Steam no devolvio la actividad reciente esperada.")
        recent_games = recent_response.get("games") or []
        if not isinstance(recent_games, list):
            raise ExternalServiceError("Steam devolvio actividad reciente no valida.")
        normalized_recent = []
        for game in recent_games:
            if not isinstance(game, dict) or "appid" not in game:
                continue
            normalized_recent.append(
                {
                    "appid": self._integer(game["appid"], "appid"),
                    "name": str(game.get("name") or ""),
                    "playtime_2weeks_hours": self._hours(
                        game.get("playtime_2weeks", 0)
                    ),
                    "playtime_forever_hours": self._hours(
                        game.get("playtime_forever", 0)
                    ),
                    "icon_url": self._icon_url(
                        game["appid"],
                        game.get("img_icon_url"),
                    ),
                }
            )

        bans_response = responses["bans"].get("players")
        if not isinstance(bans_response, list) or not bans_response:
            raise ExternalServiceError("Steam no devolvio el historial de sanciones.")
        player_bans = bans_response[0]
        if not isinstance(player_bans, dict):
            raise ExternalServiceError("Steam devolvio un historial de sanciones no valido.")
        expected_ban_fields = (
            "CommunityBanned",
            "VACBanned",
            "NumberOfVACBans",
            "DaysSinceLastBan",
            "EconomyBan",
        )
        if any(field not in player_bans for field in expected_ban_fields):
            raise ExternalServiceError("Steam devolvio datos de sanciones incompletos.")

        level_response = responses["level"].get("response")
        if not isinstance(level_response, dict):
            raise ExternalServiceError("Steam no devolvio el nivel de cuenta esperado.")
        steam_level = level_response.get("player_level")
        if steam_level is not None:
            steam_level = self._integer(steam_level, "player_level")

        return {
            "steam64id": steam64id,
            "steam_level": steam_level,
            "games_private": games_private,
            "total_games": self._integer(total_games or 0, "game_count"),
            "total_playtime_hours": total_playtime_hours,
            "top_games": top_games,
            "recent_games": normalized_recent,
            "bans": {
                "community_banned": bool(player_bans.get("CommunityBanned", False)),
                "vac_banned": bool(player_bans.get("VACBanned", False)),
                "number_of_vac_bans": self._integer(
                    player_bans["NumberOfVACBans"],
                    "NumberOfVACBans",
                ),
                "days_since_last_ban": self._integer(
                    player_bans["DaysSinceLastBan"],
                    "DaysSinceLastBan",
                ),
                "economy_ban": str(player_bans["EconomyBan"]),
            },
        }
