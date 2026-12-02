from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from .forms import AdminUserCreationForm
from .services import create_user_account


@login_required
def create_user(request):
    if not request.user.is_superuser:
        raise PermissionDenied

    form = AdminUserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        create_user_account(form.save(commit=False))
        messages.success(request, 'Пользователь создан.')
        return redirect('create_user')

    return render(request, 'users/create_user.html', {'form': form})
