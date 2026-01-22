"""
Stripe configuration endpoint to return publishable key
"""
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

@api_view(['GET'])
@permission_classes([AllowAny])
def get_stripe_config(request):
    """
    Retourne la clé publique Stripe pour l'initialisation côté client
    """
    publishable_key = getattr(settings, 'STRIPE_PUBLISHABLE_KEY', None)
    
    if not publishable_key:
        return Response(
            {'error': 'Stripe not configured'},
            status=500
        )
    
    return Response({
        'publishable_key': publishable_key,
    })

