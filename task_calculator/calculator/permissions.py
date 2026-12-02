def can_edit_task(user, task):
    return (
        user.is_authenticated
        and (
            user.is_superuser
            or user.is_manager
            or task.created_by_id == user.id
            or task.assigned_to_id == user.id
        )
    )
