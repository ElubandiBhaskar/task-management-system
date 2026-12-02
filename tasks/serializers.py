"""Turn a task into the plain dict the API returns (and back into form values for PATCH)."""
from django.utils import timezone

from .models import Task


def is_overdue(task):
    return bool(
        task.due_date
        and task.status != Task.Status.COMPLETED
        and task.due_date < timezone.localdate()
    )


def task_to_dict(task):
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date,
        "is_overdue": is_overdue(task),
        "completed_at": task.completed_at,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


def task_form_values(task):
    return {
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else None,
    }
