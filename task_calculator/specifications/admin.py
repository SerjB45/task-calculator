from django.contrib import admin

from .models import Specification, SpecificationItem
from .services import (
    delete_specification,
    delete_specification_item,
    save_specification,
    save_specification_item,
)


class AuditAdmin(admin.ModelAdmin):
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

    def save_model(self, request, obj, form, change):
        if isinstance(obj, Specification):
            save_specification(obj, request.user, is_new=not change)
        else:
            save_specification_item(obj, request.user, is_new=not change)

    def delete_model(self, request, obj):
        if isinstance(obj, Specification):
            delete_specification(obj)
        else:
            delete_specification_item(obj)


class SpecificationItemInline(admin.TabularInline):
    model = SpecificationItem
    extra = 0
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

    def has_delete_permission(self, request, obj=None):
        if obj and obj.items.filter(task_detail__isnull=False).exists():
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Specification)
class SpecificationAdmin(AuditAdmin):
    list_display = ('title', 'task', 'created_by', 'updated_at')
    inlines = (SpecificationItemInline,)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.items.filter(task_detail__isnull=False).exists():
            return False
        return super().has_delete_permission(request, obj)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for instance in instances:
            save_specification_item(
                instance,
                request.user,
                is_new=not instance.pk,
            )
        for instance in formset.deleted_objects:
            delete_specification_item(instance)
        formset.save_m2m()

@admin.register(SpecificationItem)
class SpecificationItemAdmin(AuditAdmin):
    list_display = ('title', 'specification', 'position', 'task_detail')

    def has_delete_permission(self, request, obj=None):
        if obj and obj.task_detail_id:
            return False
        return super().has_delete_permission(request, obj)

    def delete_model(self, request, obj):
        delete_specification_item(obj)
