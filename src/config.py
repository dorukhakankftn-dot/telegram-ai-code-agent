import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    ADMIN_CHAT_ID: int = int(os.getenv("ADMIN_CHAT_ID", ""))
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "")
    MISTRAL_API_KEYS: list[str] = [
        os.getenv("MISTRAL_API_KEY_1", ""),
        os.getenv("MISTRAL_API_KEY_2", ""),
        os.getenv("MISTRAL_API_KEY_3", ""),
        os.getenv("MISTRAL_API_KEY_4", ""),
    ]

    def __init__(self):
        self._validate_config()

    def _validate_config(self):
        if not self.ADMIN_CHAT_ID:
            raise ValueError("ADMIN_CHAT_ID environment variable not set.")
        if not self.SUPABASE_URL:
            raise ValueError("SUPABASE_URL environment variable not set.")
        if not self.SUPABASE_KEY:
            raise ValueError("SUPABASE_KEY environment variable not set.")
        if not self.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set.")
        if not self.ENCRYPTION_KEY:
            print("WARNING: ENCRYPTION_KEY not set. Generating a new one.")
            from cryptography.fernet import Fernet
            self.ENCRYPTION_KEY = Fernet.generate_key().decode()
            print(f"Generated ENCRYPTION_KEY: {self.ENCRYPTION_KEY}")
            # Ideally, save this to .env or inform user to save it.
        if not any(self.MISTRAL_API_KEYS):
            raise ValueError("At least one MISTRAL_API_KEY must be set.")

config = Config()
