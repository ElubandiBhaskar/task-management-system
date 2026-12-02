from django.utils import timezone

from core.testing import ApiTestCase, days_from_today, make_task
from tasks.models import Task


def ids(response):
    return [row["id"] for row in response.json()["results"]]


def titles(response):
    return [row["title"] for row in response.json()["results"]]


class CreateTests(ApiTestCase):
    def create(self, **overrides):
        data = {"title": "Write report"}
        data.update(overrides)
        return self.post("/api/tasks/", data)

    def test_minimal_create_uses_defaults(self):
        r = self.create()
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertEqual((body["status"], body["priority"]), ("todo", "medium"))
        self.assertIsNone(body["due_date"])
        self.assertIsNone(body["completed_at"])
        self.assertFalse(body["is_overdue"])
        self.assertEqual(Task.objects.get().owner, self.alice)

    def test_all_fields(self):
        due = days_from_today(3).isoformat()
        r = self.create(description="Q3 numbers", status="in_progress", priority="high", due_date=due)
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertEqual((body["description"], body["status"], body["priority"], body["due_date"]), ("Q3 numbers", "in_progress", "high", due))

    def test_response_shape(self):
        self.assertEqual(set(self.create().json()), {
            "id", "title", "description", "status", "priority", "due_date",
            "is_overdue", "completed_at", "created_at", "updated_at",
        })

    def test_title_is_required_trimmed_and_limited(self):
        self.assertEqual(self.create(title="   ").status_code, 400)
        self.assertEqual(self.post("/api/tasks/", {}).status_code, 400)
        self.assertEqual(self.create(title="x" * 201).status_code, 400)
        self.assertEqual(self.create(title="  Hello  ").json()["title"], "Hello")
        self.assertEqual(self.create(title="x" * 200).status_code, 201)

    def test_invalid_choices_and_dates(self):
        for bad in [{"status": "done"}, {"priority": "urgent"}, {"due_date": "tomorrow"}, {"due_date": "2026-13-40"}]:
            r = self.create(**bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn(next(iter(bad)), r.json()["errors"])
        self.assertEqual(Task.objects.count(), 0)

    def test_null_due_date_and_empty_description_are_fine(self):
        self.assertEqual(self.create(due_date=None, description="").status_code, 201)

    def test_task_created_completed_gets_a_completion_time(self):
        body = self.create(status="completed").json()
        self.assertIsNotNone(body["completed_at"])

    def test_completed_at_cannot_be_set_by_the_client(self):
        body = self.create(completed_at="2020-01-01T00:00:00Z").json()
        self.assertIsNone(body["completed_at"])

    def test_owner_and_id_in_the_body_are_ignored(self):
        r = self.create(owner=self.bob.id, id=9999)
        self.assertEqual(r.status_code, 201)
        task = Task.objects.get()
        self.assertEqual(task.owner, self.alice)
        self.assertNotEqual(task.id, 9999)

    def test_emoji_and_non_latin_text_survive(self):
        r = self.create(title="बिल भरना 🧾", description="ありがとう")
        self.assertEqual(r.status_code, 201)
        task = Task.objects.get()
        self.assertEqual((task.title, task.description), ("बिल भरना 🧾", "ありがとう"))


class UpdateTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.task = make_task(self.alice, "Pay bill", priority="high", due_date=days_from_today(2))
        self.url = f"/api/tasks/{self.task.id}/"

    def test_patch_changes_only_what_was_sent(self):
        r = self.patch(self.url, {"title": "Pay the bill"})
        self.assertEqual(r.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual((self.task.title, self.task.priority, self.task.status), ("Pay the bill", "high", "todo"))
        self.assertEqual(self.task.due_date, days_from_today(2))

    def test_put_behaves_like_patch(self):
        self.assertEqual(self.call("PUT", self.url, {"description": "hello"}).status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual((self.task.description, self.task.title), ("hello", "Pay bill"))

    def test_completing_stamps_completed_at(self):
        before = timezone.now()
        body = self.patch(self.url, {"status": "completed"}).json()
        self.assertEqual(body["status"], "completed")
        self.assertGreaterEqual(self.task.__class__.objects.get(pk=self.task.pk).completed_at, before)

    def test_reopening_clears_completed_at(self):
        self.patch(self.url, {"status": "completed"})
        body = self.patch(self.url, {"status": "in_progress"}).json()
        self.assertIsNone(body["completed_at"])

    def test_completion_time_is_kept_when_other_fields_change(self):
        stamp = self.patch(self.url, {"status": "completed"}).json()["completed_at"]
        body = self.patch(self.url, {"title": "Renamed", "status": "completed"}).json()
        self.assertEqual(body["completed_at"], stamp)

    def test_moving_between_open_statuses_leaves_completed_at_empty(self):
        self.assertIsNone(self.patch(self.url, {"status": "in_progress"}).json()["completed_at"])

    def test_completed_at_is_read_only(self):
        body = self.patch(self.url, {"completed_at": "2020-01-01T00:00:00Z"}).json()
        self.assertIsNone(body["completed_at"])

    def test_due_date_can_be_cleared(self):
        self.assertIsNone(self.patch(self.url, {"due_date": None}).json()["due_date"])

    def test_invalid_update_changes_nothing(self):
        r = self.patch(self.url, {"title": "Changed", "priority": "urgent"})
        self.assertEqual(r.status_code, 400)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Pay bill")

    def test_blank_title_rejected(self):
        self.assertEqual(self.patch(self.url, {"title": ""}).status_code, 400)

    def test_owner_cannot_be_changed(self):
        self.patch(self.url, {"owner": self.bob.id})
        self.task.refresh_from_db()
        self.assertEqual(self.task.owner, self.alice)

    def test_delete(self):
        self.assertEqual(self.delete(self.url).status_code, 204)
        self.assertEqual(Task.objects.count(), 0)

    def test_retrieve_and_missing(self):
        self.assertEqual(self.get(self.url).json()["title"], "Pay bill")
        self.assertEqual(self.get("/api/tasks/99999/").status_code, 404)

    def test_wrong_method_on_detail(self):
        self.assertEqual(self.post(self.url, {}).status_code, 405)


class OverdueTests(ApiTestCase):
    def flag(self, **fields):
        return self.get(f"/api/tasks/{make_task(self.alice, **fields).id}/").json()["is_overdue"]

    def test_past_due_open_task_is_overdue(self):
        self.assertTrue(self.flag(due_date=days_from_today(-1)))
        self.assertTrue(self.flag(due_date=days_from_today(-1), status="in_progress"))

    def test_today_and_future_are_not_overdue(self):
        self.assertFalse(self.flag(due_date=days_from_today(0)))
        self.assertFalse(self.flag(due_date=days_from_today(5)))

    def test_completed_tasks_are_never_overdue(self):
        self.assertFalse(self.flag(due_date=days_from_today(-9), status="completed"))

    def test_no_due_date_is_not_overdue(self):
        self.assertFalse(self.flag())


class ListTests(ApiTestCase):
    def test_pagination_shape(self):
        for i in range(12):
            make_task(self.alice, f"Task {i}")
        body = self.get("/api/tasks/").json()
        self.assertEqual((body["count"], body["page"], body["page_size"], body["total_pages"]), (12, 1, 10, 2))
        self.assertEqual((body["previous"], body["next"]), (None, 2))
        page2 = self.get("/api/tasks/", page=2).json()
        self.assertEqual((len(page2["results"]), page2["next"], page2["previous"]), (2, None, 1))

    def test_page_size_is_capped_and_page_past_the_end_is_404(self):
        make_task(self.alice)
        self.assertEqual(self.get("/api/tasks/", page_size=5000).json()["page_size"], 100)
        self.assertEqual(self.get("/api/tasks/", page=5).status_code, 404)
        self.assertEqual(self.get("/api/tasks/", page="abc").status_code, 400)

    def test_empty_list(self):
        body = self.get("/api/tasks/").json()
        self.assertEqual((body["count"], body["results"], body["total_pages"]), (0, [], 1))

    def test_default_order_is_newest_first(self):
        first = make_task(self.alice, "first")
        second = make_task(self.alice, "second")
        self.assertEqual(ids(self.get("/api/tasks/")), [second.id, first.id])

    def test_search_title_and_description_case_insensitive(self):
        make_task(self.alice, "Prepare Budget", description="for finance")
        make_task(self.alice, "Call mum", description="about the BUDGET trip")
        make_task(self.alice, "Gym")
        self.assertEqual(sorted(titles(self.get("/api/tasks/", search="budget"))), ["Call mum", "Prepare Budget"])
        self.assertEqual(titles(self.get("/api/tasks/", search="finance")), ["Prepare Budget"])

    def test_search_words_must_all_match(self):
        make_task(self.alice, "Pay electricity bill")
        make_task(self.alice, "Pay rent")
        self.assertEqual(self.get("/api/tasks/", search="pay bill").json()["count"], 1)
        self.assertEqual(self.get("/api/tasks/", search="pay banana").json()["count"], 0)

    def test_search_treats_sql_and_wildcards_as_plain_text(self):
        make_task(self.alice, "Normal")
        for text in ["'; DROP TABLE tasks_task; --", "%", "_", "\\"]:
            self.assertEqual(self.get("/api/tasks/", search=text).json()["count"], 0, text)
        self.assertEqual(Task.objects.count(), 1)

    def test_filter_by_status_single_and_multiple(self):
        make_task(self.alice, "a", status="todo")
        make_task(self.alice, "b", status="in_progress")
        make_task(self.alice, "c", status="completed")
        self.assertEqual(titles(self.client.get("/api/tasks/?status=todo")), ["a"])
        self.assertEqual(sorted(titles(self.client.get("/api/tasks/?status=todo&status=in_progress"))), ["a", "b"])

    def test_filter_by_priority_single_and_multiple(self):
        make_task(self.alice, "lo", priority="low")
        make_task(self.alice, "hi", priority="high")
        make_task(self.alice, "me", priority="medium")
        self.assertEqual(titles(self.client.get("/api/tasks/?priority=high")), ["hi"])
        self.assertEqual(sorted(titles(self.client.get("/api/tasks/?priority=high&priority=low"))), ["hi", "lo"])

    def test_invalid_filter_values_are_400(self):
        for params in [{"status": "done"}, {"priority": "urgent"}, {"overdue": "maybe"}, {"due_after": "soon"}]:
            r = self.get("/api/tasks/", **params)
            self.assertEqual(r.status_code, 400, params)

    def test_combined_filters(self):
        make_task(self.alice, "match", status="todo", priority="high")
        make_task(self.alice, "wrong status", status="completed", priority="high")
        make_task(self.alice, "wrong priority", status="todo", priority="low")
        r = self.get("/api/tasks/", status="todo", priority="high", search="match")
        self.assertEqual(titles(r), ["match"])

    def test_overdue_filter(self):
        late = make_task(self.alice, "late", due_date=days_from_today(-2))
        make_task(self.alice, "late but done", due_date=days_from_today(-2), status="completed")
        make_task(self.alice, "today", due_date=days_from_today(0))
        make_task(self.alice, "undated")
        self.assertEqual(ids(self.get("/api/tasks/", overdue="true")), [late.id])
        self.assertEqual(self.get("/api/tasks/", overdue="false").json()["count"], 3)

    def test_due_date_range(self):
        early = make_task(self.alice, "early", due_date=days_from_today(1))
        make_task(self.alice, "late", due_date=days_from_today(30))
        make_task(self.alice, "undated")
        before = days_from_today(10).isoformat()
        after = days_from_today(10).isoformat()
        self.assertEqual(ids(self.get("/api/tasks/", due_before=before)), [early.id])
        self.assertEqual(titles(self.get("/api/tasks/", due_after=after)), ["late"])

    def test_due_date_ordering_puts_undated_last_both_ways(self):
        soon = make_task(self.alice, "soon", due_date=days_from_today(1))
        later = make_task(self.alice, "later", due_date=days_from_today(9))
        none = make_task(self.alice, "none")
        self.assertEqual(ids(self.get("/api/tasks/", ordering="due_date")), [soon.id, later.id, none.id])
        self.assertEqual(ids(self.get("/api/tasks/", ordering="-due_date")), [later.id, soon.id, none.id])

    def test_priority_sorts_by_rank_not_alphabet(self):
        lo = make_task(self.alice, "lo", priority="low")
        hi = make_task(self.alice, "hi", priority="high")
        me = make_task(self.alice, "me", priority="medium")
        self.assertEqual(ids(self.get("/api/tasks/", ordering="-priority")), [hi.id, me.id, lo.id])
        self.assertEqual(ids(self.get("/api/tasks/", ordering="priority")), [lo.id, me.id, hi.id])

    def test_title_and_status_ordering(self):
        b = make_task(self.alice, "banana")
        a = make_task(self.alice, "Apple")
        self.assertEqual(ids(self.get("/api/tasks/", ordering="title")), [a.id, b.id])
        self.assertEqual(ids(self.get("/api/tasks/", ordering="-title")), [b.id, a.id])
        self.assertEqual(self.get("/api/tasks/", ordering="status").status_code, 200)

    def test_unknown_ordering_is_ignored(self):
        make_task(self.alice)
        self.assertEqual(self.get("/api/tasks/", ordering="owner__password").status_code, 200)

    def test_paging_is_stable_when_values_tie(self):
        for i in range(25):
            make_task(self.alice, f"T{i}", priority="medium", due_date=days_from_today(4))
        for order in ["due_date", "-priority", "priority", "-due_date"]:
            seen = []
            for page in (1, 2, 3):
                seen += ids(self.get("/api/tasks/", ordering=order, page=page))
            self.assertEqual(len(seen), 25, order)
            self.assertEqual(len(set(seen)), 25, order)


class IsolationTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.theirs = make_task(self.bob, "Bob's task", due_date=days_from_today(-3))
        make_task(self.alice, "Alice's task")

    def test_list_only_shows_my_tasks(self):
        self.assertEqual(titles(self.get("/api/tasks/")), ["Alice's task"])

    def test_search_and_filters_cannot_reach_other_users(self):
        self.assertEqual(self.get("/api/tasks/", search="Bob").json()["count"], 0)
        self.assertEqual(self.get("/api/tasks/", overdue="true").json()["count"], 0)

    def test_other_users_task_is_404_for_every_action(self):
        url = f"/api/tasks/{self.theirs.id}/"
        self.assertEqual(self.get(url).status_code, 404)
        self.assertEqual(self.patch(url, {"title": "hacked"}).status_code, 404)
        self.assertEqual(self.patch(url, {"status": "completed"}).status_code, 404)
        self.assertEqual(self.delete(url).status_code, 404)
        self.theirs.refresh_from_db()
        self.assertEqual((self.theirs.title, self.theirs.status), ("Bob's task", "todo"))

    def test_forbidden_looks_exactly_like_missing(self):
        missing = self.get("/api/tasks/999999/")
        theirs = self.get(f"/api/tasks/{self.theirs.id}/")
        self.assertEqual((missing.status_code, missing.json()), (theirs.status_code, theirs.json()))

    def test_every_endpoint_needs_login(self):
        self.client.logout()
        for path in ["/api/tasks/", "/api/tasks/1/", "/api/stats/"]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 401, path)
            self.assertEqual(r.json()["detail"], "Please log in to continue.")
        self.assertEqual(self.post("/api/tasks/", {"title": "x"}).status_code, 401)
        self.assertEqual(Task.objects.filter(title="x").count(), 0)
