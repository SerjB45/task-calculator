from django.contrib import admin
from django.contrib.auth import urls as auth_urls
from django.contrib.auth import views as auth_views
from django.urls import include, path

auth_urlpatterns = [
    path(
        'login/',
        auth_views.LoginView.as_view(
            redirect_authenticated_user=True,
            template_name='users/login.html',
        ),
        name='login',
    ),
    *[
        pattern
        for pattern in auth_urls.urlpatterns
        if pattern.name != 'login'
    ],
]

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include(auth_urlpatterns)),
    path('users/', include('users.urls')),
    path('info-by-rate/', include('methodologies.urls')),
    path('tracking/', include('task_tracking.urls')),
    path('specifications/', include('specifications.urls')),
    path('', include('calculator.api.urls')),
]
