from src.config import config
from cryptography.fernet import Fernet

def is_admin(chat_id: int) -> bool:
    return chat_id == config.ADMIN_CHAT_ID

class Encryptor:
    def __init__(self):
        if not config.ENCRYPTION_KEY:
            raise ValueError("ENCRYPTION_KEY is not set in config.")
        self.f = Fernet(config.ENCRYPTION_KEY.encode())

    def encrypt(self, data: str) -> str:
        return self.f.encrypt(data.encode()).decode()

    def decrypt(self, encrypted_data: str) -> str:
        return self.f.decrypt(encrypted_data.encode()).decode()

encryptor = Encryptor()
