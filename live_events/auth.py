from rest_framework.authentication import SessionAuthentication
from users.views import CustomTokenObtainPairView, CustomTokenRefreshView


class CookieOnlyResponse:
    def post(self, request, *args, **kwargs):
        SessionAuthentication().enforce_csrf(request)
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            response.data = {"authenticated": True}
        response["Cache-Control"] = "no-store"
        return response


class LiveLogin(CookieOnlyResponse, CustomTokenObtainPairView):
    pass


class LiveRefresh(CookieOnlyResponse, CustomTokenRefreshView):
    pass
