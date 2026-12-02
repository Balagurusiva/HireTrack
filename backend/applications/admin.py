from django.contrib import admin

from .models import Application


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    # Columns on the list page
    list_display = ("role", "company", "status", "user", "applied_date", "created_at")
    # Sidebar filters
    list_filter = ("status",)
    # Search box
    search_fields = ("company", "role", "user__email")
    # Load each row's user in the same query (avoids one extra query per row)
    list_select_related = ("user",)
    # Shown on the edit page but not editable
    readonly_fields = ("created_at", "updated_at")
