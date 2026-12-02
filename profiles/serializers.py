from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import SavedProfile


class ProfileSerializer(serializers.Serializer):
    steam64id = serializers.CharField()
    steam2id = serializers.CharField(allow_null=True)
    steam3id = serializers.CharField(allow_null=True)
    username = serializers.CharField()
    avatar = serializers.CharField(allow_null=True, allow_blank=True)
    profile_url = serializers.URLField(allow_null=True)
    is_public = serializers.BooleanField(allow_null=True)
    created_at = serializers.IntegerField(allow_null=True)


class GameSerializer(serializers.Serializer):
    appid = serializers.IntegerField()
    name = serializers.CharField(allow_blank=True)
    playtime_hours = serializers.FloatField()
    icon_url = serializers.URLField(allow_null=True)


class RecentGameSerializer(serializers.Serializer):
    appid = serializers.IntegerField()
    name = serializers.CharField(allow_blank=True)
    playtime_2weeks_hours = serializers.FloatField()
    playtime_forever_hours = serializers.FloatField()
    icon_url = serializers.URLField(allow_null=True)


class BansSerializer(serializers.Serializer):
    community_banned = serializers.BooleanField()
    vac_banned = serializers.BooleanField()
    number_of_vac_bans = serializers.IntegerField()
    days_since_last_ban = serializers.IntegerField()
    economy_ban = serializers.CharField()


class ProfileDetailsSerializer(serializers.Serializer):
    steam64id = serializers.CharField()
    steam_level = serializers.IntegerField(allow_null=True)
    games_private = serializers.BooleanField()
    total_games = serializers.IntegerField()
    total_playtime_hours = serializers.FloatField()
    top_games = GameSerializer(many=True)
    recent_games = RecentGameSerializer(many=True)
    bans = BansSerializer()


class SavedProfileSerializer(serializers.ModelSerializer):
    steam64id = serializers.RegexField(r"^\d{17}$")

    class Meta:
        model = SavedProfile
        fields = ["id", "steam64id", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_steam64id(self, value):
        user = self.context["request"].user
        if SavedProfile.objects.filter(user=user, steam64id=value).exists():
            raise serializers.ValidationError("Este perfil ya esta guardado.")
        return value


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = get_user_model()
        fields = ["username", "password"]

    def create(self, validated_data):
        return get_user_model().objects.create_user(**validated_data)
