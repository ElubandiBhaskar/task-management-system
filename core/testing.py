"""Helpers shared by the test suites."""
import json
from datetime import timedelta

from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone

from accounts.models import User
from tasks.models import Task

PASSWORD = "Str0ng-pass-2026!"


def make_user(email="alice@example.com", first_name="Alice", **extra):
    return User.objects.create_user(email=email, password=PASSWORD, first_name=first_name, **extra)


def make_task(owner, title="A task", **extra):
    extra.setdefault("status", Task.Status.TODO)
    if extra["status"] == Task.Status.COMPLETED:
        extra.setdefault("completed_at", timezone.now())
    return Task.objects.create(owner=owner, title=title, **extra)


def days_from_today(n):
    return timezone.localdate() + timedelta(days=n)


class ApiTestCase(TestCase):
    """A logged-in client for alice and a second user, bob, for the "can't see it" tests."""

    def setUp(self):
        cache.clear()  # the login throttle counts live in the cache
        self.alice = make_user("alice@example.com", "Alice")
        self.bob = make_user("bob@example.com", "Bob")
        self.client.force_login(self.alice)

    def call(self, method, path, data=None, client=None):
        client = client or self.client
        body = json.dumps(data) if data is not None else None
        return client.generic(method, path, body, content_type="application/json")

    def get(self, path, **params):
        return self.client.get(path, params)

    def post(self, path, data=None, client=None):
        return self.call("POST", path, data if data is not None else {}, client)

    def patch(self, path, data):
        return self.call("PATCH", path, data)

    def delete(self, path):
        return self.client.delete(path)

    def as_bob(self):
        client = Client()
        client.force_login(self.bob)
        return client
