from django.contrib import admin

from .models import SEOPage


@admin.register(SEOPage)
class SEOPageAdmin(admin.ModelAdmin):
    list_display = ("title", "page_type", "object_id", "is_indexable", "is_active")
    list_filter = ("page_type", "is_indexable", "is_active")
    search_fields = ("title", "slug", "object_id")
