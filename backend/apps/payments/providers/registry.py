from .demo import DemoProvider
from .paystack import PaystackProvider, is_paystack_configured


def get_payment_provider(provider_name=None):
    name = (provider_name or "").strip().lower()
    if name == "demo":
        return DemoProvider()
    if name == "paystack":
        return PaystackProvider()
    if is_paystack_configured():
        return PaystackProvider()
    return DemoProvider()
