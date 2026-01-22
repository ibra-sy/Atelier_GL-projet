"""
Users views
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from apps.users.models import User
from apps.users.serializers import UserSerializer, UserDetailSerializer
from apps.users.permissions import IsAdminOrSelf


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """User ViewSet - List and detail"""
    queryset = User.objects.all()
    permission_classes = [IsAdminUser]
    filterset_fields = ['role']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    
    def get_serializer_class(self):
        """Use detail serializer for retrieve, list serializer for list"""
        if self.action == 'retrieve':
            return UserDetailSerializer
        return UserSerializer
    
    def get_queryset(self):
        """Optimize queryset for detail view"""
        if self.action == 'retrieve':
            return User.objects.prefetch_related('client_projects', 'commercial_projects', 'clients')
        return User.objects.all()


class CurrentUserView(viewsets.ViewSet):
    """Current user info"""
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class UpdateProfileView(viewsets.ViewSet):
    """Update current user profile"""
    permission_classes = [IsAuthenticated]
    
    def update(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

