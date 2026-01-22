"""
Authentication views with rate limiting
"""
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from apps.users.models import User
from apps.auth.serializers import LoginSerializer, RegisterSerializer, UserSerializer
from apps.audit.models import ActivityLog


class LoginThrottle(ScopedRateThrottle):
    """Custom throttle for login - 5 attempts per minute"""
    scope = 'login'


class RegisterThrottle(ScopedRateThrottle):
    """Custom throttle for register - 3 attempts per hour"""
    scope = 'register'


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def login(request):
    """Login endpoint with rate limiting"""
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        
        user = authenticate(username=username, password=password)
        if user and user.is_active:
            refresh = RefreshToken.for_user(user)
            
            # Log successful login
            ActivityLog.log(
                user=user,
                action=ActivityLog.ACTION_LOGIN,
                description=f"Connexion réussie: {username}",
                request=request
            )
            
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': UserSerializer(user).data
            }, status=status.HTTP_200_OK)
        
        # Log failed login attempt
        ActivityLog.log(
            user=None,
            action=ActivityLog.ACTION_LOGIN,
            description=f"Tentative de connexion échouée: {username}",
            request=request
        )
        
        return Response({
            'error': True,
            'message': 'Identifiants invalides'
        }, status=status.HTTP_401_UNAUTHORIZED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def register(request):
    """Register endpoint with rate limiting"""
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        
        # Log registration
        ActivityLog.log(
            user=user,
            action=ActivityLog.ACTION_CREATE,
            target=user,
            description=f"Inscription réussie: {user.username}",
            request=request
        )
        
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data
        }, status=status.HTTP_201_CREATED)
    
    # Log validation errors for debugging
    import logging
    logger = logging.getLogger(__name__)
    logger.warning(f"Registration validation errors: {serializer.errors}")
    logger.warning(f"Request data: {request.data}")
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def google_auth(request):
    """Google OAuth authentication"""
    try:
        token = request.data.get('token')
        if not token:
            return Response({
                'error': True,
                'message': 'Token Google manquant'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Vérifier le token Google (simplifié - en production, utiliser google-auth)
        # Pour l'instant, on accepte le token et on crée/connecte l'utilisateur
        import requests
        
        try:
            # Vérifier le token avec Google
            response = requests.get(
                f'https://www.googleapis.com/oauth2/v2/userinfo?access_token={token}',
                timeout=5
            )
            
            if response.status_code != 200:
                return Response({
                    'error': True,
                    'message': 'Token Google invalide'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            google_data = response.json()
            email = google_data.get('email')
            first_name = google_data.get('given_name', '')
            last_name = google_data.get('family_name', '')
            google_id = google_data.get('id')
            
            if not email:
                return Response({
                    'error': True,
                    'message': 'Email non disponible depuis Google'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Chercher ou créer l'utilisateur
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    'username': email.split('@')[0] + '_' + str(google_id)[:8],
                    'first_name': first_name,
                    'last_name': last_name,
                    'role': 'client',
                    'is_active': True,
                }
            )
            
            # Si l'utilisateur existe mais n'a pas de nom, mettre à jour
            if not created and (not user.first_name or not user.last_name):
                user.first_name = first_name or user.first_name
                user.last_name = last_name or user.last_name
                user.save()
            
            # Générer les tokens JWT
            refresh = RefreshToken.for_user(user)
            
            # Log
            ActivityLog.log(
                user=user,
                action=ActivityLog.ACTION_LOGIN,
                description=f"Connexion Google réussie: {email}",
                request=request
            )
            
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': UserSerializer(user).data
            }, status=status.HTTP_200_OK)
            
        except requests.RequestException:
            return Response({
                'error': True,
                'message': 'Erreur lors de la vérification du token Google'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
    except Exception as e:
        return Response({
            'error': True,
            'message': f'Erreur: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def me(request):
    """Get current user"""
    return Response(UserSerializer(request.user).data)

