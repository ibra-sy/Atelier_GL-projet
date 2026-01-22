"""
Payments URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.payments import views
from apps.payments import stripe_views
from apps.payments import stripe_config_view

router = DefaultRouter()
router.register(r'', views.PaymentViewSet, basename='payment')

urlpatterns = [
    path('', include(router.urls)),
    path('<int:pk>/invoice/', views.InvoiceView.as_view({'get': 'retrieve'}), name='payment-invoice'),
    path('<int:pk>/status/', views.UpdatePaymentStatusView.as_view({'put': 'update', 'patch': 'partial_update'}), name='payment-status'),
    # Note: simulate est maintenant une action sur PaymentViewSet, accessible via /payments/<id>/simulate/
    
    # Stripe endpoints
    path('stripe/config/', stripe_config_view.get_stripe_config, name='stripe-config'),
    path('stripe/create-intent/', stripe_views.create_payment_intent, name='stripe-create-intent'),
    path('stripe/confirm/', stripe_views.confirm_payment, name='stripe-confirm'),
    path('stripe/retrieve/<str:payment_intent_id>/', stripe_views.retrieve_payment_intent, name='stripe-retrieve'),
    path('stripe/webhook/', stripe_views.stripe_webhook, name='stripe-webhook'),
]

