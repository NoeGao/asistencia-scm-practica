from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path(
        "ingresar/",
        LoginView.as_view(
            template_name="login.html", authentication_form=LoginForm
        ),
        name="login",
    ),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("operar/<str:action>/", views.operate, name="operate"),
]
