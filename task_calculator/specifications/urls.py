from django.urls import path

from . import views

urlpatterns = [
    path('', views.specification_list, name='specification_list'),
    path(
        'create/',
        views.specification_create,
        name='specification_create',
    ),
    path(
        '<int:pk>/',
        views.specification_detail,
        name='specification_detail',
    ),
    path(
        '<int:pk>/create-task/',
        views.specification_create_task,
        name='specification_create_task',
    ),
    path(
        '<int:pk>/edit/',
        views.specification_edit,
        name='specification_edit',
    ),
    path(
        '<int:pk>/delete/',
        views.specification_delete,
        name='specification_delete',
    ),
    path(
        '<int:pk>/export.docx',
        views.specification_export_docx,
        name='specification_export_docx',
    ),
    path(
        '<int:pk>/transfer/',
        views.specification_transfer,
        name='specification_transfer',
    ),
    path(
        '<int:pk>/items/add/',
        views.specification_item_create,
        name='specification_item_create',
    ),
    path(
        'items/<int:pk>/edit/',
        views.specification_item_edit,
        name='specification_item_edit',
    ),
    path(
        'items/<int:pk>/delete/',
        views.specification_item_delete,
        name='specification_item_delete',
    ),
]
