from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

ROLES = {
    "STORE_ADMIN": {"catalog", "orders", "shipping", "returns", "delivery", "finance", "users"},
    "PRODUCT_MANAGER": {"catalog"},
    "ORDER_MANAGER": {"orders", "shipping", "returns", "delivery"},
    "SUPPORT": {"orders"},
}


def capabilities(user):
    if not user.is_authenticated or not user.is_active or not user.is_staff:
        return set()
    if user.is_superuser:
        return {*ROLES["STORE_ADMIN"], "private", "settings", "refund", "artist_payouts"}
    rights = set().union(*(ROLES.get(group, set()) for group in user.groups.values_list("name", flat=True)))
    if user.has_perm("artist_merchandise.manage_artist_payouts"):
        rights.add("artist_payouts")
    return rights


class StoreAdminJWT(JWTAuthentication):
    def get_user(self, token):
        if token.get("scope") != "store_admin":
            raise AuthenticationFailed("Invalid admin session.")
        user = super().get_user(token)
        if not capabilities(user):
            raise PermissionDenied()
        return user


class AdminLoginSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        if not capabilities(user):
            raise AuthenticationFailed("Invalid admin credentials.")
        token = super().get_token(user)
        token["scope"] = "store_admin"
        return token


class AdminRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        StoreAdminJWT().get_user(RefreshToken(attrs["refresh"]))
        return super().validate(attrs)
