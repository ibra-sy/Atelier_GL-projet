"""
Dashboard URLs
"""
from django.urls import path
from apps.dashboard import views

urlpatterns = [
    path('stats/', views.AdminStatsView.as_view(), name='admin-stats'),
    path('stats/detailed/', views.DetailedStatsView.as_view(), name='detailed-stats'),
    path('kpis/', views.KPIsView.as_view(), name='kpis'),
    path('commercials/', views.CommercialsOverviewView.as_view(), name='commercials-overview'),
    path('recent-activity/', views.RecentActivityView.as_view(), name='recent-activity'),
]

