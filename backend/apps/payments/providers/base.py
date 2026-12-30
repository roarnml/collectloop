class PaymentProviderError(Exception):
    """Raised when an upstream payment provider fails or returns an invalid response."""


class BasePaymentProvider:
    name: str = "base"

    def initiate_payment(self, payment, callback_url=None):
        """
        Provision a payment attempt with the provider.

        Returns a dict with:
          - checkout_url: str (empty if no external redirect is needed)
          - provider_reference: str
          - next_step: str
        """
        raise NotImplementedError

    def verify_payment(self, payment):
        """
        Authoritatively verify the payment status with the provider and update
        the local PaymentTransaction / PaymentRequest records.

        Returns a dict with:
          - status: str
          - message: str
        """
        raise NotImplementedError
