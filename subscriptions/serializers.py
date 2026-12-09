from rest_framework import serializers

from .entitlements import LISTENING_PLAN_IDS
from .models import (
    SubscriptionPlan,
    Subscription,
)


class SubscriptionPlanSerializer(
    serializers.ModelSerializer
):
    listening_checkout = serializers.SerializerMethodField()

    def get_listening_checkout(self, plan) -> bool:
        return plan.is_active and str(plan.pk) in LISTENING_PLAN_IDS

    class Meta:
        model = SubscriptionPlan

        fields = [
            "id",
            "name",
            "description",
            "price",
            "duration_days",
            "listening_capacity",
            "listening_checkout",
        ]


class SubscriptionSerializer(
    serializers.ModelSerializer
):

    plan = SubscriptionPlanSerializer(
        read_only=True
    )

    is_active = serializers.BooleanField(
        source="is_active_subscription",
        read_only=True
    )

    class Meta:
        model = Subscription

        fields = [
            "id",
            "plan",
            "status",
            "started_at",
            "expires_at",
            "is_active",
            "created_at",
        ]