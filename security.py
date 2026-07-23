"""
Güvenlik modülü - API Key algılama, mesaj sansürleme ve Fernet şifreleme.
"""
import re
import os
import json
import logging
from typing import Optional, Tuple
from cryptography.fernet import Fernet
from config import SECRET_PATTERNS, FERNET_KEY

logger = logging.getLogger(__name__)

# Şifreleme anahtarı yönetimi
SECRETS_DIR = "data/.secret_keys"
SECRETS_FILE = os.path.join(SECRETS_DIR, "vault.enc")
KEY_FILE = os.path.join(SECRETS_DIR, ".fernet.key")


def _get_fernet() -> Fernet:
    """Fernet şifreleme nesnesini döndürür veya oluşturur."""
    os.makedirs(SECRETS_DIR, exist_ok=True)

    # Ortam değişkeninden key varsa onu kullan
    if FERNET_KEY:
        return Fernet(FERNET_KEY.encode())

    # Yoksa dosyadan oku veya yeni oluştur
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            key = f.read()
    else:
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
        os.chmod(KEY_FILE, 0o600)
        logger.info("Yeni Fernet anahtarı oluşturuldu.")

    return Fernet(key)


def detect_secret(text: str) -> Tuple[bool, Optional[str]]:
    """
    Metinde hassas veri (API key, şifre vb.) olup olmadığını kontrol eder.
    Returns: (is_secret, secret_type)
    """
    # GitHub Token
    if re.search(r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}', text):
        return True, "github_token"

    # OpenAI API Key
    if re.search(r'sk-[A-Za-z0-9]{20,}', text):
        return True, "openai_key"

    # AWS Keys
    if re.search(r'AKIA[0-9A-Z]{16}', text):
        return True, "aws_key"

    # Private Keys
    if re.search(r'-----BEGIN (?:RSA |EC )?PRIVATE KEY-----', text):
        return True, "private_key"

    # Generic password/token patterns
    if re.search(r'(?:password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*\S{8,}', text, re.IGNORECASE):
        return True, "credential"

    # Mistral API Key pattern
    if re.search(r'[a-zA-Z0-9]{32,}', text) and any(
        keyword in text.lower() for keyword in ['key', 'token', 'secret', 'password', 'api']
    ):
        return True, "generic_key"

    return False, None


def encrypt_secret(name: str, value: str) -> bool:
    """Hassas veriyi şifreleyerek vault'a kaydeder."""
    try:
        fernet = _get_fernet()

        # Mevcut vault'u oku
        vault = _load_vault()

        # Yeni secret'ı ekle
        encrypted_value = fernet.encrypt(value.encode()).decode()
        vault[name] = {
            "value": encrypted_value,
            "type": detect_secret(value)[1] or "unknown",
        }

        # Vault'u kaydet
        _save_vault(vault)
        logger.info(f"Secret '{name}' güvenli şekilde kaydedildi.")
        return True

    except Exception as e:
        logger.error(f"Secret kaydetme hatası: {e}")
        return False


def decrypt_secret(name: str) -> Optional[str]:
    """Vault'tan şifrelenmiş veriyi çözer."""
    try:
        fernet = _get_fernet()
        vault = _load_vault()

        if name not in vault:
            return None

        encrypted_value = vault[name]["value"]
        return fernet.decrypt(encrypted_value.encode()).decode()

    except Exception as e:
        logger.error(f"Secret çözme hatası: {e}")
        return None


def list_secrets() -> list:
    """Kaydedilmiş secret isimlerini listeler (değerleri göstermez)."""
    vault = _load_vault()
    return [{"name": k, "type": v.get("type", "unknown")} for k, v in vault.items()]


def delete_secret(name: str) -> bool:
    """Vault'tan bir secret'ı siler."""
    vault = _load_vault()
    if name in vault:
        del vault[name]
        _save_vault(vault)
        return True
    return False


def censor_message(text: str) -> str:
    """Mesajdaki hassas verileri sansürler."""
    censored = text

    # GitHub tokens
    censored = re.sub(
        r'((?:ghp|gho|ghu|ghs|ghr)_)[A-Za-z0-9_]{36,}',
        r'\1****[SANSÜRLENDI]****',
        censored
    )

    # OpenAI keys
    censored = re.sub(r'(sk-)[A-Za-z0-9]{20,}', r'\1****[SANSÜRLENDI]****', censored)

    # AWS keys
    censored = re.sub(r'(AKIA)[0-9A-Z]{16}', r'\1****[SANSÜRLENDI]****', censored)

    # Generic long alphanumeric strings that look like keys
    censored = re.sub(
        r'(?<=[:=]\s)[A-Za-z0-9+/]{32,}',
        '****[SANSÜRLENDI]****',
        censored
    )

    return censored


def _load_vault() -> dict:
    """Vault dosyasını yükler."""
    if not os.path.exists(SECRETS_FILE):
        return {}
    try:
        fernet = _get_fernet()
        with open(SECRETS_FILE, "rb") as f:
            encrypted_data = f.read()
        decrypted_data = fernet.decrypt(encrypted_data)
        return json.loads(decrypted_data.decode())
    except Exception as e:
        logger.error(f"Vault yükleme hatası: {e}")
        return {}


def _save_vault(vault: dict):
    """Vault dosyasını kaydeder."""
    os.makedirs(SECRETS_DIR, exist_ok=True)
    fernet = _get_fernet()
    data = json.dumps(vault).encode()
    encrypted_data = fernet.encrypt(data)
    with open(SECRETS_FILE, "wb") as f:
        f.write(encrypted_data)
    os.chmod(SECRETS_FILE, 0o600)
