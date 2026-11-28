from django.urls import path
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema


class MobileOTPDeferredView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(request=None, responses={503: None})
    def post(self, request):
        return Response({"code": "mobile_otp_unavailable", "detail": "Mobile authentication is not available."}, status=503)


urlpatterns = [
    path(route + "/", MobileOTPDeferredView.as_view(), name="mobile-" + route)
    for route in ("request-otp", "verify-otp", "register")
]
