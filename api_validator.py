"""
API Key Validator modülü.
Verilen API anahtarlarının geçerli olup olmadığını test eder.
Desteklenen servisler: GitHub, OpenAI, Mistral, Telegram Bot, Anthropic,
HuggingFace, Replicate, Stripe, SendGrid, Twilio, Firebase, AWS, Cloudflare.
"""
import httpx
import logging
import re
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


class APIValidator:
    """API anahtarlarını doğrulayan araç."""

    @staticmethod
    async def validate_key(key: str, service: str = None) -> Dict:
        """
        Bir API anahtarını doğrular.
        Servis belirtilmezse key formatından otomatik algılar.
        
        Returns:
            {
                "valid": bool,
                "service": str,
                "details": str,
                "account_info": str (varsa)
            }
        """
        # Servis otomatik algılama
        if not service:
            service = APIValidator._detect_service(key)

        if not service:
            return {
                "valid": False,
                "service": "unknown",
                "details": "❌ Anahtar formatı tanınamadı. Lütfen servis adını belirtin.",
                "account_info": ""
            }

        # Servise göre doğrulama
        validators = {
            "github": APIValidator._validate_github,
            "openai": APIValidator._validate_openai,
            "mistral": APIValidator._validate_mistral,
            "telegram": APIValidator._validate_telegram,
            "anthropic": APIValidator._validate_anthropic,
            "huggingface": APIValidator._validate_huggingface,
            "replicate": APIValidator._validate_replicate,
            "stripe": APIValidator._validate_stripe,
            "sendgrid": APIValidator._validate_sendgrid,
            "cloudflare": APIValidator._validate_cloudflare,
        }

        validator = validators.get(service.lower())
        if not validator:
            return {
                "valid": False,
                "service": service,
                "details": f"❌ '{service}' servisi için doğrulama henüz desteklenmiyor.",
                "account_info": ""
            }

        try:
            return await validator(key)
        except Exception as e:
            return {
                "valid": False,
                "service": service,
                "details": f"❌ Doğrulama sırasında hata: {str(e)}",
                "account_info": ""
            }

    @staticmethod
    def _detect_service(key: str) -> str:
        """Key formatından servisi algılar."""
        if re.match(r'^ghp_[A-Za-z0-9_]{36,}$', key):
            return "github"
        if re.match(r'^gho_[A-Za-z0-9_]{36,}$', key):
            return "github"
        if re.match(r'^sk-[A-Za-z0-9]{20,}$', key):
            return "openai"
        if re.match(r'^sk-ant-[A-Za-z0-9-]{20,}$', key):
            return "anthropic"
        if re.match(r'^\d+:[A-Za-z0-9_-]{35,}$', key):
            return "telegram"
        if re.match(r'^hf_[A-Za-z0-9]{20,}$', key):
            return "huggingface"
        if re.match(r'^r8_[A-Za-z0-9]{20,}$', key):
            return "replicate"
        if re.match(r'^sk_(test|live)_[A-Za-z0-9]{20,}$', key):
            return "stripe"
        if re.match(r'^SG\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$', key):
            return "sendgrid"
        return ""

    @staticmethod
    async def _validate_github(key: str) -> Dict:
        """GitHub token doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.github.com/user",
                headers={"Authorization": f"token {key}"}
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "valid": True,
                    "service": "GitHub",
                    "details": "✅ Token geçerli ve aktif.",
                    "account_info": f"👤 Kullanıcı: {data.get('login', 'N/A')}\n📧 Email: {data.get('email', 'N/A')}\n📂 Public repos: {data.get('public_repos', 0)}\n🔒 Private repos: {data.get('total_private_repos', 0)}"
                }
            elif response.status_code == 401:
                return {
                    "valid": False,
                    "service": "GitHub",
                    "details": "❌ Token geçersiz veya süresi dolmuş.",
                    "account_info": ""
                }
            else:
                return {
                    "valid": False,
                    "service": "GitHub",
                    "details": f"⚠️ Beklenmeyen yanıt (HTTP {response.status_code})",
                    "account_info": ""
                }

    @staticmethod
    async def _validate_openai(key: str) -> Dict:
        """OpenAI API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {key}"}
            )

            if response.status_code == 200:
                data = response.json()
                model_count = len(data.get("data", []))
                return {
                    "valid": True,
                    "service": "OpenAI",
                    "details": "✅ API key geçerli ve aktif.",
                    "account_info": f"🤖 Erişilebilir model sayısı: {model_count}"
                }
            elif response.status_code == 401:
                return {
                    "valid": False,
                    "service": "OpenAI",
                    "details": "❌ API key geçersiz.",
                    "account_info": ""
                }
            elif response.status_code == 429:
                return {
                    "valid": True,
                    "service": "OpenAI",
                    "details": "✅ API key geçerli ama rate limit'e takıldı. Kota dolmuş olabilir.",
                    "account_info": ""
                }
            else:
                return {
                    "valid": False,
                    "service": "OpenAI",
                    "details": f"⚠️ Beklenmeyen yanıt (HTTP {response.status_code})",
                    "account_info": ""
                }

    @staticmethod
    async def _validate_mistral(key: str) -> Dict:
        """Mistral AI API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.mistral.ai/v1/models",
                headers={"Authorization": f"Bearer {key}"}
            )

            if response.status_code == 200:
                data = response.json()
                models = [m.get("id", "") for m in data.get("data", [])]
                return {
                    "valid": True,
                    "service": "Mistral AI",
                    "details": "✅ API key geçerli ve aktif.",
                    "account_info": f"🤖 Modeller: {', '.join(models[:5])}"
                }
            elif response.status_code == 401:
                return {
                    "valid": False,
                    "service": "Mistral AI",
                    "details": "❌ API key geçersiz.",
                    "account_info": ""
                }
            else:
                return {
                    "valid": False,
                    "service": "Mistral AI",
                    "details": f"⚠️ Beklenmeyen yanıt (HTTP {response.status_code})",
                    "account_info": ""
                }

    @staticmethod
    async def _validate_telegram(key: str) -> Dict:
        """Telegram Bot token doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                f"https://api.telegram.org/bot{key}/getMe"
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("ok"):
                    bot_info = data.get("result", {})
                    return {
                        "valid": True,
                        "service": "Telegram Bot",
                        "details": "✅ Bot token geçerli ve aktif.",
                        "account_info": f"🤖 Bot: @{bot_info.get('username', 'N/A')}\n📛 İsim: {bot_info.get('first_name', 'N/A')}\n🆔 ID: {bot_info.get('id', 'N/A')}"
                    }
            return {
                "valid": False,
                "service": "Telegram Bot",
                "details": "❌ Bot token geçersiz.",
                "account_info": ""
            }

    @staticmethod
    async def _validate_anthropic(key: str) -> Dict:
        """Anthropic (Claude) API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "claude-3-haiku-20240307",
                    "max_tokens": 1,
                    "messages": [{"role": "user", "content": "hi"}]
                }
            )

            if response.status_code == 200:
                return {
                    "valid": True,
                    "service": "Anthropic (Claude)",
                    "details": "✅ API key geçerli ve aktif.",
                    "account_info": ""
                }
            elif response.status_code == 401:
                return {
                    "valid": False,
                    "service": "Anthropic (Claude)",
                    "details": "❌ API key geçersiz.",
                    "account_info": ""
                }
            elif response.status_code == 429:
                return {
                    "valid": True,
                    "service": "Anthropic (Claude)",
                    "details": "✅ API key geçerli ama rate limit aktif.",
                    "account_info": ""
                }
            else:
                return {
                    "valid": False,
                    "service": "Anthropic (Claude)",
                    "details": f"⚠️ HTTP {response.status_code}",
                    "account_info": ""
                }

    @staticmethod
    async def _validate_huggingface(key: str) -> Dict:
        """HuggingFace API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://huggingface.co/api/whoami-v2",
                headers={"Authorization": f"Bearer {key}"}
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "valid": True,
                    "service": "HuggingFace",
                    "details": "✅ Token geçerli.",
                    "account_info": f"👤 Kullanıcı: {data.get('name', 'N/A')}\n📧 Email: {data.get('email', 'N/A')}"
                }
            return {
                "valid": False,
                "service": "HuggingFace",
                "details": "❌ Token geçersiz.",
                "account_info": ""
            }

    @staticmethod
    async def _validate_replicate(key: str) -> Dict:
        """Replicate API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.replicate.com/v1/account",
                headers={"Authorization": f"Token {key}"}
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "valid": True,
                    "service": "Replicate",
                    "details": "✅ API key geçerli.",
                    "account_info": f"👤 Kullanıcı: {data.get('username', 'N/A')}\n🏷️ Tip: {data.get('type', 'N/A')}"
                }
            return {
                "valid": False,
                "service": "Replicate",
                "details": "❌ API key geçersiz.",
                "account_info": ""
            }

    @staticmethod
    async def _validate_stripe(key: str) -> Dict:
        """Stripe API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.stripe.com/v1/balance",
                headers={"Authorization": f"Bearer {key}"}
            )

            if response.status_code == 200:
                is_test = "test" in key
                return {
                    "valid": True,
                    "service": "Stripe",
                    "details": f"✅ API key geçerli. {'🧪 Test modu' if is_test else '🔴 Live modu'}",
                    "account_info": ""
                }
            return {
                "valid": False,
                "service": "Stripe",
                "details": "❌ API key geçersiz.",
                "account_info": ""
            }

    @staticmethod
    async def _validate_sendgrid(key: str) -> Dict:
        """SendGrid API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.sendgrid.com/v3/user/profile",
                headers={"Authorization": f"Bearer {key}"}
            )

            if response.status_code == 200:
                return {
                    "valid": True,
                    "service": "SendGrid",
                    "details": "✅ API key geçerli.",
                    "account_info": ""
                }
            return {
                "valid": False,
                "service": "SendGrid",
                "details": "❌ API key geçersiz.",
                "account_info": ""
            }

    @staticmethod
    async def _validate_cloudflare(key: str) -> Dict:
        """Cloudflare API key doğrulama."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.cloudflare.com/client/v4/user/tokens/verify",
                headers={"Authorization": f"Bearer {key}"}
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    return {
                        "valid": True,
                        "service": "Cloudflare",
                        "details": "✅ Token geçerli ve aktif.",
                        "account_info": f"📊 Durum: {data.get('result', {}).get('status', 'N/A')}"
                    }
            return {
                "valid": False,
                "service": "Cloudflare",
                "details": "❌ Token geçersiz.",
                "account_info": ""
            }

    @staticmethod
    async def validate_from_vault(secret_name: str = None) -> Dict:
        """
        Vault'taki key'i test eder.
        secret_name verilmezse vault'taki ilk key'i test eder.
        """
        try:
            from security import list_secrets, decrypt_secret
            secrets = list_secrets()
            if not secrets:
                return {
                    "valid": False,
                    "service": "vault",
                    "details": "❌ Vault'ta kayıtlı anahtar yok.",
                    "account_info": ""
                }

            # İsim verilmişse onu bul
            target = None
            if secret_name:
                for s in secrets:
                    if secret_name.lower() in s['name'].lower():
                        target = s
                        break
            else:
                target = secrets[0]

            if not target:
                return {
                    "valid": False,
                    "service": "vault",
                    "details": f"❌ '{secret_name}' vault'ta bulunamadı.",
                    "account_info": ""
                }

            decrypted = decrypt_secret(target['name'])
            if not decrypted:
                return {
                    "valid": False,
                    "service": "vault",
                    "details": "❌ Key çözülemedi.",
                    "account_info": ""
                }

            result = await APIValidator.validate_key(decrypted)
            result["details"] = f"[Vault: {target['name']}] " + result["details"]
            return result

        except Exception as e:
            return {
                "valid": False,
                "service": "vault",
                "details": f"❌ Vault doğrulama hatası: {str(e)}",
                "account_info": ""
            }

    @staticmethod
    def format_result(result: Dict) -> str:
        """Doğrulama sonucunu kullanıcıya gösterilecek formata çevirir."""
        emoji = "✅" if result["valid"] else "❌"
        text = f"{emoji} **{result['service']} API Key Doğrulama**\n\n"
        text += f"📋 Sonuç: {result['details']}\n"
        if result.get("account_info"):
            text += f"\n📊 **Hesap Bilgileri:**\n{result['account_info']}\n"
        return text


# Global instance
api_validator = APIValidator()
