from django.urls import path

from . import views


urlpatterns = [
    path(
        'task/<int:task_id>/status/',
        views.change_status,
        name='change_task_status',
    ),
    path(
        'task/<int:task_id>/history/',
        views.status_history,
        name='task_status_history',
    ),
    path(
        'detail/<int:task_detail_id>/time/',
        views.add_time_entry,
        name='add_time_entry',
    ),
    path(
        'detail/<int:task_detail_id>/status/',
        views.change_detail_status,
        name='change_task_detail_status',
    ),
    path(
        'time/<int:entry_id>/edit/',
        views.edit_time_entry,
        name='edit_time_entry',
    ),
    path(
        'time/<int:entry_id>/delete/',
        views.remove_time_entry,
        name='delete_time_entry',
    ),
]
