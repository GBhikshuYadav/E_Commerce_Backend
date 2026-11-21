from app.core.config import settings

class RazorpayClient:
    def __init__(self):
        self.key_id = settings.RAZORPAY_KEY_ID
        self.key_secret = settings.RAZORPAY_KEY_SECRET

    def is_configured(self) -> bool:
        return bool(self.key_id and self.key_secret)

razorpay_client = RazorpayClient()

