"""JSON API routes — included at /api/ with its own namespace.

Lab 6 / Lab 8 URL namespacing: app_name = "api", so templates use
{% url 'api:requests' %} and views use reverse("api:requests").
Owners: Sujith (requests + DRF), Sneha (drives), Charan (stats).
"""
from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("", views.api_index, name="index"),
    path("requests/", views.api_requests, name="requests"),
    path("requests/<int:pk>/", views.api_request_detail, name="request_detail"),
    path("drives/", views.api_drives, name="drives"),
    path("stats/", views.api_stats, name="stats"),
    # Week 7: Django REST Framework CRUD (Sujith)
    path("rest/requests/", views.rest_request_list, name="rest_requests"),
    path("rest/requests/<int:pk>/", views.rest_request_detail, name="rest_request_detail"),
]
