"""
Materials URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.materials import views

router = DefaultRouter()
router.register(r'categories', views.MaterialCategoryViewSet, basename='category')
router.register(r'locations', views.MaterialLocationViewSet, basename='location')
router.register(r'', views.MaterialViewSet, basename='material')

urlpatterns = [
    path('', include(router.urls)),
]

