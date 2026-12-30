from django.urls import path

from .integrations import SyncPaymentRequestView
from .views import (
    DemoPaymentCompletionView,
    PaymentInitiationView,
    PaymentVerificationView,
    PaystackWebhookView,
    PublicPaymentRequestView,
    RecordManualPaymentView,
)

urlpatterns = [
    path(
        "public/payment-requests/<uuid:public_id>/",
        PublicPaymentRequestView.as_view(),
        name="public-payment-request",
    ),
    path(
        "public/payment-requests/<uuid:public_id>/attempts/",
        PaymentInitiationView.as_view(),
        name="public-payment-initiation",
    ),
    path(
        "public/payment-transactions/<uuid:transaction_key>/verify/",
        PaymentVerificationView.as_view(),
        name="payment-verification",
    ),
    path(
        "public/payment-transactions/<uuid:transaction_key>/demo-complete/",
        DemoPaymentCompletionView.as_view(),
        name="demo-payment-completion",
    ),
    path(
        "payment-requests/<int:request_id>/record-payment/",
        RecordManualPaymentView.as_view(),
        name="record-manual-payment",
    ),
    path(
        "webhooks/paystack/",
        PaystackWebhookView.as_view(),
        name="paystack-webhook",
    ),
    path(
        "integrations/sync-request/",
        SyncPaymentRequestView.as_view(),
        name="sync-payment-request",
    ),
]
