"""
Audit URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.audit import views

router = DefaultRouter()
router.register(r'', views.ActivityLogViewSet, basename='audit')

urlpatterns = [
    path('', include(router.urls)),
]

