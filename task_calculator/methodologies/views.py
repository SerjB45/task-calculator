from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, UpdateView

from . import repositories
from .forms import InfoByRateForm
from .models import InfoByRate
from .services import delete_estimate, save_estimate


class ManagerRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not (
            request.user.is_manager or request.user.is_superuser
        ):
            raise PermissionDenied(
                'У вас нет прав для доступа к этой странице.'
            )
        return super().dispatch(request, *args, **kwargs)


@login_required
def info_by_rate(request):
    selected_methodology_id = request.GET.get('methodology', '')
    context = {
        'info': repositories.list_estimates(
            methodology_id=selected_methodology_id or None,
        ),
        'methodologies': repositories.list_methodologies(),
        'selected_methodology_id': selected_methodology_id,
    }
    return render(request, 'methodologies/info_by_rate.html', context)


class InfoByRateCreateView(ManagerRequiredMixin, CreateView):
    model = InfoByRate
    form_class = InfoByRateForm
    template_name = 'methodologies/info_by_rate_form.html'
    success_url = reverse_lazy('info_by_rate')

    def form_valid(self, form):
        save_estimate(form.save(commit=False), self.request.user)
        return redirect(self.get_success_url())


class InfoByRateUpdateView(ManagerRequiredMixin, UpdateView):
    model = InfoByRate
    form_class = InfoByRateForm
    template_name = 'methodologies/info_by_rate_form.html'
    success_url = reverse_lazy('info_by_rate')

    def form_valid(self, form):
        save_estimate(form.save(commit=False), self.request.user)
        return redirect(self.get_success_url())


class InfoByRateDeleteView(ManagerRequiredMixin, DeleteView):
    model = InfoByRate
    template_name = 'shared/delete_confirmation.html'
    success_url = reverse_lazy('info_by_rate')

    def form_valid(self, form):
        delete_estimate(self.object)
        return redirect(self.get_success_url())
