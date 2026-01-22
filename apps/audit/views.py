"""
Audit views
"""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q, Count
from django.utils import timezone
from datetime import timedelta
from apps.audit.models import ActivityLog
from apps.audit.serializers import ActivityLogSerializer


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Activity log viewset (admin only)"""
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_queryset(self):
        queryset = ActivityLog.objects.select_related('user', 'target_type').all()
        
        # Filtering
        user_id = self.request.query_params.get('user_id')
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        action = self.request.query_params.get('action')
        if action:
            queryset = queryset.filter(action=action)
        
        # Date range
        days = self.request.query_params.get('days', 30)
        try:
            days = int(days)
            date_from = timezone.now() - timedelta(days=days)
            queryset = queryset.filter(timestamp__gte=date_from)
        except ValueError:
            pass
        
        # Search
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(description__icontains=search) |
                Q(user__username__icontains=search) |
                Q(user__email__icontains=search)
            )
        
        return queryset.order_by('-timestamp')
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get audit statistics"""
        days = int(request.query_params.get('days', 30))
        date_from = timezone.now() - timedelta(days=days)
        
        logs = ActivityLog.objects.filter(timestamp__gte=date_from)
        
        stats = {
            'total_actions': logs.count(),
            'actions_by_type': list(logs.values('action').annotate(
                count=Count('id')
            ).order_by('-count')),
            'actions_by_user': list(logs.filter(user__isnull=False).values('user__username').annotate(
                count=Count('id')
            ).order_by('-count')[:10]),
            'recent_actions': ActivityLogSerializer(
                logs[:20],
                many=True
            ).data,
        }
        
        return Response(stats)

