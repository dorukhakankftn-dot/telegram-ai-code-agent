from src.config import config

def is_admin(chat_id: int) -> bool:
    return chat_id == config.ADMIN_CHAT_ID
