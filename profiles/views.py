import hashlib

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from guardian.shortcuts import assign_perm, get_objects_for_user
from rest_framework import generics, permissions, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SavedProfile
from .serializers import (
    ProfileDetailsSerializer,
    ProfileSerializer,
    RegistrationSerializer,
    SavedProfileSerializer,
)
from .services.playerdb import PlayerDBService, normalize_query
from .services.steam_api import SteamAPIService


def _query_cache_key(query):
    digest = hashlib.sha256(query.casefold().encode("utf-8")).hexdigest()
    return f"steam_query_{digest}"


class ProfileLookupView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses=ProfileSerializer)
    def get(self, request, query):
        try:
            normalized_query = normalize_query(query)
        except ValueError as exc:
            raise ValidationError({"query": str(exc)}) from exc

        alias_key = _query_cache_key(normalized_query)
        cached_steam64id = cache.get(alias_key)
        if cached_steam64id:
            cached_profile = cache.get(f"steam_profile_{cached_steam64id}")
            if cached_profile is not None:
                return Response(ProfileSerializer(cached_profile).data)
            cache.delete(alias_key)

        profile = PlayerDBService().get_profile(normalized_query)
        cache.set(
            f"steam_profile_{profile['steam64id']}",
            profile,
            timeout=settings.CACHE_TTL_SECONDS,
        )
        cache.set(
            alias_key,
            profile["steam64id"],
            timeout=settings.CACHE_TTL_SECONDS,
        )
        return Response(ProfileSerializer(profile).data)


class ProfileDetailsView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses=ProfileDetailsSerializer)
    def get(self, request, steam64id):
        if len(steam64id) != 17 or not steam64id.isdigit():
            raise ValidationError(
                {"steam64id": "Debe contener exactamente 17 digitos numericos."}
            )

        cache_key = f"steam_details_{steam64id}"
        cached_details = cache.get(cache_key)
        if cached_details is not None:
            return Response(ProfileDetailsSerializer(cached_details).data)

        details = SteamAPIService().get_details(steam64id)
        cache.set(cache_key, details, timeout=settings.CACHE_TTL_SECONDS)
        return Response(ProfileDetailsSerializer(details).data)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [permissions.AllowAny]


class SavedProfilePermission(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            permission = "view_savedprofile"
        elif request.method in ("PUT", "PATCH"):
            permission = "change_savedprofile"
        elif request.method == "DELETE":
            permission = "delete_savedprofile"
        else:
            return False
        return request.user.has_perm(f"profiles.{permission}", obj)


class SavedProfileViewSet(viewsets.ModelViewSet):
    serializer_class = SavedProfileSerializer
    permission_classes = [SavedProfilePermission]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return get_objects_for_user(
            self.request.user,
            "profiles.view_savedprofile",
            klass=SavedProfile,
            use_groups=False,
        )

    def perform_create(self, serializer):
        saved_profile = serializer.save(user=self.request.user)
        assign_perm("view_savedprofile", self.request.user, saved_profile)
        assign_perm("delete_savedprofile", self.request.user, saved_profile)

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())
        obj = get_object_or_404(queryset, pk=self.kwargs["pk"])
        self.check_object_permissions(self.request, obj)
        return obj
