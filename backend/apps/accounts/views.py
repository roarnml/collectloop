import hmac

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .email_service import send_paytrain_email
from .models import AuthCode
from .serializers import (
    ForgotPasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    ResetPasswordSerializer,
    Verify2FASerializer,
    VerifyEmailSerializer,
)

User = get_user_model()


def _jwt_pair_for_user(user) -> dict:
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


def _send_verification_email(user):
    _, code, token = AuthCode.issue(user, AuthCode.Purpose.VERIFY_EMAIL, ttl_minutes=30)
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    send_paytrain_email(
        to_email=user.email,
        subject="Verify your PayTrain email address",
        text_body=(
            f"Hi {user.full_name},\n\n"
            f"Your PayTrain verification code is: {code}\n"
            f"Or verify directly using this link: {verify_url}\n\n"
            "This code expires in 30 minutes."
        ),
    )


def _send_2fa_email(user):
    _, code, challenge_token = AuthCode.issue(user, AuthCode.Purpose.LOGIN_2FA, ttl_minutes=10)
    send_paytrain_email(
        to_email=user.email,
        subject="Your PayTrain login verification code",
        text_body=(
            f"Hi {user.full_name},\n\n"
            f"Your PayTrain 2FA login code is: {code}\n\n"
            "This code expires in 10 minutes. If you did not try to sign in, reset your password immediately."
        ),
    )
    return challenge_token


def _send_reset_email(user):
    _, code, token = AuthCode.issue(user, AuthCode.Purpose.RESET_PASSWORD, ttl_minutes=20)
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"
    send_paytrain_email(
        to_email=user.email,
        subject="Reset your PayTrain password",
        text_body=(
            f"Hi {user.full_name},\n\n"
            f"Your PayTrain password reset code is: {code}\n"
            f"Or reset directly here: {reset_url}\n\n"
            "This code expires in 20 minutes. Ignore this email if you didn't request a reset."
        ),
    )


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        _send_verification_email(user)
        return Response(
            {
                "requires_verification": True,
                "email": user.email,
                "message": "Account created. Check your email for a 6-digit verification code.",
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = (serializer.validated_data.get("token") or "").strip()
        code = (serializer.validated_data.get("code") or "").strip()
        email = (serializer.validated_data.get("email") or "").strip().lower()

        auth_code = None
        if token:
            auth_code = AuthCode.objects.select_related("user").filter(
                purpose=AuthCode.Purpose.VERIFY_EMAIL,
                token_hash=AuthCode.hash_secret(token),
            ).first()
        elif email and code:
            auth_code = AuthCode.objects.select_related("user").filter(
                user__email=email,
                purpose=AuthCode.Purpose.VERIFY_EMAIL,
                code_hash=AuthCode.hash_secret(code),
            ).first()

        if not auth_code or not auth_code.is_valid():
            return Response(
                {"detail": "Invalid or expired verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = auth_code.user
        auth_code.consume()
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified"])
            send_paytrain_email(
                to_email=user.email,
                subject="Welcome to PayTrain",
                text_body=f"Hi {user.full_name},\n\nYour email is verified and your PayTrain account is ready.",
            )

        return Response(
            {
                "message": "Email verified.",
                **_jwt_pair_for_user(user),
            },
            status=status.HTTP_200_OK,
        )


class ResendVerificationView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ResendVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email=email).first()
        if user and not user.email_verified:
            _send_verification_email(user)
        return Response(
            {"message": "If an unverified account exists for that email, a new code has been sent."},
            status=status.HTTP_200_OK,
        )


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request, username=email, password=password)
        if user is None:
            return Response(
                {"detail": "No active account found with the given credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.email_verified:
            _send_verification_email(user)
            return Response(
                {
                    "detail": "Please verify your email address before signing in. A fresh code was sent.",
                    "code": "email_not_verified",
                    "email": user.email,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if user.two_factor_enabled:
            challenge_token = _send_2fa_email(user)
            return Response(
                {
                    "requires_2fa": True,
                    "challenge_token": challenge_token,
                    "email": user.email,
                    "message": "Enter the 6-digit verification code sent to your email.",
                },
                status=status.HTTP_200_OK,
            )

        send_paytrain_email(
            to_email=user.email,
            subject="New sign-in to your PayTrain account",
            text_body=(
                f"Hi {user.full_name},\n\n"
                "A sign-in to your PayTrain account just succeeded. "
                "If this wasn't you, please reset your password immediately."
            ),
        )
        return Response(_jwt_pair_for_user(user), status=status.HTTP_200_OK)


class Verify2FALoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = Verify2FASerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge_token = serializer.validated_data["challenge_token"]
        code = serializer.validated_data["code"]

        auth_code = AuthCode.objects.select_related("user").filter(
            purpose=AuthCode.Purpose.LOGIN_2FA,
            token_hash=AuthCode.hash_secret(challenge_token),
        ).first()

        if (
            not auth_code
            or not auth_code.is_valid()
            or not hmac.compare_digest(auth_code.code_hash, AuthCode.hash_secret(code))
        ):
            return Response(
                {"detail": "Invalid or expired 2FA code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = auth_code.user
        auth_code.consume()
        return Response(_jwt_pair_for_user(user), status=status.HTTP_200_OK)


class ForgotPasswordView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            _send_reset_email(user)
        return Response(
            {"message": "If an account exists for that email, a password reset code has been sent."},
            status=status.HTTP_200_OK,
        )


class ResetPasswordView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = (serializer.validated_data.get("token") or "").strip()
        code = (serializer.validated_data.get("code") or "").strip()
        email = (serializer.validated_data.get("email") or "").strip().lower()
        new_password = serializer.validated_data["new_password"]

        auth_code = None
        if token:
            auth_code = AuthCode.objects.select_related("user").filter(
                purpose=AuthCode.Purpose.RESET_PASSWORD,
                token_hash=AuthCode.hash_secret(token),
            ).first()
        elif email and code:
            auth_code = AuthCode.objects.select_related("user").filter(
                user__email=email,
                purpose=AuthCode.Purpose.RESET_PASSWORD,
                code_hash=AuthCode.hash_secret(code),
            ).first()

        if not auth_code or not auth_code.is_valid():
            return Response(
                {"detail": "Invalid or expired password reset code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = auth_code.user
        auth_code.consume()
        user.set_password(new_password)
        user.email_verified = True
        user.save(update_fields=["password", "email_verified"])

        send_paytrain_email(
            to_email=user.email,
            subject="Your PayTrain password was changed",
            text_body=(
                f"Hi {user.full_name},\n\n"
                "Your PayTrain password was just reset. If you did not do this, contact support immediately."
            ),
        )
        return Response({"message": "Password reset successful. You can now sign in."}, status=status.HTTP_200_OK)


class Toggle2FAView(APIView):
    def post(self, request):
        enabled = request.data.get("enabled")
        if not isinstance(enabled, bool):
            return Response(
                {"detail": "enabled boolean is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.two_factor_enabled = enabled
        request.user.save(update_fields=["two_factor_enabled"])
        send_paytrain_email(
            to_email=request.user.email,
            subject=f"PayTrain two-factor authentication {'enabled' if enabled else 'disabled'}",
            text_body=(
                f"Hi {request.user.full_name},\n\n"
                f"Email two-factor authentication has been {'enabled' if enabled else 'disabled'} on your account."
            ),
        )
        return Response({"two_factor_enabled": request.user.two_factor_enabled})


class CurrentUserView(APIView):
    def get(self, request):
        return Response({
            "id": request.user.id,
            "email": request.user.email,
            "full_name": request.user.full_name,
            "is_platform_admin": bool(request.user.is_staff or request.user.is_superuser),
            "email_verified": request.user.email_verified,
            "two_factor_enabled": request.user.two_factor_enabled,
            "date_joined": request.user.date_joined,
        })
