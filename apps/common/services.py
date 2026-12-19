def assign_changes(instance, data):
    """Assign validated data and return the names of fields whose values changed."""
    changed = sorted(field for field, value in data.items() if getattr(instance, field) != value)
    for field, value in data.items():
        setattr(instance, field, value)
    return changed


def apply_updates(instance, data):
    changed = assign_changes(instance, data)
    instance.save()
    return changed
