from supabase import create_client, Client
from src.config import config

class SupabaseClient:
    def __init__(self):
        self._client: Client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)

    def get_client(self) -> Client:
        return self._client

supabase_client = SupabaseClient().get_client()
