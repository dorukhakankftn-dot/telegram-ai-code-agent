"""
LLM Manager - Mistral API 4-Key Load Balancer + Vision (Pixtral) desteği.
4 API anahtarını havuz olarak yönetir, rate limit durumunda otomatik geçiş yapar.
"""
import httpx
import asyncio
import time
import base64
import logging
from typing import List, Dict, Optional
from config import (
    MISTRAL_API_KEY_1,
    MISTRAL_API_KEY_2,
    MISTRAL_API_KEY_3,
    MISTRAL_API_KEY_4,
    MISTRAL_BASE_URL,
    MISTRAL_MODEL,
    MISTRAL_VISION_MODEL,
)

logger = logging.getLogger(__name__)


class MistralLoadBalancer:
    """
    4 Mistral API anahtarını yöneten load balancer.
    Rate limit veya hata durumunda otomatik olarak sonraki anahtara geçer.
    """

    def __init__(self):
        self.keys = []
        for i, key in enumerate([MISTRAL_API_KEY_1, MISTRAL_API_KEY_2, MISTRAL_API_KEY_3, MISTRAL_API_KEY_4], 1):
            if key:
                self.keys.append({
                    "key": key,
                    "name": f"KEY_{i}",
                    "blocked_until": 0,
                    "request_count": 0,
                    "error_count": 0,
                })

        if not self.keys:
            raise ValueError("En az bir MISTRAL_API_KEY tanımlanmalıdır!")

        self.current_index = 0
        logger.info(f"🔑 Load Balancer: {len(self.keys)} anahtar aktif.")

    def _get_available_key(self) -> Optional[Dict]:
        """Kullanılabilir bir anahtar döndürür."""
        now = time.time()

        for i in range(len(self.keys)):
            idx = (self.current_index + i) % len(self.keys)
            key_info = self.keys[idx]
            if key_info["blocked_until"] <= now:
                self.current_index = idx
                return key_info

        # Tüm anahtarlar bloklanmışsa, en erken açılacak olanı döndür
        earliest = min(self.keys, key=lambda k: k["blocked_until"])
        return earliest

    def _block_key(self, key_info: Dict, duration: int = 60):
        """Anahtarı belirli süre bloklar."""
        key_info["blocked_until"] = time.time() + duration
        key_info["error_count"] += 1
        logger.warning(f"🔴 {key_info['name']} bloklandı ({duration}s). Sonraki anahtara geçiliyor.")
        self.current_index = (self.current_index + 1) % len(self.keys)

    async def chat_completion(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 4096,
        model: str = None,
    ) -> str:
        """
        Mistral API'ye chat completion isteği gönderir.
        Rate limit durumunda otomatik key rotasyonu yapar.
        """
        use_model = model or MISTRAL_MODEL
        last_error = None
        max_retries = len(self.keys) * 2 + 1

        for attempt in range(max_retries):
            key_info = self._get_available_key()
            if not key_info:
                raise Exception("Kullanılabilir API anahtarı bulunamadı!")

            # Bloklu ise bekle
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
                            "model": use_model,
                            "messages": messages,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                    )

                    if response.status_code == 200:
                        data = response.json()
                        key_info["request_count"] += 1
                        return data["choices"][0]["message"]["content"]

                    elif response.status_code == 429:
                        retry_after = int(response.headers.get("Retry-After", 60))
                        self._block_key(key_info, retry_after)
                        continue

                    elif response.status_code in (401, 403):
                        self._block_key(key_info, 3600)
                        logger.error(f"❌ Geçersiz anahtar: {key_info['name']}")
                        continue

                    else:
                        error_text = response.text
                        logger.error(f"API hatası ({response.status_code}): {error_text[:200]}")
                        self._block_key(key_info, 30)
                        last_error = f"API Error {response.status_code}"
                        continue

            except httpx.TimeoutException:
                logger.error(f"⏱️ Timeout - {key_info['name']}")
                self._block_key(key_info, 15)
                last_error = "Timeout"
                continue

            except Exception as e:
                logger.error(f"Beklenmeyen hata: {str(e)}")
                self._block_key(key_info, 30)
                last_error = str(e)
                continue

        raise Exception(f"Tüm denemeler başarısız. Son hata: {last_error}")

    async def vision_completion(
        self,
        text_prompt: str,
        image_url: str = None,
        image_base64: str = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> str:
        """
        Pixtral modeli ile görsel analizi yapar.
        image_url veya image_base64'ten birini alır.
        """
        content = []

        # Metin ekle
        content.append({"type": "text", "text": text_prompt})

        # Görsel ekle
        if image_url:
            content.append({
                "type": "image_url",
                "image_url": {"url": image_url}
            })
        elif image_base64:
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
            })

        messages = [
            {"role": "user", "content": content}
        ]

        return await self.chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            model=MISTRAL_VISION_MODEL,
        )

    def get_status(self) -> Dict:
        """Load balancer durumunu döndürür."""
        now = time.time()
        status = {
            "active_keys": len(self.keys),
            "current_key": self.keys[self.current_index]["name"] if self.keys else None,
            "total_requests": sum(k["request_count"] for k in self.keys),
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
