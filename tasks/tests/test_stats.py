from core.testing import ApiTestCase, days_from_today, make_task


class StatsTests(ApiTestCase):
    def stats(self):
        r = self.get("/api/stats/")
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_empty_account(self):
        s = self.stats()
        self.assertEqual((s["total"], s["completed"], s["open"], s["completion_rate"]), (0, 0, 0, 0))
        self.assertEqual((s["overdue"], s["due_today"], s["due_this_week"]), (0, 0, 0))
        self.assertEqual(s["upcoming"], [])
        self.assertEqual(s["by_status"], {"todo": 0, "in_progress": 0, "completed": 0})
        self.assertEqual(s["open_by_priority"], {"low": 0, "medium": 0, "high": 0})

    def test_totals_and_completion_rate(self):
        make_task(self.alice, status="todo")
        make_task(self.alice, status="in_progress")
        make_task(self.alice, status="completed")
        s = self.stats()
        self.assertEqual((s["total"], s["completed"], s["open"]), (3, 1, 2))
        self.assertEqual(s["completion_rate"], 33)
        self.assertEqual(s["by_status"], {"todo": 1, "in_progress": 1, "completed": 1})

    def test_completion_rate_rounds(self):
        for status in ["completed", "completed", "todo"]:
            make_task(self.alice, status=status)
        self.assertEqual(self.stats()["completion_rate"], 67)

    def test_all_completed_is_one_hundred_percent(self):
        make_task(self.alice, status="completed")
        self.assertEqual(self.stats()["completion_rate"], 100)

    def test_open_by_priority_ignores_completed_tasks(self):
        make_task(self.alice, priority="high")
        make_task(self.alice, priority="high", status="in_progress")
        make_task(self.alice, priority="high", status="completed")
        make_task(self.alice, priority="low")
        self.assertEqual(self.stats()["open_by_priority"], {"low": 1, "medium": 0, "high": 2})

    def test_deadline_counts(self):
        make_task(self.alice, "overdue", due_date=days_from_today(-1))
        make_task(self.alice, "today", due_date=days_from_today(0))
        make_task(self.alice, "in 7 days", due_date=days_from_today(7))
        make_task(self.alice, "in 8 days", due_date=days_from_today(8))
        make_task(self.alice, "undated")
        s = self.stats()
        self.assertEqual(s["overdue"], 1)
        self.assertEqual(s["due_today"], 1)
        self.assertEqual(s["due_this_week"], 2)  # today and exactly +7 days; yesterday and +8 are out

    def test_completed_tasks_never_count_as_overdue_or_due(self):
        make_task(self.alice, due_date=days_from_today(-5), status="completed")
        make_task(self.alice, due_date=days_from_today(0), status="completed")
        s = self.stats()
        self.assertEqual((s["overdue"], s["due_today"], s["due_this_week"]), (0, 0, 0))

    def test_upcoming_is_open_dated_tasks_soonest_first_max_five(self):
        for offset in [9, -2, 4, 1, 6, 3, 12]:
            make_task(self.alice, f"d{offset}", due_date=days_from_today(offset))
        make_task(self.alice, "undated")
        make_task(self.alice, "done", due_date=days_from_today(0), status="completed")
        upcoming = self.stats()["upcoming"]
        self.assertEqual([t["title"] for t in upcoming], ["d-2", "d1", "d3", "d4", "d6"])
        self.assertTrue(upcoming[0]["is_overdue"])

    def test_upcoming_ties_are_ordered_by_id(self):
        a = make_task(self.alice, "a", due_date=days_from_today(2))
        b = make_task(self.alice, "b", due_date=days_from_today(2))
        self.assertEqual([t["id"] for t in self.stats()["upcoming"]], [a.id, b.id])

    def test_other_users_are_not_counted(self):
        make_task(self.bob, due_date=days_from_today(-1), priority="high")
        make_task(self.alice)
        s = self.stats()
        self.assertEqual((s["total"], s["overdue"]), (1, 0))
        self.assertEqual(s["open_by_priority"]["high"], 0)
        self.assertEqual(s["upcoming"], [])

    def test_numbers_follow_changes(self):
        task = make_task(self.alice, due_date=days_from_today(-1))
        self.assertEqual(self.stats()["overdue"], 1)
        self.patch(f"/api/tasks/{task.id}/", {"status": "completed"})
        s = self.stats()
        self.assertEqual((s["overdue"], s["completed"], s["completion_rate"]), (0, 1, 100))
