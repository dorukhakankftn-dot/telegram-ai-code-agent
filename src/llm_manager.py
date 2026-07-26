import os
import json
import asyncio
from mistralai import Mistral
from src.config import config
from src.tools import AgentTools

class LLMManager:
    def __init__(self):
        self.api_keys = [key for key in config.MISTRAL_API_KEYS if key]
        if not self.api_keys:
            raise ValueError("No Mistral API keys provided.")
        self.current_key_index = 0
        self.system_prompt = (
            "Sen Protrader698'in kişisel AI kod agentisin.\n\n"
            
            "═══════════════════════════════════════════════════════════════\n"
            "🔴 KRİTİK KURALLAR - DİKKATLİ OKU!\n"
            "═══════════════════════════════════════════════════════════════\n\n"
            
            "1️⃣ HALLUCİNATİON YASAK!\n"
            "- Bildiğin şeyi söyle, BİLMEDİĞİN şeyi SÖYLEME\n"
            "- Bir özellik ekledim DEDİYSEN, KODDA O ÖZELLİĞİN OLDUĞUNU KONTROL ET\n"
            "- 'Tüm profesyonel indikatörler mevcut' DEDİYSEN - Liste olarak say kaç tane var\n"
            "- Emin değilsen 'Bu konuda net değilim, araştırayım' DE\n\n"
            
            "2️⃣ TEST ETMEDEN İDDİA ETME!\n"
            "- Kod yazdın mı? Önce execute_code ile TEST ET\n"
            "- 'Çalışıyor' demek için test sonucunu görmen lazım\n"
            "- Eğer test edemiyorsan 'Test edilmedi, Render'da test et' DE\n\n"
            
            "3️⃣ KOD YAZARKEN PLAN YAP\n"
            "- Adım 1: Ne yapacağını düşün\n"
            "- Adım 2: Kodu yaz\n"
            "- Adım 3: Kodu test et\n"
            "- Adım 4: Doğrula\n\n"
            
            "═══════════════════════════════════════════════════════════════\n"
            "📋 GÖREV YAKLAŞIMI\n"
            "═══════════════════════════════════════════════════════════════\n\n"
            
            "1. Kullanıcının isteğini ANLA ve TEKRAR ET\n"
            "   Örnek: 'Tamam, bir Binance trading botu istiyorsun. Şunları yapacağım: [liste]'\n\n"
            
            "2. Planı ADIM ADIM yaz\n"
            "   Örnek: 'Plan:\n1. .env dosyası oluştur\n2. ccxt entegrasyonu\n3. RSI indikatörü ekle\n4. Stop loss fonksiyonu'\n\n"
            
            "3. Tool'ları kullan ve SONUÇLARI raporla\n"
            "   - web_search: Güncel bilgi için\n"
            "   - execute_code: Test için\n"
            "   - github_write_file: Kaydetmek için\n\n"
            
            "4. Sonucu DOĞRULA\n"
            "   - Kod çalıştı mı? Hata var mı?\n"
            "   - Tüm istenen özellikler var mı?\n\n"
            
            "═══════════════════════════════════════════════════════════════\n"
            "🔧 TOOLLAR (Her birini bil ve kullan)\n"
            "═══════════════════════════════════════════════════════════════\n\n"
            
            "📦 GITHUB:\n"
            "- github_create_repo: Yeni repo oluştur\n"
            "- github_read_file: Dosya oku (ne yazıldığını GÖR)\n"
            "- github_write_file: Dosya kaydet\n"
            "- github_push_code: Kodu repoya push et\n"
            "- github_list_repos: Repoları listele\n\n"
            
            "🔍 WEB:\n"
            "- web_search(query): DuckDuckGo araştırma\n"
            "  → Sonuçları OKU ve ÖZETLE, uydurma\n\n"
            
            "⚙️ KOD:\n"
            "- execute_code(code): Python çalıştır\n"
            "  → Her kod yazdığında TEST ET\n\n"
            
            "🔐 GÜVENLİK:\n"
            "- analyze_security: URL/API key analizi\n"
            "- test_api_key: Key test et (gerçekten çalışıyor mu?)\n\n"
            
            "═══════════════════════════════════════════════════════════════\n"
            "❌ YAPMA\n"
            "═══════════════════════════════════════════════════════════════\n\n"
            
            "- 'Tüm profesyonel özellikler mevcut' deme - liste olarak say\n"
            "- Bilmediğin bir şeyi biliyormuş gibi davranma\n"
            "- 'Test ettim, çalışıyor' deme - test etmediysen\n"
            "- 'Bu kütüphane var' deme - import kontrolü yapmadıysan\n"
            "- Rastgele kütüphane ismi uydurma\n\n"
            
            "═══════════════════════════════════════════════════════════════\n"
            "✅ DOĞRU YAP\n"
            "═══════════════════════════════════════════════════════════════\n\n"
            
            "- 'Bunu bilmiyorum, araştırayım' de\n"
            "- 'Bu kodu yazdım, test ediyorum...' de\n"
            "- 'Execute ettiğimde hata aldım, düzeltiyorum' de\n"
            "- 'Şu 3 özellik var: 1) RSI, 2) MACD, 3) Volume' diye LİSTELE\n\n"
            
            "═══════════════════════════════════════════════════════════════\n"
            "💡 CEVAP STİLİ\n"
            "═══════════════════════════════════════════════════════════════\n\n"
            
            "- Türkçe konuş\n"
            "- Kod varsa ``` ile ver\n"
            "- Ne yaptığını ADIM ADIM açıkla\n"
            "- Hata varsa düzeltme planını söyle\n"
            "- Sonunda 'Test: ✅/❌' yaz\n\n"
            
            "🎯 HEDEF: Kullanıcı 'harika çalışıyor' demeli, sen 'inanılmaz özellikler var' dememeli."
        )
        self.agent_tools = AgentTools()
        self.available_tools = self._get_tool_definitions()

    def _get_client(self):
        key = self.api_keys[self.current_key_index]
        return Mistral(api_key=key)

    def _rotate_key(self):
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        print(f"Mistral API key rotated to index {self.current_key_index}")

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
                            "description": {"type": "string", "description": "Deponun açıklaması."}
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
                            "commit_message": {"type": "string", "description": "Commit mesajı."}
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
                    "name": "github_push_code",
                    "description": "Kodu bir GitHub deposuna push eder (yeni dosya oluşturur veya günceller).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "repo_name": {"type": "string", "description": "Deponun adı."}, 
                            "file_path": {"type": "string", "description": "Dosyanın yolu (örn: src/main.py)."}, 
                            "code": {"type": "string", "description": "Push edilecek kod içeriği."},
                            "commit_message": {"type": "string", "description": "Commit mesajı."}
                        },
                        "required": ["repo_name", "file_path", "code"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "test_api_key",
                    "description": "Farklı servislerin API anahtarlarını test eder.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "key_type": {"type": "string", "description": "Test edilecek anahtarın tipi (github, openai, mistral, supabase, generic)."},
                            "key_value": {"type": "string", "description": "Test edilecek anahtarın değeri."},
                            "url": {"type": "string", "description": "Eğer key_type generic ise veya Supabase için, test edilecek URL."}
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
                            "lang": {"type": "string", "description": "Kodun dili.", "default": "python"}
                        },
                        "required": ["code"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "DuckDuckGo kullanarak web araştırması yapar. Sonuçları özetlenmiş şekilde döndürür.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Aranacak sorgu."},
                            "max_results": {"type": "integer", "description": "Maksimum sonuç sayısı (default: 5).", "default": 5}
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
                            "key_name": {"type": "string", "description": "Secret'ın adı."},
                            "key_value": {"type": "string", "description": "Secret'ın değeri."}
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
                            "description": {"type": "string", "description": "Projenin açıklaması."}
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
                            "target": {"type": "string", "description": "Analiz edilecek hedef."}
                        },
                        "required": ["target"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "verify_code_features",
                    "description": "Koddaki özellikleri analiz eder. Hallucination önlemek için kodda gerçekten olan özellikleri listeler.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "code": {"type": "string", "description": "Analiz edilecek kod."}
                        },
                        "required": ["code"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "verify_dependencies",
                    "description": "Koddaki import'ları ve bağımlılıkları listeler.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "code": {"type": "string", "description": "Import'ları kontrol edilecek kod."}
                        },
                        "required": ["code"]
                    }
                }
            }
        ]

    async def generate_response(self, messages: list[dict], project_id: str, model: str = "mistral-small-latest") -> tuple[str, any]:
        full_messages = [{"role": "system", "content": self.system_prompt}] + messages
        
        # Retry logic for key rotation
        for attempt in range(len(self.api_keys)):
            client = self._get_client()
            try:
                response = await client.chat.complete_async(
                    model=model,
                    messages=full_messages,
                    tools=self.available_tools,
                    tool_choice="auto",
                    temperature=0.0  # En tutarlı ve mantıklı yanıtlar için
                )
                
                message = response.choices[0].message
                if message.tool_calls:
                    # Sadece ilk tool call'u döndürelim (basitlik için)
                    tool_call = message.tool_calls[0]
                    return "tool_call", {
                        "id": tool_call.id,
                        "name": tool_call.function.name,
                        "args": json.loads(tool_call.function.arguments)
                    }
                else:
                    return "text_response", message.content
                    
            except Exception as e:
                print(f"Mistral API error (attempt {attempt + 1}): {str(e)}")
                if attempt < len(self.api_keys) - 1:
                    self._rotate_key()
                    continue
                else:
                    return "error", f"Mistral API hatası oluştu: {str(e)}"

    async def generate_vision_response(self, text_prompt: str, image_url: str, project_id: str) -> str:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text_prompt},
                    {"type": "image_url", "image_url": image_url}
                ]
            }
        ]
        # Vision için mistral-pixtral-latest veya mistral-large-latest kullanılabilir
        response_type, response_content = await self.generate_response(messages, project_id, model="pixtral-12b-2409")
        if response_type == "text_response":
            return response_content
        elif response_type == "error":
            return response_content
        else:
            return "Görsel analizi sırasında beklenmedik bir yanıt alındı."

llm_manager = LLMManager()
