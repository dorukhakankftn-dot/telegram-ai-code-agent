from src.config import config
from cryptography.fernet import Fernet
import re

def is_admin(chat_id: int) -> bool:
    return chat_id == config.ADMIN_CHAT_ID

class Encryptor:
    def __init__(self):
        if not config.ENCRYPTION_KEY:
            raise ValueError("ENCRYPTION_KEY is not set in config. Please set it or restart the application to generate one.")
        self.f = Fernet(config.ENCRYPTION_KEY.encode())

    def encrypt(self, data: str) -> str:
        return self.f.encrypt(data.encode()).decode()

    def decrypt(self, encrypted_data: str) -> str:
        return self.f.decrypt(encrypted_data.encode()).decode()

encryptor = Encryptor()

def detect_and_mask_secrets(text: str) -> tuple[str, list[str]]:
    found_secrets = []
    masked_text_parts = []
    last_idx = 0

    # Regex patterns for common API keys/tokens
    # Order matters: more specific patterns first
    patterns = [
        (r'(ghp_[0-9a-zA-Z]{36})', 'GitHub PAT'),  # GitHub Personal Access Token
        (r'(sk-[a-zA-Z0-9]{32,})', 'OpenAI/Mistral Key'),  # OpenAI/Mistral Secret Key
        (r'(eyJ[a-zA-Z0-9-_=]+\.[a-zA-Z0-9-_=]+\.[a-zA-Z0-9-_=]+)', 'JWT'), # JWTs (Supabase anon key might match)
        (r'(AIza[0-9A-Za-z-_]{35})', 'Google API Key'), # Google API Key
        # Generic pattern for key=value or key: value, capturing the value part
        (r'(?:api_key|token|password|secret|key|auth)[\s=:]+["\\]?([a-zA-Z0-9_\-\./\+]{16,})["\\]?', 'Generic Key Value'),
        (r'([a-zA-Z0-9]{32}-([a-zA-Z0-9]{4}-){3}[a-zA-Z0-9]{12})', 'UUID-like Key') # UUID-like keys
    ]

    # Collect all matches with their start and end indices
    all_matches = []
    for pattern_regex, name in patterns:
        for match in re.finditer(pattern_regex, text):
            secret_value = match.group(1) if name == 'Generic Key Value' else match.group(0)
            if secret_value:
                all_matches.append((match.start(), match.end(), secret_value))
    
    # Sort matches by their start index to process them in order
    all_matches.sort(key=lambda x: x[0])

    for start, end, secret_value in all_matches:
        # Add text before the current secret
        if start > last_idx:
            masked_text_parts.append(text[last_idx:start])
        
        # Add the masked secret
        masked_text_parts.append('[MASKED_SECRET]')
        found_secrets.append(secret_value)
        last_idx = end
    
    # Add any remaining text after the last secret
    if last_idx < len(text):
        masked_text_parts.append(text[last_idx:])

    return ''.join(masked_text_parts), list(set(found_secrets)) # Use set to remove duplicates
