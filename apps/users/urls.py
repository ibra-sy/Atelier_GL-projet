"""
Users URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.users import views

router = DefaultRouter()
router.register(r'', views.UserViewSet, basename='user')

urlpatterns = [
    path('', include(router.urls)),
    path('me/', views.CurrentUserView.as_view({'get': 'list'}), name='current-user'),
    path('me/update/', views.UpdateProfileView.as_view({'put': 'update', 'patch': 'update'}), name='update-profile'),
]

