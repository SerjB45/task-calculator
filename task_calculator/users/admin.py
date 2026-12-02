from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import MyUser


@admin.register(MyUser)
class MyUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Роль приложения', {'fields': ('is_manager',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Роль приложения', {'fields': ('is_manager',)}),
    )
