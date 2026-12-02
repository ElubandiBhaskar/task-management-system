"""
End-to-end check against a RUNNING server, using only the standard library.

    python scripts/smoke_test.py http://127.0.0.1:8000

It registers two throw-away users, drives the real HTTP API (sessions + CSRF, exactly like
the browser does) and exits with a non-zero code if anything is off.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
PASSWORD = "Smoke-test-pass-2026!"
failures = []
checks = 0


class Client:
    def __init__(self):
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def cookie(self, name):
        return next((c.value for c in self.jar if c.name == name), "")

    def call(self, method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(BASE + path, data=body, method=method)
        req.add_header("Content-Type", "application/json")
        req.add_header("X-CSRFToken", self.cookie("csrftoken"))
        try:
            with self.opener.open(req) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as err:
            raw = err.read()
            try:
                return err.code, json.loads(raw)
            except ValueError:
                return err.code, None

    def page(self, path):
        try:
            with self.opener.open(BASE + path) as resp:
                return resp.status, resp.geturl()
        except urllib.error.HTTPError as err:
            return err.code, path


def check(label, condition, extra=""):
    global checks
    checks += 1
    if condition:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {extra}")
        failures.append(label)


def main():
    stamp = int(time.time() * 1000)
    a, b = Client(), Client()
    a.page("/login/")  # picks up the CSRF cookie
    b.page("/login/")

    print("accounts")
    s, body = a.call("POST", "/api/auth/register/", {
        "first_name": "Smoke", "email": f"smoke-a-{stamp}@example.com",
        "password": PASSWORD, "password_confirm": PASSWORD})
    check("register user A", s == 201, (s, body))
    s, _ = a.call("GET", "/api/auth/me/")
    check("registration signs you in", s == 200)
    s, _ = a.call("POST", "/api/auth/register/", {
        "first_name": "Dup", "email": f"SMOKE-A-{stamp}@example.com",
        "password": PASSWORD, "password_confirm": PASSWORD})
    check("duplicate email (other case) is refused", s == 400)
    s, _ = b.call("POST", "/api/auth/register/", {
        "first_name": "Other", "email": f"smoke-b-{stamp}@example.com",
        "password": PASSWORD, "password_confirm": PASSWORD})
    check("register user B", s == 201)
    s, _ = a.call("POST", "/api/auth/register/", {
        "first_name": "Weak", "email": f"weak-{stamp}@example.com",
        "password": "12345678", "password_confirm": "12345678"})
    check("weak password refused", s == 400)

    print("tasks")
    s, t1 = a.call("POST", "/api/tasks/", {"title": "Write report", "priority": "high", "due_date": "2020-01-01"})
    check("create task", s == 201 and t1["status"] == "todo" and t1["is_overdue"] is True, (s, t1))
    s, t2 = a.call("POST", "/api/tasks/", {"title": "Book dentist", "priority": "low", "status": "in_progress"})
    s, t3 = a.call("POST", "/api/tasks/", {"title": "Old chore", "status": "completed", "due_date": "2020-01-02"})
    check("task created as completed gets completed_at", s == 201 and t3["completed_at"] and not t3["is_overdue"], (s, t3))
    s, _ = a.call("POST", "/api/tasks/", {"title": "   "})
    check("blank title refused", s == 400)
    s, _ = a.call("POST", "/api/tasks/", {"title": "x", "priority": "urgent"})
    check("invalid priority refused", s == 400)
    s, body = a.call("GET", "/api/tasks/?search=report")
    check("search", s == 200 and body["count"] == 1)
    s, body = a.call("GET", "/api/tasks/?status=todo&status=in_progress")
    check("multi-status filter", s == 200 and body["count"] == 2)
    s, body = a.call("GET", "/api/tasks/?priority=high")
    check("priority filter", s == 200 and body["count"] == 1)
    s, body = a.call("GET", "/api/tasks/?overdue=true")
    check("overdue filter (completed excluded)", s == 200 and [t["title"] for t in body["results"]] == ["Write report"], body)
    s, body = a.call("GET", "/api/tasks/?ordering=-priority")
    check("priority sorts High first", s == 200 and body["results"][0]["priority"] == "high")
    s, body = a.call("PATCH", f"/api/tasks/{t1['id']}/", {"status": "completed"})
    check("completing stamps completed_at and clears overdue", s == 200 and body["completed_at"] and not body["is_overdue"], body)
    s, body = a.call("PATCH", f"/api/tasks/{t1['id']}/", {"status": "todo"})
    check("reopening clears completed_at", s == 200 and body["completed_at"] is None)
    s, body = a.call("GET", "/api/stats/")
    check("dashboard numbers", s == 200 and body["total"] == 3 and body["completed"] == 1 and body["overdue"] == 1
          and body["completion_rate"] == 33 and body["open_by_priority"]["high"] == 1, body)

    print("isolation")
    s, _ = b.call("GET", f"/api/tasks/{t1['id']}/")
    check("B cannot read A's task (404)", s == 404)
    s, _ = b.call("PATCH", f"/api/tasks/{t1['id']}/", {"title": "hacked"})
    check("B cannot edit it (404)", s == 404)
    s, _ = b.call("DELETE", f"/api/tasks/{t1['id']}/")
    check("B cannot delete it (404)", s == 404)
    s, body = b.call("GET", "/api/tasks/")
    check("B's list is empty", s == 200 and body["count"] == 0)
    s, body = b.call("GET", "/api/stats/")
    check("B's dashboard is empty", s == 200 and body["total"] == 0)
    s, _ = a.call("DELETE", f"/api/tasks/{t2['id']}/")
    check("A can delete their own task", s == 204)

    print("session and csrf")
    s, _ = a.call("POST", "/api/auth/logout/")
    check("logout", s == 204)
    s, _ = a.call("GET", "/api/tasks/")
    check("API closed after logout (401)", s == 401)
    status, url = a.page("/tasks/")
    check("pages redirect to login after logout", "/login/" in url, url)
    fresh = Client()  # no CSRF cookie at all
    s, _ = fresh.call("POST", "/api/auth/login/", {"email": "x@example.com", "password": "x"})
    check("write without CSRF token is refused (403)", s == 403)
    s, body = a.call("POST", "/api/auth/login/", {"email": f"smoke-a-{stamp}@example.com", "password": PASSWORD, "next": "https://evil.example.com/"})
    check("login works and an off-site next is ignored", s == 200 and body["next"] == "/", (s, body))

    print(f"\n{checks - len(failures)}/{checks} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
