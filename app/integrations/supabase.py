import httpx
from app.core.config import settings

class SupabaseClient:
    def __init__(self):
        self.url = settings.SUPABASE_URL
        self.anon_key = settings.SUPABASE_ANON_KEY
        self.service_role_key = settings.SUPABASE_SERVICE_ROLE_KEY

    def is_configured(self) -> bool:
        return bool(self.url and self.anon_key)

supabase_client = SupabaseClient()

