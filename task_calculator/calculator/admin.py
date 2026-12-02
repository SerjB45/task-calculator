from django.contrib import admin

from common.admin import AuditAdminMixin
from .services import delete_task_detail, update_task_detail
from .models import Task, TaskDetail, TypeStages


class TaskDetailAuditAdmin(AuditAdminMixin):
    """AuditAdmin с обработкой TaskDetail через сервисы."""

    def save_model(self, request, obj, form, change):
        if isinstance(obj, TaskDetail):
            update_task_detail(obj, request.user)
            return
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        if isinstance(obj, TaskDetail):
            delete_task_detail(obj, request.user)
            return
        super().delete_model(request, obj)


class TaskAdmin(AuditAdminMixin):
    readonly_fields = AuditAdminMixin.readonly_fields + (
        'status',
        'started_at',
        'completed_at',
    )


class TaskDetailAdmin(TaskDetailAuditAdmin):
    readonly_fields = AuditAdminMixin.readonly_fields + ('status',)


admin.site.register(Task, TaskAdmin)
admin.site.register(TaskDetail, TaskDetailAdmin)
admin.site.register(TypeStages, AuditAdminMixin)
