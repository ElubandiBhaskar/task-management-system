"""
Validation for everything the API accepts, written as a plain Django form.

Updates are PATCH-style: the view starts from the stored values, overlays what the client
sent, and validates the merged result.
"""
from django import forms

from .models import Task


class TaskForm(forms.Form):
    title = forms.CharField(max_length=200, strip=True, error_messages={"required": "Give the task a title."})
    description = forms.CharField(required=False, strip=False)
    status = forms.ChoiceField(choices=Task.Status.choices, required=False)
    priority = forms.ChoiceField(choices=Task.Priority.choices, required=False)
    due_date = forms.DateField(required=False)
