"""
LLM Manager - Mistral API Çift Beyin & Key Rotasyonu.
İki API anahtarını havuz olarak yönetir, rate limit durumunda otomatik geçiş yapar.
"""
import httpx
import asyncio
import time
import logging
from typing import List, Dict, Optional
from config import (
    MISTRAL_API_KEY_1,
    MISTRAL_API_KEY_2,
    MISTRAL_BASE_URL,
    MISTRAL_MODEL,
    SYSTEM_PROMPT,
)

logger = logging.getLogger(__name__)


class MistralLoadBalancer:
    """
    İki Mistral API anahtarını yöneten load balancer.
    Rate limit veya hata durumunda otomatik olarak diğer anahtara geçer.
    """

    def __init__(self):
        self.keys = []
        if MISTRAL_API_KEY_1:
            self.keys.append({
                "key": MISTRAL_API_KEY_1,
                "name": "KEY_1",
                "blocked_until": 0,
                "request_count": 0,
                "error_count": 0,
            })
        if MISTRAL_API_KEY_2:
            self.keys.append({
                "key": MISTRAL_API_KEY_2,
                "name": "KEY_2",
                "blocked_until": 0,
                "request_count": 0,
                "error_count": 0,
            })

        if not self.keys:
            raise ValueError("En az bir MISTRAL_API_KEY tanımlanmalıdır!")

        self.current_index = 0

    def _get_available_key(self) -> Optional[Dict]:
        """Kullanılabilir bir anahtar döndürür."""
        now = time.time()

        # Önce mevcut anahtarı dene
        for i in range(len(self.keys)):
            idx = (self.current_index + i) % len(self.keys)
            key_info = self.keys[idx]
            if key_info["blocked_until"] <= now:
                self.current_index = idx
                return key_info

        # Tüm anahtarlar bloklanmışsa, en erken açılacak olanı bekle
        earliest = min(self.keys, key=lambda k: k["blocked_until"])
        wait_time = earliest["blocked_until"] - now
        logger.warning(f"Tüm anahtarlar bloklu. {wait_time:.1f}s bekleniyor...")
        return earliest

    def _block_key(self, key_info: Dict, duration: int = 60):
        """Anahtarı belirli süre bloklar."""
        key_info["blocked_until"] = time.time() + duration
        key_info["error_count"] += 1
        logger.warning(f"{key_info['name']} bloklandı ({duration}s). Hata sayısı: {key_info['error_count']}")

        # Sonraki anahtara geç
        self.current_index = (self.current_index + 1) % len(self.keys)

    async def chat_completion(
        self,
        messages: List[Dict],
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        Mistral API'ye chat completion isteği gönderir.
        Rate limit durumunda otomatik key rotasyonu yapar.
        """
        # System prompt'u mesajlara ekle
        full_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages

        last_error = None
        max_retries = len(self.keys) * 2  # Her anahtar için 2 deneme

        for attempt in range(max_retries):
            key_info = self._get_available_key()
            if not key_info:
                raise Exception("Kullanılabilir API anahtarı bulunamadı!")

            # Bloklanmış anahtar için bekle
            wait_time = key_info["blocked_until"] - time.time()
            if wait_time > 0:
                await asyncio.sleep(min(wait_time, 30))

            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    response = await client.post(
                        f"{MISTRAL_BASE_URL}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {key_info['key']}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": MISTRAL_MODEL,
                            "messages": full_messages,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                    )

                    if response.status_code == 200:
                        data = response.json()
                        key_info["request_count"] += 1
                        return data["choices"][0]["message"]["content"]

                    elif response.status_code == 429:
                        # Rate limit - anahtarı blokla ve diğerine geç
                        retry_after = int(response.headers.get("Retry-After", 60))
                        self._block_key(key_info, retry_after)
                        logger.warning(f"Rate limit! {key_info['name']} -> sonraki anahtar. Retry-After: {retry_after}s")
                        continue

                    elif response.status_code in (401, 403):
                        # Geçersiz anahtar - kalıcı olarak blokla
                        self._block_key(key_info, 3600)
                        logger.error(f"Geçersiz anahtar: {key_info['name']}")
                        continue

                    else:
                        error_text = response.text
                        logger.error(f"API hatası ({response.status_code}): {error_text}")
                        self._block_key(key_info, 30)
                        last_error = f"API Error {response.status_code}: {error_text}"
                        continue

            except httpx.TimeoutException:
                logger.error(f"Timeout hatası - {key_info['name']}")
                self._block_key(key_info, 15)
                last_error = "İstek zaman aşımına uğradı"
                continue

            except Exception as e:
                logger.error(f"Beklenmeyen hata: {str(e)}")
                self._block_key(key_info, 30)
                last_error = str(e)
                continue

        raise Exception(f"Tüm denemeler başarısız oldu. Son hata: {last_error}")

    def get_status(self) -> Dict:
        """Load balancer durumunu döndürür."""
        now = time.time()
        status = {
            "active_keys": len(self.keys),
            "current_key": self.keys[self.current_index]["name"] if self.keys else None,
            "keys": []
        }
        for key_info in self.keys:
            status["keys"].append({
                "name": key_info["name"],
                "available": key_info["blocked_until"] <= now,
                "request_count": key_info["request_count"],
                "error_count": key_info["error_count"],
            })
        return status


# Global instance
llm = MistralLoadBalancer()
