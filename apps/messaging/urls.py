"""
Messaging URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.messaging import views

router = DefaultRouter()
router.register(r'', views.MessageViewSet, basename='message')

urlpatterns = [
    path('', include(router.urls)),
    path('conversations/', views.MessageViewSet.as_view({'get': 'conversations'}), name='conversations'),
    path('search/', views.MessageViewSet.as_view({'get': 'search'}), name='search'),
]

