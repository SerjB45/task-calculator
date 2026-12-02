def save_estimate(estimate, actor):
    if estimate.pk is None:
        estimate.created_by = actor
    estimate.updated_by = actor
    estimate.save()


def delete_estimate(estimate):
    estimate.delete()
