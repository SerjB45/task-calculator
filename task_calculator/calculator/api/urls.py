from django.urls import path

from . import views


urlpatterns = [
    path('', views.index, name='index'),
    path('create-task/', views.create_task, name='create_task'),
    path('task/<int:pk>/', views.task_details, name='task_details'),
    path('detail/<int:pk>/', views.detail_details, name='detail_details'),
    path(
        'detail/<int:pk>/estimate/',
        views.calculate_detail_estimate,
        name='calculate_detail_estimate',
    ),
    path('task/<int:pk>/assign/', views.assign_task, name='assign_task'),
    path('task/<int:pk>/claim/', views.claim_task, name='claim_task'),
    path(
        'task/<int:pk>/export/',
        views.export_task_report,
        name='export_task_report',
    ),
    path(
        'task/add-detail/<int:pk>/',
        views.add_detail,
        name='add_detail',
    ),
    path(
        'task/delete/<int:pk>/',
        views.delete_task,
        name='delete_task',
    ),
    path('task/edit/<int:pk>/', views.edit_task, name='edit_task'),
    path(
        'detail/delete/<int:pk>/',
        views.delete_detail,
        name='delete_detail',
    ),
    path('detail/edit/<int:pk>/', views.edit_detail, name='edit_detail'),
]
