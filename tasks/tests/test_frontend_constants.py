"""
The front end keeps its own copy of the choice lists (labels for badges and dropdowns).
This test makes sure the copy can't drift away from the model.
"""
import re
from pathlib import Path

from django.test import SimpleTestCase

from tasks.models import Task

FORMAT_JS = Path(__file__).resolve().parents[2] / "web" / "static" / "js" / "lib" / "format.js"


def js_list(name):
    source = FORMAT_JS.read_text()
    block = re.search(rf"export const {name} = \[(.*?)\n\];", source, re.S).group(1)
    return re.findall(r"value: '([^']+)', label: '([^']+)'", block)


class FrontendConstantsTests(SimpleTestCase):
    def test_statuses(self):
        self.assertEqual(js_list("STATUSES"), [(str(v), str(label)) for v, label in Task.Status.choices])

    def test_priorities(self):
        self.assertEqual(js_list("PRIORITIES"), [(str(v), str(label)) for v, label in Task.Priority.choices])
