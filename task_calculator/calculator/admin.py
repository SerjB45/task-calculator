from django.contrib import admin

from .models import (
    InfoByRate,
    Methodology,
    MyUser,
    Task,
    TaskDetail,
    TypeStages,
)

admin.site.register(InfoByRate)
admin.site.register(Methodology)
admin.site.register(Task)
admin.site.register(TaskDetail)
admin.site.register(TypeStages)
admin.site.register(MyUser)
