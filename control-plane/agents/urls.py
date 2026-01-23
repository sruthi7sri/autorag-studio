from django.urls import path
from .views import agents_list_create

urlpatterns = [
    path("", agents_list_create),
]
