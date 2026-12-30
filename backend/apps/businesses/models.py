from django.conf import settings
from django.db import models


class Business(models.Model):
    class Plan(models.TextChoices):
        STARTER = "starter", "Starter (Free)"
        GROWTH = "growth", "Growth (₦15,000/mo)"
        SCALE = "scale", "Scale & API (₦45,000/mo)"

    PLAN_CONFIG = {
        Plan.STARTER: {"price_ngn": 0, "fee_bps": 150, "max_members": 1, "api_sync": False},
        Plan.GROWTH: {"price_ngn": 15000, "fee_bps": 75, "max_members": 10, "api_sync": False},
        Plan.SCALE: {"price_ngn": 45000, "fee_bps": 50, "max_members": None, "api_sync": True},
    }

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="business",
    )

    name = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    # Per-business API & webhook integration settings
    integration_key = models.CharField(max_length=80, blank=True, db_index=True)
    webhook_secret = models.CharField(max_length=80, blank=True)
    webhook_url = models.URLField(max_length=500, blank=True)
    callback_url = models.URLField(max_length=500, blank=True)

    # Monetization: SaaS plan, platform fee split & payout subaccount
    plan = models.CharField(
        max_length=20,
        choices=Plan.choices,
        default=Plan.STARTER,
    )
    plan_expires_at = models.DateTimeField(null=True, blank=True)
    paystack_subaccount_code = models.CharField(max_length=80, blank=True)
    settlement_bank_name = models.CharField(max_length=120, blank=True)
    settlement_account_number = models.CharField(max_length=30, blank=True)
    settlement_account_name = models.CharField(max_length=150, blank=True)

    @property
    def platform_fee_bps(self):
        return self.PLAN_CONFIG.get(self.plan, self.PLAN_CONFIG[self.Plan.STARTER])["fee_bps"]

    @property
    def max_team_members(self):
        return self.PLAN_CONFIG.get(self.plan, self.PLAN_CONFIG[self.Plan.STARTER])["max_members"]

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class BusinessMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"
        ACCOUNTANT = "accountant", "Accountant"
        COLLECTOR = "collector", "Collector"

    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="business_memberships",
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.OWNER,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "user"],
                name="unique_business_member",
            ),
        ]

    def __str__(self):
        return f"{self.user.email} -> {self.business.name} ({self.role})"
