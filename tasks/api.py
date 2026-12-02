"""The JSON API: tasks and dashboard statistics."""
from datetime import timedelta

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from core.api import api, json_body, paginate, validate

from . import queries
from .forms import TaskForm
from .models import Task
from .serializers import task_form_values, task_to_dict


@api("GET", "POST")
def tasks(request):
    if request.method == "GET":
        return paginate(request, queries.task_list(request.user, request), task_to_dict)

    cleaned = validate(TaskForm(json_body(request)))
    status = cleaned["status"] or Task.Status.TODO
    task = Task.objects.create(
        owner=request.user,  # always the logged-in user, never taken from the body
        title=cleaned["title"],
        description=cleaned["description"],
        status=status,
        priority=cleaned["priority"] or Task.Priority.MEDIUM,
        due_date=cleaned["due_date"],
        # a task created already finished gets its completion time straight away
        completed_at=timezone.now() if status == Task.Status.COMPLETED else None,
    )
    return task_to_dict(task), 201


@api("GET", "PATCH", "PUT", "DELETE")
def task_detail(request, pk):
    task = get_object_or_404(queries.task_queryset(request.user), pk=pk)

    if request.method == "GET":
        return task_to_dict(task)

    if request.method == "DELETE":
        task.delete()
        return None

    data = {**task_form_values(task), **json_body(request)}
    cleaned = validate(TaskForm(data))

    old_status = task.status
    task.title = cleaned["title"]
    task.description = cleaned["description"]
    task.status = cleaned["status"] or old_status
    task.priority = cleaned["priority"] or task.priority
    task.due_date = cleaned["due_date"]
    if task.status != old_status:
        # stamp the moment it was finished, and clear the stamp if it is reopened
        task.completed_at = timezone.now() if task.status == Task.Status.COMPLETED else None
    task.save()
    return task_to_dict(task)


@api("GET")
def stats(request):
    all_tasks = queries.task_queryset(request.user)
    open_tasks = all_tasks.exclude(status=Task.Status.COMPLETED)
    today = timezone.localdate()

    counts = dict(all_tasks.values_list("status").annotate(n=Count("id")))
    by_status = {value: counts.get(value, 0) for value, _ in Task.Status.choices}
    priority_counts = dict(open_tasks.values_list("priority").annotate(n=Count("id")))
    by_priority = {value: priority_counts.get(value, 0) for value, _ in Task.Priority.choices}

    total = sum(by_status.values())
    completed = by_status[Task.Status.COMPLETED]

    deadlines = open_tasks.aggregate(
        overdue=Count("id", filter=Q(due_date__lt=today)),
        due_today=Count("id", filter=Q(due_date=today)),
        due_this_week=Count("id", filter=Q(due_date__gte=today, due_date__lte=today + timedelta(days=7))),
    )

    # what to look at next: overdue first, then soonest due; tasks without a date are left out
    upcoming = open_tasks.filter(due_date__isnull=False).order_by("due_date", "id")[:5]

    return {
        "total": total,
        "completed": completed,
        "open": total - completed,
        "completion_rate": round(completed * 100 / total) if total else 0,
        "by_status": by_status,
        "open_by_priority": by_priority,
        "overdue": deadlines["overdue"],
        "due_today": deadlines["due_today"],
        "due_this_week": deadlines["due_this_week"],
        "upcoming": [task_to_dict(t) for t in upcoming],
    }
