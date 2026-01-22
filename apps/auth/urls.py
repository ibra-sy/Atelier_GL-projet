"""
Auth URLs
"""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from apps.auth import views

urlpatterns = [
    path('login/', views.login, name='login'),
    path('register/', views.register, name='register'),
    path('google/', views.google_auth, name='google_auth'),
    path('me/', views.me, name='me'),
    path('refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]

