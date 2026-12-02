"""
Search, filtering and ordering for the task list. Everything starts from the logged-in
user's own tasks, which is the whole access-control story: another user's task is simply
not in the queryset.
"""
from functools import reduce
from operator import or_

from django.db.models import Case, F, IntegerField, Q, Value, When
from django.utils import timezone

from core.api import parse_bool, parse_choices, parse_date

from .models import Task

ORDERING_FIELDS = {"created_at", "updated_at", "due_date", "priority", "title", "status"}


def task_queryset(user):
    return Task.objects.filter(owner=user)


def overdue_q():
    """Has a due date before today and isn't completed."""
    return Q(due_date__lt=timezone.localdate()) & ~Q(status=Task.Status.COMPLETED)


def order(queryset, request, default="-created_at"):
    """
    ?ordering=-priority. Unknown fields are ignored. Empty due dates always sort last
    (MySQL puts NULLs first on ascending order) and `id` is the final tie-breaker, so rows
    with equal values can't repeat or vanish between pages.

    `priority` is special: the column holds "low"/"medium"/"high", which sort wrongly as
    text, so it is ranked numerically (high = 3).
    """
    requested = request.GET.get("ordering", "").strip()
    name = requested.lstrip("-")
    if name not in ORDERING_FIELDS:
        requested = default
        name = default.lstrip("-")
    descending = requested.startswith("-")

    if name == "priority":
        queryset = queryset.annotate(
            priority_rank=Case(
                When(priority=Task.Priority.HIGH, then=Value(3)),
                When(priority=Task.Priority.MEDIUM, then=Value(2)),
                default=Value(1),
                output_field=IntegerField(),
            )
        )
        name = "priority_rank"

    expression = F(name)
    first = expression.desc(nulls_last=True) if descending else expression.asc(nulls_last=True)
    return queryset.order_by(first, F("id").desc() if descending else F("id").asc())


def task_list(user, request):
    qs = task_queryset(user)

    # ?search=report budget -> every word must appear in the title or description
    for word in request.GET.get("search", "").split():
        qs = qs.filter(Q(title__icontains=word) | Q(description__icontains=word))

    statuses = parse_choices(request, "status", Task.Status.choices)
    if statuses:
        qs = qs.filter(status__in=statuses)

    priorities = parse_choices(request, "priority", Task.Priority.choices)
    if priorities:
        qs = qs.filter(priority__in=priorities)

    due_after = parse_date(request, "due_after")
    if due_after:
        qs = qs.filter(due_date__gte=due_after)
    due_before = parse_date(request, "due_before")
    if due_before:
        qs = qs.filter(due_date__lte=due_before)

    overdue = parse_bool(request, "overdue")
    if overdue is True:
        qs = qs.filter(overdue_q())
    elif overdue is False:
        qs = qs.exclude(overdue_q())  # includes tasks with no due date

    return order(qs, request)
