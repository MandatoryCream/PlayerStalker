import threading
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, override_settings

from profiles.exceptions import (
    ExternalServiceError,
    ExternalServiceTimeout,
    ProfileNotFound,
)
from profiles.services.playerdb import PlayerDBService, normalize_query
from profiles.services.steam_api import SteamAPIService

STEAM64ID = "76561197960287930"


class PlayerDBServiceTests(SimpleTestCase):
    def test_normalizes_urls_and_supported_id_formats(self):
        self.assertEqual(
            normalize_query(" https://steamcommunity.com/id/gabelogannewell/ "),
            "gabelogannewell",
        )
        self.assertEqual(
            normalize_query("https://steamcommunity.com/profiles/76561197960287930"),
            STEAM64ID,
        )
        self.assertEqual(normalize_query("STEAM_0:0:11101"), "STEAM_0:0:11101")
        self.assertEqual(normalize_query("[U:1:22202]"), "[U:1:22202]")

    @patch("profiles.services.playerdb.requests.get")
    def test_returns_normalized_profile_and_identifiers(self, mock_get):
        mock_get.return_value.json.return_value = {
            "code": "player.found",
            "data": {
                "player": {
                    "id": STEAM64ID,
                    "username": "Rabscuttle",
                    "avatar": "https://example.test/avatar.jpg",
                    "meta": {
                        "profileurl": "https://steamcommunity.com/id/gabelogannewell/",
                        "communityvisibilitystate": 3,
                        "timecreated": 1063407589,
                    },
                }
            },
        }
        mock_get.return_value.status_code = 200
        mock_get.return_value.ok = True

        profile = PlayerDBService().get_profile("gabelogannewell")

        self.assertEqual(profile["steam64id"], STEAM64ID)
        self.assertEqual(profile["steam2id"], "STEAM_0:0:11101")
        self.assertEqual(profile["steam3id"], "[U:1:22202]")
        self.assertTrue(profile["is_public"])
        self.assertEqual(profile["created_at"], 1063407589)
        self.assertEqual(
            mock_get.call_args.kwargs["headers"]["User-Agent"],
            "PlayerStalker/1.0",
        )
        self.assertEqual(mock_get.call_args.kwargs["timeout"], 5)

    @patch("profiles.services.playerdb.requests.get")
    def test_maps_missing_player_to_not_found(self, mock_get):
        mock_get.return_value.json.return_value = {"code": "player.notfound"}
        mock_get.return_value.status_code = 200
        mock_get.return_value.ok = True

        with self.assertRaises(ProfileNotFound):
            PlayerDBService().get_profile("unknown-user")

    @patch("profiles.services.playerdb.requests.get")
    def test_maps_playerdb_http_failure_to_bad_gateway(self, mock_get):
        mock_get.return_value.json.return_value = {"code": "service.error"}
        mock_get.return_value.status_code = 403
        mock_get.return_value.ok = False

        with self.assertRaises(ExternalServiceError):
            PlayerDBService().get_profile("gabelogannewell")

    @patch(
        "profiles.services.playerdb.requests.get",
        side_effect=requests.Timeout,
    )
    def test_maps_playerdb_timeout(self, mock_get):
        with self.assertRaises(ExternalServiceTimeout):
            PlayerDBService().get_profile("gabelogannewell")


class SteamAPIServiceTests(SimpleTestCase):
    def setUp(self):
        self.service_settings = override_settings(
            STEAM_API_KEY="test-key",
            STEAM_API_TIMEOUT=5,
        )
        self.service_settings.enable()
        self.addCleanup(self.service_settings.disable)

    @patch("profiles.services.steam_api.requests.get")
    def test_private_library_is_returned_as_empty_without_key_errors(self, mock_get):
        barrier = threading.Barrier(4)
        responses = {
            "GetOwnedGames": {"response": {}},
            "GetRecentlyPlayedGames": {"response": {"total_count": 0, "games": []}},
            "GetPlayerBans": {
                "players": [
                    {
                        "CommunityBanned": False,
                        "VACBanned": False,
                        "NumberOfVACBans": 0,
                        "DaysSinceLastBan": 0,
                        "EconomyBan": "none",
                    }
                ]
            },
            "GetSteamLevel": {"response": {"player_level": 45}},
        }

        def fake_get(url, **kwargs):
            barrier.wait(timeout=2)
            endpoint_name = url.split("/")[-3]
            response = type(
                "FakeResponse",
                (),
                {
                    "ok": True,
                    "raise_for_status": lambda self: None,
                    "json": lambda self: responses[endpoint_name],
                },
            )()
            return response

        mock_get.side_effect = fake_get
        result = SteamAPIService().get_details(STEAM64ID)

        self.assertTrue(result["games_private"])
        self.assertEqual(result["top_games"], [])
        self.assertEqual(result["total_games"], 0)
        self.assertEqual(result["total_playtime_hours"], 0)
        self.assertEqual(result["recent_games"], [])
        self.assertEqual(result["steam_level"], 45)
        self.assertEqual(mock_get.call_count, 4)
        for call in mock_get.call_args_list:
            self.assertEqual(call.kwargs["timeout"], 5)
        bans_call = next(
            call
            for call in mock_get.call_args_list
            if "GetPlayerBans" in call.args[0]
        )
        self.assertEqual(bans_call.kwargs["params"]["steamids"], STEAM64ID)

    @patch(
        "profiles.services.steam_api.requests.get",
        side_effect=requests.Timeout,
    )
    def test_maps_steam_timeout(self, mock_get):
        with self.assertRaises(ExternalServiceTimeout):
            SteamAPIService().get_details(STEAM64ID)

    @patch("profiles.services.steam_api.requests.get")
    def test_maps_steam_auth_failure_to_bad_gateway(self, mock_get):
        mock_get.return_value.raise_for_status.side_effect = requests.HTTPError(
            "403 Forbidden"
        )

        with self.assertRaises(ExternalServiceError):
            SteamAPIService()._get_json(
                "IPlayerService/GetSteamLevel/v1/",
                STEAM64ID,
            )

    def test_converts_games_and_playtime(self):
        service = SteamAPIService()
        details = service._build_details(
            STEAM64ID,
            {
                "owned": {
                    "response": {
                        "game_count": 1,
                        "games": [
                            {
                                "appid": 440,
                                "name": "Team Fortress 2",
                                "playtime_forever": 30738,
                                "img_icon_url": "hash",
                            }
                        ],
                    }
                },
                "recent": {
                    "response": {
                        "games": [
                            {
                                "appid": 440,
                                "name": "Team Fortress 2",
                                "playtime_2weeks": 60,
                                "playtime_forever": 30738,
                                "img_icon_url": "hash",
                            }
                        ]
                    }
                },
                "bans": {
                    "players": [
                        {
                            "CommunityBanned": False,
                            "VACBanned": False,
                            "NumberOfVACBans": 0,
                            "DaysSinceLastBan": 0,
                            "EconomyBan": "none",
                        }
                    ]
                },
                "level": {"response": {"player_level": 45}},
            },
        )

        self.assertEqual(details["top_games"][0]["playtime_hours"], 512.3)
        self.assertEqual(details["recent_games"][0]["playtime_2weeks_hours"], 1.0)
        self.assertEqual(
            details["top_games"][0]["icon_url"],
            "https://media.steampowered.com/steamcommunity/public/images/apps/440/hash.jpg",
        )
