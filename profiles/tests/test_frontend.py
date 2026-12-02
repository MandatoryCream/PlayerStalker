from unittest.mock import patch
from urllib.parse import quote

from django.test import SimpleTestCase

PROFILE = {
    "steam64id": "76561197960287930",
    "steam2id": "STEAM_0:0:11101",
    "steam3id": "[U:1:22202]",
    "username": "Rabscuttle",
    "avatar": None,
    "profile_url": "https://steamcommunity.com/id/gabelogannewell/",
    "is_public": True,
    "created_at": None,
}


class PlayerStalkerHomePageTests(SimpleTestCase):
    def test_homepage_renders_search_ui_and_static_assets(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "profiles/index.html")
        self.assertContains(response, "Encuentra el perfil.")
        self.assertContains(response, "Cargar estadísticas")
        self.assertContains(response, "/static/profiles/css/app.css")
        self.assertContains(response, "/static/profiles/js/app.js")

    @patch("profiles.views.PlayerDBService.get_profile", return_value=PROFILE)
    def test_api_accepts_a_url_encoded_steam_profile_url(self, mock_profile):
        query = quote("https://steamcommunity.com/id/gabelogannewell/", safe="")

        response = self.client.get(f"/api/steam/profile/{query}/")

        self.assertEqual(response.status_code, 200)
        mock_profile.assert_called_once_with("gabelogannewell")

