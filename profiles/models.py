from django.conf import settings
from django.db import models


class SavedProfile(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_steam_profiles",
    )
    steam64id = models.CharField(max_length=17)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "steam64id"],
                name="unique_saved_steam_profile_per_user",
            )
        ]

    def __str__(self):
        return f"{self.steam64id} ({self.user})"
