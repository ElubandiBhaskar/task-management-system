from django.urls import path

from . import api

urlpatterns = [
    path("tasks/", api.tasks),
    path("tasks/<int:pk>/", api.task_detail),
    path("stats/", api.stats),
]
