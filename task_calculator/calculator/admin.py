from django.contrib import admin

from .models import (
    InfoByRate,
    Methodology,
    MyUser,
    Task,
    TaskDetail,
    TypeStages,
)


class AuditAdmin(admin.ModelAdmin):
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


admin.site.register(InfoByRate, AuditAdmin)
admin.site.register(Methodology, AuditAdmin)
admin.site.register(Task, AuditAdmin)
admin.site.register(TaskDetail, AuditAdmin)
admin.site.register(TypeStages, AuditAdmin)
admin.site.register(MyUser)
