from django.utils import timezone

LISTENING_PLAN_IDS = (
    "87a33a55-571b-464e-b60a-d187d89ab2ee",
    "bd026ad1-0421-4f68-a6e2-b207268fa532",
)


def listening_subscriptions(user):
    return user.subscriptions.filter(plan_id__in=LISTENING_PLAN_IDS)


def active_listening_subscriptions(user):
    now = timezone.now()
    return listening_subscriptions(user).filter(status="ACTIVE", started_at__lte=now, expires_at__gt=now)


def audio_ad_free(user):
    return user.is_authenticated and active_listening_subscriptions(user).exists()
