from . import repositories


def save_estimate(estimate, actor):
    if estimate.pk is None:
        estimate.created_by = actor
    estimate.updated_by = actor
    return repositories.save_estimate(estimate)


def delete_estimate(estimate):
    repositories.delete_estimate(estimate)
