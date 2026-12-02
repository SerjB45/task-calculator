from django.contrib import admin

from .services import delete_task_detail, update_task_detail
from .models import Task, TaskDetail, TypeStages


class AuditAdmin(admin.ModelAdmin):
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        if not change:
            obj.created_by = request.user
        if isinstance(obj, TaskDetail):
            update_task_detail(obj, request.user)
            return
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        if isinstance(obj, TaskDetail):
            delete_task_detail(obj, request.user)
            return
        super().delete_model(request, obj)


class TaskAdmin(AuditAdmin):
    readonly_fields = AuditAdmin.readonly_fields + (
        'status',
        'started_at',
        'completed_at',
    )


class TaskDetailAdmin(AuditAdmin):
    readonly_fields = AuditAdmin.readonly_fields + ('status',)


admin.site.register(Task, TaskAdmin)
admin.site.register(TaskDetail, TaskDetailAdmin)
admin.site.register(TypeStages, AuditAdmin)
