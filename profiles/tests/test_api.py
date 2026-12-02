from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from profiles.exceptions import ProfileNotFound

STEAM64ID = "76561197960287930"
PROFILE = {
    "steam64id": STEAM64ID,
    "steam2id": "STEAM_0:0:11101",
    "steam3id": "[U:1:22202]",
    "username": "Rabscuttle",
    "avatar": "https://example.test/avatar.jpg",
    "profile_url": "https://steamcommunity.com/id/gabelogannewell/",
    "is_public": True,
    "created_at": 1063407589,
}
DETAILS = {
    "steam64id": STEAM64ID,
    "steam_level": 45,
    "games_private": True,
    "total_games": 0,
    "total_playtime_hours": 0,
    "top_games": [],
    "recent_games": [],
    "bans": {
        "community_banned": False,
        "vac_banned": False,
        "number_of_vac_bans": 0,
        "days_since_last_ban": 0,
        "economy_ban": "none",
    },
}


class ProfileEndpointTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    @patch("profiles.views.SteamAPIService.get_details")
    @patch("profiles.views.PlayerDBService.get_profile", return_value=PROFILE)
    def test_basic_profile_is_cached_and_does_not_fetch_steam_details(
        self,
        mock_profile,
        mock_details,
    ):
        url = "/api/steam/profile/gabelogannewell/"

        first_response = self.client.get(url)
        second_response = self.client.get(url)

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(first_response.json()["steam64id"], STEAM64ID)
        self.assertEqual(second_response.status_code, 200)
        mock_profile.assert_called_once_with("gabelogannewell")
        mock_details.assert_not_called()

    @patch("profiles.views.SteamAPIService.get_details", return_value=DETAILS)
    @override_settings(STEAM_API_KEY="test-key")
    def test_details_are_lazy_and_cached(self, mock_details):
        url = f"/api/steam/profile/{STEAM64ID}/details/"

        first_response = self.client.get(url)
        second_response = self.client.get(url)

        self.assertEqual(first_response.status_code, 200)
        self.assertTrue(first_response.json()["games_private"])
        self.assertEqual(second_response.status_code, 200)
        mock_details.assert_called_once_with(STEAM64ID)

    def test_details_reject_non_17_digit_ids(self):
        response = self.client.get("/api/steam/profile/not-an-id/details/")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "validation_error")

    @patch(
        "profiles.views.PlayerDBService.get_profile",
        side_effect=ProfileNotFound(),
    )
    def test_player_not_found_uses_standard_error_shape(self, mock_profile):
        response = self.client.get("/api/steam/profile/unknown/")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "profile_not_found")


class SavedProfileEndpointTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="alice",
            password="SteamProfileTestPassword2026!",
        )

    def _login(self):
        response = self.client.post(
            "/api/token/",
            {
                "username": "alice",
                "password": "SteamProfileTestPassword2026!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}"
        )

    def test_saved_profiles_require_jwt_and_are_owner_scoped(self):
        anonymous_response = self.client.post(
            "/api/saved-profiles/",
            {"steam64id": STEAM64ID},
            format="json",
        )
        self.assertEqual(anonymous_response.status_code, 401)

        self._login()
        create_response = self.client.post(
            "/api/saved-profiles/",
            {"steam64id": STEAM64ID},
            format="json",
        )
        self.assertEqual(create_response.status_code, 201)
        saved_id = create_response.json()["id"]

        duplicate_response = self.client.post(
            "/api/saved-profiles/",
            {"steam64id": STEAM64ID},
            format="json",
        )
        self.assertEqual(duplicate_response.status_code, 400)

        self.client.credentials()
        other_user = get_user_model().objects.create_user(
            username="bob",
            password="AnotherSteamPassword2026!",
        )
        token_response = self.client.post(
            "/api/token/",
            {
                "username": "bob",
                "password": "AnotherSteamPassword2026!",
            },
            format="json",
        )
        self.assertEqual(token_response.status_code, 200)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token_response.json()['access']}"
        )

        self.assertEqual(self.client.get("/api/saved-profiles/").json(), [])
        self.assertEqual(
            self.client.get(f"/api/saved-profiles/{saved_id}/").status_code,
            404,
        )
        self.assertNotEqual(other_user.pk, self.user.pk)
