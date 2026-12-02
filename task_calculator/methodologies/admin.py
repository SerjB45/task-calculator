from django.contrib import admin

from common.admin import AuditAdminMixin
from .models import InfoByRate, Methodology


admin.site.register(InfoByRate, AuditAdminMixin)
admin.site.register(Methodology, AuditAdminMixin)
