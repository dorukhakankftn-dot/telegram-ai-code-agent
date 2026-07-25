import os
import httpx
import json
from src.config import config

class LLMManager:
    def __init__(self):
        self.api_keys = [key for key in config.MISTRAL_API_KEYS if key]
        if not self.api_keys:
            raise ValueError("No Mistral API keys provided.")
        self.current_key_index = 0
        self.base_url = "https://api.mistral.ai/v1/chat/completions"
        self.system_prompt = "Sen ultra profesyonel bir yazılım AI agentisin. Sadece admin'e hizmet edersin. Yazılım, bilişim, kod, mimari konularında uzmansın. Kısa, net, doğru yanıt ver. Gereksiz açıklama yapma. Hata yapma. Türkçe yanıt ver."

    def _get_next_api_key(self):
        key = self.api_keys[self.current_key_index]
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        return key

    async def generate_response(self, messages: list[dict]) -> str:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {self._get_next_api_key()}"
        }
        
        full_messages = [{"role": "system", "content": self.system_prompt}] + messages

        payload = {
            "model": "mistral-large-latest", # Veya başka bir uygun model
            "messages": full_messages,
            "temperature": 0.7,
            "max_tokens": 1000, # Token verimliliği için ayarlanabilir
        }

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(self.base_url, headers=headers, json=payload, timeout=30.0)
                response.raise_for_status()  # HTTP hatalarını yakala
                response_data = response.json()
                return response_data["choices"][0]["message"]["content"]
            except httpx.HTTPStatusError as e:
                print(f"HTTP hatası oluştu: {e.response.status_code} - {e.response.text}")
                # Rate limit durumunda anahtar değiştirme mantığı burada genişletilebilir
                return "Üzgünüm, şu anda bir sorun yaşıyorum. Lütfen daha sonra tekrar deneyin."
            except httpx.RequestError as e:
                print(f"İstek hatası oluştu: {e}")
                return "Üzgünüm, ağ bağlantısında bir sorun oluştu."
            except Exception as e:
                print(f"Beklenmedik bir hata oluştu: {e}")
                return "Üzgünüm, beklenmedik bir hata oluştu."

llm_manager = LLMManager()
