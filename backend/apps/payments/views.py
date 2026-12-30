import json
import uuid
from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.payment_requests.models import PaymentRequest
from apps.payments.models import PaymentTransaction
from apps.payments.providers.base import PaymentProviderError
from apps.payments.providers.demo import DemoProvider
from apps.payments.providers.paystack import verify_paystack_signature
from apps.payments.providers.registry import get_payment_provider

from .serializers import (
    CreatePaymentAttemptSerializer,
    DemoCompleteSerializer,
    PaymentAttemptSerializer,
    PublicPaymentRequestSerializer,
    RecordManualPaymentSerializer,
)
from .services import (
    create_payment_attempt,
    mark_transaction_failed,
    mark_transaction_succeeded,
    record_manual_payment,
)


class PublicPaymentRequestView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, public_id):
        payment_request = get_object_or_404(
            PaymentRequest.objects.select_related("business"),
            public_id=public_id,
        )

        return Response(
            PublicPaymentRequestSerializer(payment_request).data,
            status=status.HTTP_200_OK,
        )


class PaymentInitiationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, public_id):
        serializer = CreatePaymentAttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        key = request.headers.get("Idempotency-Key")

        if not key:
            return Response(
                {"detail": "Idempotency-Key header is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            key = uuid.UUID(key)
        except (ValueError, TypeError, AttributeError):
            return Response(
                {"detail": "Idempotency-Key must be a valid UUID."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment = create_payment_attempt(
            payment_public_id=public_id,
            amount=serializer.validated_data["amount"],
            idempotency_key=key,
        )

        if payment.status == PaymentTransaction.Status.SUCCEEDED:
            return Response(
                {
                    "message": "This payment has already been completed.",
                    "payment": PaymentAttemptSerializer(payment).data,
                    "checkout_url": payment.checkout_url,
                    "next_step": "none",
                },
                status=status.HTTP_200_OK,
            )

        if payment.status != PaymentTransaction.Status.PENDING:
            return Response(
                {
                    "detail": (
                        payment.failure_reason
                        or "This payment attempt can no longer be completed. "
                        "Please start a new payment."
                    ),
                    "payment": PaymentAttemptSerializer(payment).data,
                    "next_step": "start_new_attempt",
                },
                status=status.HTTP_409_CONFLICT,
            )

        requested_provider = serializer.validated_data.get("provider")
        provider = get_payment_provider(requested_provider)
        callback_url = serializer.validated_data.get("callback_url") or None

        try:
            init_result = provider.initiate_payment(payment, callback_url=callback_url)

        except ValidationError as exc:
            detail = exc.detail
            reason = str(detail[0] if isinstance(detail, list) and detail else detail)
            mark_transaction_failed(
                payment.id,
                reason=reason,
                provider_status="provisioning_failed",
            )
            raise

        except PaymentProviderError:
            return Response(
                {
                    "message": (
                        "Your payment attempt has been recorded, "
                        "but payment setup is temporarily unavailable."
                    ),
                    "payment": PaymentAttemptSerializer(payment).data,
                    "next_step": "retry_with_same_idempotency_key",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        payment.refresh_from_db()

        return Response(
            {
                "message": "Payment attempt created.",
                "payment": PaymentAttemptSerializer(payment).data,
                "checkout_url": init_result.get("checkout_url", ""),
                "provider_reference": init_result.get("provider_reference", ""),
                "next_step": init_result.get("next_step", "redirect_to_checkout"),
            },
            status=status.HTTP_201_CREATED,
        )


class PaymentVerificationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, transaction_key):
        try:
            transaction_key = uuid.UUID(str(transaction_key))
        except (ValueError, TypeError, AttributeError):
            return Response(
                {"detail": "Invalid transaction reference."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment = get_object_or_404(
            PaymentTransaction.objects.select_related("payment_request"),
            idempotency_key=transaction_key,
        )

        if payment.status == PaymentTransaction.Status.SUCCEEDED:
            return Response(
                {
                    "message": "Payment verified.",
                    "verification": {
                        "status": "succeeded",
                        "message": "Payment verified.",
                    },
                    "transaction": PaymentAttemptSerializer(payment).data,
                },
                status=status.HTTP_200_OK,
            )

        if payment.status in [
            PaymentTransaction.Status.FAILED,
            PaymentTransaction.Status.CANCELLED,
        ]:
            return Response(
                {
                    "message": payment.failure_reason or "This payment did not complete.",
                    "verification": {
                        "status": payment.status,
                        "message": payment.failure_reason or "This payment did not complete.",
                    },
                    "transaction": PaymentAttemptSerializer(payment).data,
                },
                status=status.HTTP_200_OK,
            )

        provider = get_payment_provider(payment.provider)

        try:
            result = provider.verify_payment(payment)

        except PaymentProviderError:
            payment.refresh_from_db()

            return Response(
                {
                    "message": "Unable to verify payment with the provider.",
                    "status": payment.status,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        except ValidationError as exc:
            return Response(
                {"message": exc.detail},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment.refresh_from_db()

        return Response(
            {
                "message": result["message"],
                "verification": result,
                "transaction": PaymentAttemptSerializer(payment).data,
            },
            status=status.HTTP_200_OK,
        )


class DemoPaymentCompletionView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, transaction_key):
        try:
            transaction_key = uuid.UUID(str(transaction_key))
        except (ValueError, TypeError, AttributeError):
            return Response(
                {"detail": "Invalid transaction reference."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment = get_object_or_404(
            PaymentTransaction.objects.select_related("payment_request"),
            idempotency_key=transaction_key,
        )

        if payment.provider != PaymentTransaction.Provider.DEMO:
            return Response(
                {"detail": "Only demo sandbox payments can be completed here."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = DemoCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = DemoProvider().complete_demo_payment(
            payment,
            outcome=serializer.validated_data["outcome"],
        )
        payment.refresh_from_db()

        return Response(
            {
                "message": result["message"],
                "verification": result,
                "transaction": PaymentAttemptSerializer(payment).data,
            },
            status=status.HTTP_200_OK,
        )


class RecordManualPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id):
        serializer = RecordManualPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payment = record_manual_payment(
            payment_request_id=request_id,
            owner_user=request.user,
            amount=serializer.validated_data["amount"],
            channel=serializer.validated_data["channel"],
            reference=serializer.validated_data.get("reference", ""),
            notes=serializer.validated_data.get("notes", ""),
        )

        return Response(
            {
                "message": "Manual payment recorded.",
                "transaction": PaymentAttemptSerializer(payment).data,
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_exempt, name="dispatch")
class PaystackWebhookView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        signature = request.headers.get("X-Paystack-Signature", "")
        if not verify_paystack_signature(request.body, signature):
            return Response(
                {"detail": "Invalid Paystack signature."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return Response(
                {"detail": "Invalid JSON payload."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        event = payload.get("event")
        data = payload.get("data") or {}

        if event == "charge.success":
            reference = data.get("reference")
            payment = None
            if reference:
                payment = PaymentTransaction.objects.filter(
                    provider_reference=reference
                ).first()

            if payment is None:
                tx_key = (data.get("metadata") or {}).get("transaction_key")
                if tx_key:
                    try:
                        payment = PaymentTransaction.objects.filter(
                            idempotency_key=uuid.UUID(str(tx_key))
                        ).first()
                    except (ValueError, TypeError):
                        payment = None

            if payment is not None and payment.status != PaymentTransaction.Status.SUCCEEDED:
                amount_minor = data.get("amount")
                currency = str(data.get("currency") or payment.currency).upper()
                if amount_minor is not None:
                    verified_amount = (
                        Decimal(str(amount_minor)) / Decimal("100")
                    ).quantize(Decimal("0.01"))
                    mark_transaction_succeeded(
                        transaction_id=payment.id,
                        provider_reference=reference or payment.provider_reference,
                        verified_amount=verified_amount,
                        verified_currency=currency,
                        provider_status="success",
                        sanitized_payload={
                            "event": event,
                            "reference": reference,
                            "channel": data.get("channel"),
                            "paid_at": data.get("paid_at"),
                            "amount_minor": amount_minor,
                            "fees": data.get("fees"),
                        },
                    )

        return Response({"status": "ok"}, status=status.HTTP_200_OK)
