from .models import InfoByRate, Methodology


def list_methodologies():
    return Methodology.objects.order_by('name')


def list_estimates(*, methodology_id=None):
    estimates = InfoByRate.objects.select_related(
        'name_stage_info',
        'methodology',
    )
    if methodology_id:
        estimates = estimates.filter(methodology_id=methodology_id)
    return estimates


def save_estimate(estimate):
    estimate.save()
    return estimate


def delete_estimate(estimate):
    estimate.delete()
