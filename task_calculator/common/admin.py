from django.contrib import admin


class AuditAdminMixin(admin.ModelAdmin):
    """Базовый миксин для автоматической установки audit-полей при сохранении."""

    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
