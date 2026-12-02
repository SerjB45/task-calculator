from django.contrib import admin

from .models import TaskDetailStatusHistory, TaskStatusHistory, TimeEntry


class ReadOnlyHistoryAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TaskStatusHistory)
class TaskStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'task',
        'previous_status',
        'new_status',
        'changed_by',
        'changed_at',
    )
    list_filter = ('new_status', 'changed_at')
    readonly_fields = (
        'task',
        'previous_status',
        'new_status',
        'changed_by',
        'changed_at',
        'comment',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TaskDetailStatusHistory)
class TaskDetailStatusHistoryAdmin(ReadOnlyHistoryAdmin):
    list_display = (
        'task_detail',
        'previous_status',
        'new_status',
        'changed_by',
        'changed_at',
    )
    list_filter = ('new_status', 'changed_at')
    readonly_fields = (
        'task_detail',
        'previous_status',
        'new_status',
        'changed_by',
        'changed_at',
        'comment',
    )


@admin.register(TimeEntry)
class TimeEntryAdmin(admin.ModelAdmin):
    list_display = ('task_detail', 'duration', 'logged_by', 'logged_at')
    list_filter = ('logged_at',)
    readonly_fields = (
        'task_detail',
        'duration',
        'note',
        'logged_by',
        'logged_at',
        'updated_by',
        'updated_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
