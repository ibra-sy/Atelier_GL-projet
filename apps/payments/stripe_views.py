"""
Stripe payment integration views
"""
import stripe
from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import json
import logging

logger = logging.getLogger(__name__)

# Configuration Stripe
stripe.api_key = getattr(settings, 'STRIPE_SECRET_KEY', None)

if not stripe.api_key:
    logger.warning("STRIPE_SECRET_KEY not configured in settings")


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_payment_intent(request):
    """
    Crée un PaymentIntent Stripe
    Requis: amount (en centimes), currency, metadata (optionnel)
    """
    if not stripe.api_key:
        return Response(
            {'error': 'Stripe not configured'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        amount = int(request.data.get('amount', 0))
        currency = request.data.get('currency', 'xof').lower()  # XOF pour FCFA
        metadata = request.data.get('metadata', {})

        if amount <= 0:
            return Response(
                {'error': 'Amount must be greater than 0'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Créer le PaymentIntent
        intent = stripe.PaymentIntent.create(
            amount=amount,
            currency=currency,
            metadata={
                'user_id': str(request.user.id),
                'user_email': request.user.email,
                **metadata,
            },
            automatic_payment_methods={
                'enabled': True,
            },
        )

        return Response({
            'client_secret': intent.client_secret,
            'payment_intent_id': intent.id,
        }, status=status.HTTP_201_CREATED)

    except stripe.error.StripeError as e:
        logger.error(f"Stripe error: {e}")
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )
    except Exception as e:
        logger.error(f"Error creating payment intent: {e}")
        return Response(
            {'error': 'Failed to create payment intent'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def confirm_payment(request):
    """
    Confirme un paiement Stripe après succès côté client
    Requis: payment_intent_id, client_secret
    """
    if not stripe.api_key:
        return Response(
            {'error': 'Stripe not configured'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        payment_intent_id = request.data.get('payment_intent_id')
        client_secret = request.data.get('client_secret')

        if not payment_intent_id or not client_secret:
            return Response(
                {'error': 'payment_intent_id and client_secret required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Récupérer le PaymentIntent
        intent = stripe.PaymentIntent.retrieve(payment_intent_id)

        # Vérifier que le client_secret correspond
        if intent.client_secret != client_secret:
            return Response(
                {'error': 'Invalid client_secret'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Vérifier que le paiement a réussi
        if intent.status != 'succeeded':
            return Response(
                {'error': f'Payment not succeeded. Status: {intent.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Mettre à jour le paiement dans notre système
        # TODO: Récupérer le payment_id depuis metadata et mettre à jour le statut
        payment_id = intent.metadata.get('payment_id')
        if payment_id:
            from apps.payments.models import Payment
            try:
                payment = Payment.objects.get(id=int(payment_id))
                payment.status = 'paid'
                payment.stripe_payment_intent_id = payment_intent_id
                payment.save()
            except Payment.DoesNotExist:
                logger.warning(f"Payment {payment_id} not found")

        return Response({
            'success': True,
            'payment_intent_id': payment_intent_id,
            'amount': intent.amount,
            'currency': intent.currency,
        }, status=status.HTTP_200_OK)

    except stripe.error.StripeError as e:
        logger.error(f"Stripe error: {e}")
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )
    except Exception as e:
        logger.error(f"Error confirming payment: {e}")
        return Response(
            {'error': 'Failed to confirm payment'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def retrieve_payment_intent(request, payment_intent_id):
    """
    Récupère les informations d'un PaymentIntent
    """
    if not stripe.api_key:
        return Response(
            {'error': 'Stripe not configured'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        intent = stripe.PaymentIntent.retrieve(payment_intent_id)

        # Vérifier que l'utilisateur a le droit d'accéder à ce PaymentIntent
        user_id = intent.metadata.get('user_id')
        if user_id and str(request.user.id) != user_id:
            return Response(
                {'error': 'Unauthorized'},
                status=status.HTTP_403_FORBIDDEN
            )

        return Response({
            'id': intent.id,
            'status': intent.status,
            'amount': intent.amount,
            'currency': intent.currency,
            'metadata': intent.metadata,
        }, status=status.HTTP_200_OK)

    except stripe.error.StripeError as e:
        logger.error(f"Stripe error: {e}")
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )
    except Exception as e:
        logger.error(f"Error retrieving payment intent: {e}")
        return Response(
            {'error': 'Failed to retrieve payment intent'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@csrf_exempt
def stripe_webhook(request):
    """
    Webhook Stripe pour recevoir les événements de paiement
    """
    if not stripe.api_key:
        return JsonResponse({'error': 'Stripe not configured'}, status=500)

    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    webhook_secret = getattr(settings, 'STRIPE_WEBHOOK_SECRET', None)

    try:
        if webhook_secret:
            event = stripe.Webhook.construct_event(
                payload, sig_header, webhook_secret
            )
        else:
            # En développement, on peut désactiver la vérification de signature
            event = json.loads(payload)
    except ValueError:
        return JsonResponse({'error': 'Invalid payload'}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({'error': 'Invalid signature'}, status=400)

    # Traiter les événements
    if event['type'] == 'payment_intent.succeeded':
        payment_intent = event['data']['object']
        payment_id = payment_intent.get('metadata', {}).get('payment_id')
        
        if payment_id:
            from apps.payments.models import Payment
            try:
                payment = Payment.objects.get(id=payment_id)
                payment.status = 'paid'
                payment.stripe_payment_intent_id = payment_intent['id']
                payment.save()
                
                logger.info(f"Payment {payment_id} confirmed via webhook")
            except Payment.DoesNotExist:
                logger.warning(f"Payment {payment_id} not found for webhook")

    elif event['type'] == 'payment_intent.payment_failed':
        payment_intent = event['data']['object']
        payment_id = payment_intent.get('metadata', {}).get('payment_id')
        
        if payment_id:
            from apps.payments.models import Payment
            try:
                payment = Payment.objects.get(id=payment_id)
                payment.status = 'failed'
                payment.save()
                
                logger.info(f"Payment {payment_id} failed via webhook")
            except Payment.DoesNotExist:
                logger.warning(f"Payment {payment_id} not found for webhook")

    return JsonResponse({'status': 'success'})

