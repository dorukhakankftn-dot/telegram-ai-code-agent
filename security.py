"""
Güvenlik modülü - Gelişmiş şifreleme, VPN desteği, 2x onay sistemi, veri koruma.
"""
import re
import os
import json
import time
import hashlib
import logging
from typing import Optional, Tuple, List, Dict
from cryptography.fernet import Fernet
from config import SECRET_PATTERNS, FERNET_KEY, AUTHORIZED_CHAT_ID, DANGEROUS_OPERATIONS

logger = logging.getLogger(__name__)

# Şifreleme anahtarı yönetimi
SECRETS_DIR = "data/.secret_keys"
SECRETS_FILE = os.path.join(SECRETS_DIR, "vault.enc")
KEY_FILE = os.path.join(SECRETS_DIR, ".fernet.key")


# ==================== FERNET ŞİFRELEME ====================

def _get_fernet() -> Fernet:
    """Fernet şifreleme nesnesini döndürür veya oluşturur."""
    os.makedirs(SECRETS_DIR, exist_ok=True)

    if FERNET_KEY:
        return Fernet(FERNET_KEY.encode())

    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            key = f.read()
    else:
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
        os.chmod(KEY_FILE, 0o600)
        logger.info("🔐 Yeni Fernet anahtarı oluşturuldu.")

    return Fernet(key)


# ==================== HASSAS VERİ ALGILAMA ====================

def detect_secret(text: str) -> Tuple[bool, Optional[str]]:
    """
    Metinde hassas veri olup olmadığını kontrol eder.
    Returns: (is_secret, secret_type)
    """
    if re.search(r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}', text):
        return True, "github_token"
    if re.search(r'sk-ant-[A-Za-z0-9-]{20,}', text):
        return True, "anthropic_key"
    if re.search(r'sk-[A-Za-z0-9]{20,}', text):
        return True, "openai_key"
    if re.search(r'hf_[A-Za-z0-9]{20,}', text):
        return True, "huggingface_token"
    if re.search(r'AKIA[0-9A-Z]{16}', text):
        return True, "aws_key"
    if re.search(r'-----BEGIN (?:RSA |EC )?PRIVATE KEY-----', text):
        return True, "private_key"
    if re.search(r'SG\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', text):
        return True, "sendgrid_key"
    if re.search(r'(?:password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*\S{8,}', text, re.IGNORECASE):
        return True, "credential"

    return False, None


def censor_message(text: str) -> str:
    """Mesajdaki hassas verileri sansürler."""
    censored = text
    censored = re.sub(r'((?:ghp|gho|ghu|ghs|ghr)_)[A-Za-z0-9_]{36,}', r'\1****[SANSÜRLÜ]****', censored)
    censored = re.sub(r'(sk-)[A-Za-z0-9]{20,}', r'\1****[SANSÜRLÜ]****', censored)
    censored = re.sub(r'(sk-ant-)[A-Za-z0-9-]{20,}', r'\1****[SANSÜRLÜ]****', censored)
    censored = re.sub(r'(AKIA)[0-9A-Z]{16}', r'\1****[SANSÜRLÜ]****', censored)
    censored = re.sub(r'(hf_)[A-Za-z0-9]{20,}', r'\1****[SANSÜRLÜ]****', censored)
    censored = re.sub(r'(?<=[:=]\s)[A-Za-z0-9+/]{32,}', '****[SANSÜRLÜ]****', censored)
    return censored


# ==================== ŞİFRELİ VAULT ====================

def encrypt_secret(name: str, value: str) -> bool:
    """Hassas veriyi şifreleyerek vault'a kaydeder."""
    try:
        fernet = _get_fernet()
        vault = _load_vault()
        encrypted_value = fernet.encrypt(value.encode()).decode()
        vault[name] = {
            "value": encrypted_value,
            "type": detect_secret(value)[1] or "unknown",
            "hash": hashlib.sha256(value.encode()).hexdigest()[:16],
            "created_at": time.time(),
        }
        _save_vault(vault)
        logger.info(f"🔐 Secret '{name}' kaydedildi.")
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
    """Kaydedilmiş secret isimlerini listeler."""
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


# ==================== YETKİLENDİRME ====================

def is_authorized(chat_id: int) -> bool:
    """Kullanıcının yetkili olup olmadığını kontrol eder."""
    if not AUTHORIZED_CHAT_ID:
        return True  # Chat ID tanımlı değilse herkese izin ver (ilk kurulum)
    return str(chat_id) == str(AUTHORIZED_CHAT_ID)


# ==================== 2x ONAY SİSTEMİ ====================

class ConfirmationManager:
    """
    Tehlikeli işlemler için 2 aşamalı onay sistemi.
    Repo silme, toplu private yapma gibi işlemlerde 2 kez onay ister.
    """

    _pending: Dict[int, Dict] = {}

    @classmethod
    def is_dangerous(cls, action: str) -> bool:
        """İşlemin tehlikeli olup olmadığını kontrol eder."""
        return action in DANGEROUS_OPERATIONS

    @classmethod
    def request_confirmation(cls, chat_id: int, action: str, params: dict, description: str) -> str:
        """İlk onay isteği oluşturur."""
        cls._pending[chat_id] = {
            "action": action,
            "params": params,
            "description": description,
            "stage": 1,
            "expires": time.time() + 120,
        }
        return (
            f"⚠️ **TEHLİKELİ İŞLEM - ONAY GEREKLİ (1/2)**\n\n"
            f"📋 İşlem: {description}\n\n"
            f"🔴 Bu işlem geri alınamaz!\n"
            f"Onaylıyor musun? ✅ 'evet' veya ❌ 'hayır'"
        )

    @classmethod
    def process_response(cls, chat_id: int, response: str) -> Tuple[str, Optional[Dict]]:
        """
        Kullanıcı yanıtını işler.
        Returns: (message, action_to_execute or None)
        """
        if chat_id not in cls._pending:
            return "", None

        pending = cls._pending[chat_id]

        # Timeout kontrolü
        if time.time() > pending["expires"]:
            del cls._pending[chat_id]
            return "⏱️ Onay süresi doldu. İşlem iptal edildi.", None

        response_lower = response.lower().strip()
        positive = response_lower in ["evet", "yes", "e", "onay", "onayla", "tamam", "ok"]
        negative = response_lower in ["hayır", "no", "h", "iptal", "vazgeç", "hayir"]

        if negative:
            del cls._pending[chat_id]
            return "❌ İşlem iptal edildi.", None

        if not positive:
            return "", None  # İlgisiz mesaj

        if pending["stage"] == 1:
            pending["stage"] = 2
            pending["expires"] = time.time() + 60
            return (
                f"⚠️ **SON ONAY (2/2)**\n\n"
                f"📋 İşlem: {pending['description']}\n\n"
                f"🔴 Bu işlem GERİ ALINAMAZ! Son kez onaylıyor musun?\n"
                f"✅ 'evet' veya ❌ 'hayır'"
            ), None

        elif pending["stage"] == 2:
            action_data = {
                "action": pending["action"],
                "params": pending["params"],
            }
            del cls._pending[chat_id]
            return "✅ Çift onay alındı. İşlem yürütülüyor...", action_data

        return "", None

    @classmethod
    def has_pending(cls, chat_id: int) -> bool:
        """Bekleyen onay var mı?"""
        if chat_id not in cls._pending:
            return False
        if time.time() > cls._pending[chat_id]["expires"]:
            del cls._pending[chat_id]
            return False
        return True

    @classmethod
    def cancel(cls, chat_id: int):
        """Bekleyen onayı iptal eder."""
        cls._pending.pop(chat_id, None)


# ==================== VPN YÖNETİMİ ====================

class VPNManager:
    """VPN/Proxy bağlantı yönetimi."""

    def __init__(self):
        self.proxy_env = {
            "HTTP_PROXY": os.getenv("HTTP_PROXY", ""),
            "HTTPS_PROXY": os.getenv("HTTPS_PROXY", ""),
            "SOCKS_PROXY": os.getenv("SOCKS_PROXY", ""),
        }

    def get_httpx_proxy(self) -> Optional[str]:
        """httpx için proxy URL döndürür."""
        return self.proxy_env.get("HTTPS_PROXY") or self.proxy_env.get("HTTP_PROXY") or None

    async def check_ip(self) -> str:
        """Mevcut dış IP adresini kontrol eder."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get("https://api.ipify.org?format=json")
                if response.status_code == 200:
                    data = response.json()
                    return f"🌐 Dış IP: {data.get('ip', 'Bilinmiyor')}"
            return "❌ IP kontrol edilemedi."
        except Exception as e:
            return f"❌ IP kontrol hatası: {str(e)}"

    def get_status(self) -> str:
        """VPN/Proxy durumunu döndürür."""
        proxy = self.get_httpx_proxy()
        if proxy:
            return f"🔒 Proxy aktif: {proxy[:40]}..."
        return "🌐 Doğrudan bağlantı (proxy yok)"


# ==================== GÜVENLİK DENETİMİ ====================

class SecurityAudit:
    """Güvenlik denetimi araçları."""

    @staticmethod
    def generate_report() -> str:
        """Güvenlik raporu oluşturur."""
        report = "🔒 **Güvenlik Raporu**\n\n"

        # Şifreleme durumu
        report += "🔐 **Şifreleme:**\n"
        report += f"  • Fernet key: {'✅' if os.path.exists(KEY_FILE) or FERNET_KEY else '⚠️'}\n"

        # Dosya izinleri
        critical_files = [KEY_FILE, SECRETS_FILE]
        all_ok = True
        for path in critical_files:
            if os.path.exists(path):
                mode = oct(os.stat(path).st_mode)[-3:]
                if mode != "600":
                    report += f"  ⚠️ {path}: izin {mode} (önerilen: 600)\n"
                    all_ok = False
        if all_ok:
            report += "  • Dosya izinleri: ✅\n"

        # Vault durumu
        secrets = list_secrets()
        report += f"\n🗝️ **Vault:** {len(secrets)} kayıtlı anahtar\n"

        # Yetkilendirme
        report += f"\n👤 **Yetkilendirme:**\n"
        report += f"  • Chat ID kilidi: {'✅ Aktif' if AUTHORIZED_CHAT_ID else '⚠️ Pasif (herkes erişebilir)'}\n"

        # VPN
        vpn = VPNManager()
        report += f"\n🌐 **Ağ:** {vpn.get_status()}\n"

        return report


# Global instances
vpn_manager = VPNManager()
security_audit = SecurityAudit()
confirmation_manager = ConfirmationManager()
