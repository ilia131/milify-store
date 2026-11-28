from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404

from .models import CustomerAddress


@transaction.atomic
def save_address(user, fields, pk=None):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    addresses = CustomerAddress.objects.filter(user=user)
    instance = get_object_or_404(addresses, pk=pk) if pk else CustomerAddress(user=user)
    if fields.get("is_default"):
        addresses.exclude(pk=pk).update(is_default=False)
    elif not pk and not addresses.exists():
        fields = {**fields, "is_default": True}
    if instance.is_default and fields.get("is_default") is False:
        fields = {**fields, "is_default": True}
    for field, value in fields.items():
        setattr(instance, field, value)
    instance.save()
    return instance


@transaction.atomic
def delete_address(user, pk):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    addresses = CustomerAddress.objects.filter(user=user)
    removed = get_object_or_404(addresses, pk=pk)
    was_default = removed.is_default
    removed.delete()
    if was_default:
        replacement = addresses.order_by("pk").first()
        if replacement:
            addresses.filter(pk=replacement.pk).update(is_default=True)
