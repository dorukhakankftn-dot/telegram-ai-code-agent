import os
import httpx
import json
from src.config import config
from src.tools import AgentTools

class LLMManager:
    def __init__(self):
        self.api_keys = [key for key in config.MISTRAL_API_KEYS if key]
        if not self.api_keys:
            raise ValueError("No Mistral API keys provided.")
        self.current_key_index = 0
        self.base_url = "https://api.mistral.ai/v1/chat/completions"
        self.system_prompt = (
            "Sen Protrader698'in kişisel AI kod agentisin. Ultra profesyonel yazılım mühendisi ve siber güvenlik uzmanısın. Kuralların:\n"
            "1. Hassas veri gördüğünde UYAR ve secret'a kaydetmeyi öner\n"
            "2. Hata yapma, emin olmadığında sor\n"
            "3. Kısa ve net yanıt ver\n"
            "4. Tool'ları akıllıca kullan\n"
            "5. Güvenlik her zaman öncelik\n"
            "Yeteneklerin: GitHub yönetimi, kod yazma/çalıştırma, API test, web araştırma, proje yönetimi, secret yönetimi, güvenlik analizi."
        )
        self.agent_tools = AgentTools()
        self.available_tools = self._get_tool_definitions()

    def _get_next_api_key(self):
        key = self.api_keys[self.current_key_index]
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        return key

    def _get_tool_definitions(self):
        return [
            {
                "type": "function",
                "function": {
                    "name": "github_create_repo",
                    "description": "Yeni bir GitHub deposu oluşturur.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "repo_name": {"type": "string", "description": "Oluşturulacak deponun adı."}, 
                            "description": {"type": "string", "description": "Deponun açıklaması.", "default": ""}
                        },
                        "required": ["repo_name"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "github_read_file",
                    "description": "Bir GitHub deposundaki dosyanın içeriğini okur.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "repo_name": {"type": "string", "description": "Deponun adı."}, 
                            "file_path": {"type": "string", "description": "Okunacak dosyanın yolu."}
                        },
                        "required": ["repo_name", "file_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "github_write_file",
                    "description": "Bir GitHub deposundaki dosyayı oluşturur veya günceller.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "repo_name": {"type": "string", "description": "Deponun adı."}, 
                            "file_path": {"type": "string", "description": "Yazılacak dosyanın yolu."}, 
                            "content": {"type": "string", "description": "Dosyanın içeriği."}, 
                            "commit_message": {"type": "string", "description": "Commit mesajı.", "default": "Update file via AI agent"}
                        },
                        "required": ["repo_name", "file_path", "content"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "github_list_repos",
                    "description": "Kullanıcının GitHub depolarını listeler.",
                    "parameters": {"type": "object", "properties": {}}
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "test_api_key",
                    "description": "Farklı servislerin API anahtarlarını test eder (GitHub, OpenAI, Mistral, Supabase veya genel bir URL).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "key_type": {"type": "string", "description": "Test edilecek anahtarın tipi (github, openai, mistral, supabase, generic)."},
                            "key_value": {"type": "string", "description": "Test edilecek anahtarın değeri.", "default": ""},
                            "url": {"type": "string", "description": "Eğer key_type generic ise veya Supabase için, test edilecek URL.", "default": ""}
                        },
                        "required": ["key_type"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "execute_code",
                    "description": "Python kodu çalıştırır ve çıktısını döndürür.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "code": {"type": "string", "description": "Çalıştırılacak Python kodu."}, 
                            "lang": {"type": "string", "description": "Kodun dili (şu an sadece python destekleniyor).", "default": "python"}
                        },
                        "required": ["code"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "DuckDuckGo kullanarak web araştırması yapar ve sonuçları döndürür.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Aranacak sorgu."}
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "save_secret",
                    "description": "Belirtilen proje için bir secret kaydeder.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "project_id": {"type": "string", "description": "Secret'ın kaydedileceği projenin ID'si."}, 
                            "key_name": {"type": "string", "description": "Secret'ın adı (örn: API_KEY)."},
                            "key_value": {"type": "string", "description": "Secret'ın değeri.", "format": "password"}
                        },
                        "required": ["project_id", "key_name", "key_value"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_secret",
                    "description": "Belirtilen proje için bir secret'ın değerini okur.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "project_id": {"type": "string", "description": "Secret'ın okunacağı projenin ID'si."}, 
                            "key_name": {"type": "string", "description": "Secret'ın adı."}
                        },
                        "required": ["project_id", "key_name"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_project",
                    "description": "Yeni bir proje oluşturur.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "Projenin adı."}, 
                            "description": {"type": "string", "description": "Projenin açıklaması.", "default": ""}
                        },
                        "required": ["name"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "list_projects",
                    "description": "Mevcut projeleri listeler.",
                    "parameters": {"type": "object", "properties": {}}
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "switch_project",
                    "description": "Aktif projeyi değiştirir.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "project_identifier": {"type": "string", "description": "Projenin adı veya ID'si."} 
                        },
                        "required": ["project_identifier"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "analyze_security",
                    "description": "Bir anahtar veya URL'nin güvenliğini analiz eder.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "target": {"type": "string", "description": "Analiz edilecek hedef (anahtar veya URL)."}
                        },
                        "required": ["target"]
                    }
                }
            }
        ]

    async def generate_response(self, messages: list[dict], project_id: str, model: str = "mistral-large-latest") -> tuple[str, dict | None]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {self._get_next_api_key()}"
        }
        
        full_messages = [{"role": "system", "content": self.system_prompt}] + messages

        payload = {
            "model": model,
            "messages": full_messages,
            "temperature": 0.7,
            "max_tokens": 1000,
            "tools": self.available_tools,
            "tool_choice": "auto"
        }

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(self.base_url, headers=headers, json=payload, timeout=60.0)
                response.raise_for_status()
                response_data = response.json()
                
                choice = response_data["choices"][0]
                if "tool_calls" in choice["message"]:
                    tool_call = choice["message"]["tool_calls"][0]
                    function_name = tool_call["function"]["name"]
                    function_args = json.loads(tool_call["function"]["arguments"])
                    return "tool_call", {"name": function_name, "args": function_args}
                else:
                    return "text_response", choice["message"]["content"]
            except httpx.HTTPStatusError as e:
                print(f"HTTP hatası oluştu: {e.response.status_code} - {e.response.text}")
                return "error", f"Üzgünüm, şu anda bir sorun yaşıyorum. Lütfen daha sonra tekrar deneyin. Hata: {e.response.status_code}"
            except httpx.RequestError as e:
                print(f"İstek hatası oluştu: {e}")
                return "error", f"Üzgünüm, ağ bağlantısında bir sorun oluştu. Hata: {e}"
            except Exception as e:
                print(f"Beklenmedik bir hata oluştu: {e}")
                return "error", f"Üzgünüm, beklenmedik bir hata oluştu: {e}"

    async def generate_vision_response(self, text_prompt: str, image_url: str, project_id: str) -> str:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text_prompt},
                    {"type": "image_url", "image_url": {"url": image_url}}
                ]
            }
        ]
        # Vision için doğrudan metin yanıtı bekliyoruz, tool call değil.
        response_type, response_content = await self.generate_response(messages, project_id, model="mistral-large-latest")
        if response_type == "text_response":
            return response_content
        else:
            return "Görsel analizi sırasında beklenmedik bir yanıt alındı."

llm_manager = LLMManager()
