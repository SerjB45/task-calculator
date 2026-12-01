from django.contrib import admin

from .models import Specification, SpecificationItem


class AuditAdmin(admin.ModelAdmin):
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


class SpecificationItemInline(admin.TabularInline):
    model = SpecificationItem
    extra = 0
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')


@admin.register(Specification)
class SpecificationAdmin(AuditAdmin):
    list_display = ('title', 'task', 'created_by', 'updated_at')
    inlines = (SpecificationItemInline,)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for instance in instances:
            instance.updated_by = request.user
            if not instance.pk:
                instance.created_by = request.user
            instance.save()
        for instance in formset.deleted_objects:
            instance.delete()
        formset.save_m2m()


@admin.register(SpecificationItem)
class SpecificationItemAdmin(AuditAdmin):
    list_display = ('title', 'specification', 'position', 'task_detail')
