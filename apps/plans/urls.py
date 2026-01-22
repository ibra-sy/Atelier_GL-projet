"""
Plans URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.plans import views

router = DefaultRouter()
router.register(r'', views.PlanViewSet, basename='plan')

urlpatterns = [
    path('', include(router.urls)),
]

