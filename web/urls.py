from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.public("web/login.html")),
    path("register/", views.public("web/register.html")),
    path("", views.protected("web/dashboard.html", "dashboard")),
    path("tasks/", views.protected("web/tasks.html", "tasks")),
    path("account/", views.protected("web/account.html", "account")),
]
