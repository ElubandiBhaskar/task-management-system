from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from tasks.models import Task

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Demo-pass-2026!"

# (title, status, priority, due offset in days from today or None)
SAMPLE = [
    ("Finish project report", "in_progress", "high", 2),
    ("Pay electricity bill", "todo", "high", -1),
    ("Book dentist appointment", "todo", "medium", 5),
    ("Prepare presentation slides", "in_progress", "medium", 0),
    ("Renew gym membership", "todo", "low", 10),
    ("Clean up the inbox", "completed", "low", -3),
    ("Submit expense claim", "completed", "medium", -6),
    ("Read a chapter of Django docs", "todo", "low", None),
]


class Command(BaseCommand):
    help = "Create a demo user with some sample tasks (safe to run more than once)."

    @transaction.atomic
    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(email=DEMO_EMAIL, defaults={"first_name": "Demo"})
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        elif user.tasks.exists():
            self.stdout.write("Demo data already there, nothing to do.")
            return

        today = timezone.localdate()
        for title, status, priority, offset in SAMPLE:
            Task.objects.create(
                owner=user, title=title, status=status, priority=priority,
                due_date=today + timedelta(days=offset) if offset is not None else None,
                completed_at=timezone.now() - timedelta(days=1) if status == "completed" else None,
            )
        self.stdout.write(self.style.SUCCESS(f"Demo user ready: {DEMO_EMAIL} / {DEMO_PASSWORD}"))
