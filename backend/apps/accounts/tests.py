from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AuthCode

User = get_user_model()


class AuthSecurityFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_verify_email_2fa_and_password_reset(self):
        reg = self.client.post(
            "/api/v1/auth/register/",
            {
                "email": "ada@example.test",
                "full_name": "Ada Okafor",
                "password": "Password123!",
            },
            format="json",
        )
        self.assertEqual(reg.status_code, 201)
        self.assertTrue(reg.data["requires_verification"])

        # Cannot log in before verifying email.
        blocked_login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "ada@example.test", "password": "Password123!"},
            format="json",
        )
        self.assertEqual(blocked_login.status_code, 403)
        self.assertEqual(blocked_login.data["code"], "email_not_verified")

        # Extract code from sent email body.
        self.assertGreaterEqual(len(mail.outbox), 2)
        last_body = mail.outbox[-1].body
        code = [line.split(": ")[1].strip() for line in last_body.splitlines() if "verification code is:" in line][0]

        verified = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "ada@example.test", "code": code},
            format="json",
        )
        self.assertEqual(verified.status_code, 200)
        self.assertIn("access", verified.data)

        # Enable 2FA.
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {verified.data['access']}")
        t2fa = self.client.post("/api/v1/auth/2fa/toggle/", {"enabled": True}, format="json")
        self.assertEqual(t2fa.status_code, 200)
        self.assertTrue(t2fa.data["two_factor_enabled"])

        # Next login requires 2FA challenge.
        self.client.credentials()
        login_2fa = self.client.post(
            "/api/v1/auth/login/",
            {"email": "ada@example.test", "password": "Password123!"},
            format="json",
        )
        self.assertEqual(login_2fa.status_code, 200)
        self.assertTrue(login_2fa.data["requires_2fa"])

        otp_body = mail.outbox[-1].body
        otp_code = [line.split(": ")[1].strip() for line in otp_body.splitlines() if "2FA login code is:" in line][0]
        complete_2fa = self.client.post(
            "/api/v1/auth/login/verify-2fa/",
            {"challenge_token": login_2fa.data["challenge_token"], "code": otp_code},
            format="json",
        )
        self.assertEqual(complete_2fa.status_code, 200)
        self.assertIn("access", complete_2fa.data)

        # Forgot & reset password.
        forgot = self.client.post(
            "/api/v1/auth/forgot-password/",
            {"email": "ada@example.test"},
            format="json",
        )
        self.assertEqual(forgot.status_code, 200)
        reset_body = mail.outbox[-1].body
        reset_code = [line.split(": ")[1].strip() for line in reset_body.splitlines() if "reset code is:" in line][0]

        reset = self.client.post(
            "/api/v1/auth/reset-password/",
            {"email": "ada@example.test", "code": reset_code, "new_password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(reset.status_code, 200)

        user = User.objects.get(email="ada@example.test")
        self.assertTrue(user.check_password("NewPassword456!"))
        self.assertFalse(AuthCode.objects.filter(user=user, used_at__isnull=True).exists())
