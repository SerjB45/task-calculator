from django.urls import path

from .views import (
    InfoByRateCreateView,
    InfoByRateDeleteView,
    InfoByRateUpdateView,
    info_by_rate,
)


urlpatterns = [
    path('', info_by_rate, name='info_by_rate'),
    path(
        'create/',
        InfoByRateCreateView.as_view(),
        name='create_info_by_rate',
    ),
    path(
        'delete/<int:pk>/',
        InfoByRateDeleteView.as_view(),
        name='delete_info_by_rate',
    ),
    path(
        'edit/<int:pk>/',
        InfoByRateUpdateView.as_view(),
        name='edit_info_by_rate',
    ),
]
