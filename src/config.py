import os
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

class Config:
    ADMIN_CHAT_ID: int = int(os.getenv("ADMIN_CHAT_ID", ""))
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    MISTRAL_API_KEYS: list[str] = [
        os.getenv("MISTRAL_API_KEY_1", ""),
        os.getenv("MISTRAL_API_KEY_2", ""),
        os.getenv("MISTRAL_API_KEY_3", ""),
        os.getenv("MISTRAL_API_KEY_4", ""),
    ]
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "")

    def __init__(self):
        self._validate_config()
        self._ensure_encryption_key()

    def _validate_config(self):
        if not self.ADMIN_CHAT_ID:
            raise ValueError("ADMIN_CHAT_ID environment variable not set.")
        if not self.SUPABASE_URL:
            raise ValueError("SUPABASE_URL environment variable not set.")
        if not self.SUPABASE_KEY:
            raise ValueError("SUPABASE_KEY environment variable not set.")
        if not self.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set.")
        if not any(self.MISTRAL_API_KEYS):
            raise ValueError("At least one MISTRAL_API_KEY must be set.")

    def _ensure_encryption_key(self):
        if not self.ENCRYPTION_KEY:
            generated_key = Fernet.generate_key().decode()
            self.ENCRYPTION_KEY = generated_key
            print(f"WARNING: ENCRYPTION_KEY not set. Generated a new one: {generated_key}. Please add this to your .env file.")

config = Config()
