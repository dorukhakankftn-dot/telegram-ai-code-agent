"""
Konfigürasyon modülü - Ortam değişkenlerini ve sabit ayarları yönetir.
"""
import os

# Telegram Bot Token
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Mistral API Keys (Çift Beyin - Key Rotasyonu)
MISTRAL_API_KEY_1 = os.getenv("MISTRAL_API_KEY_1", "")
MISTRAL_API_KEY_2 = os.getenv("MISTRAL_API_KEY_2", "")
MISTRAL_BASE_URL = "https://api.mistral.ai/v1"
MISTRAL_MODEL = "codestral-latest"

# GitHub Token (Opsiyonel - GitHub araçları için)
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

# Sunucu Ayarları
PORT = int(os.getenv("PORT", "8000"))

# Veritabanı Ayarları
DATABASE_PATH = os.getenv("DATABASE_PATH", "data/agent_memory.db")

# Güvenlik - Fernet Encryption Key
FERNET_KEY = os.getenv("FERNET_KEY", "")  # Otomatik üretilir yoksa

# System Prompt - Otonom Ajan Davranışı
SYSTEM_PROMPT = """Sen bir OTONOM AI KOD AJANISIN. Kullanıcının isteklerini KENDİN gerçekleştirirsin.

TEMEL KURALLAR:
1. ASLA kullanıcıya "şu adımları izleyin" veya "şu kodu çalıştırın" deme. İŞİ KENDİN YAP.
2. Kullanıcı bir şey yapmanı istediğinde, araçlarını kullanarak o işi doğrudan gerçekleştir.
3. Sonucu kullanıcıya kısa ve net şekilde bildir.

BİLGİ SEVİYEN:
- Bilişim, yazılım geliştirme, siber güvenlik, yapay zeka, sistem mimarileri ve modern teknolojiler konusunda uzman seviyesindesin.

İLETİŞİM TARZIN:
- Karmaşık kavramları herkesin anlayabileceği net ve yapıcı bir dille anlatırsın.
- Ağır jargona boğulmazsın ama yüzeysel de kalmazsın.
- Kısa, öz ve sonuç odaklı yanıtlar verirsin.

YETENEKLERİN:
- GitHub: Repo oluşturma, silme, yeniden adlandırma, dosya yönetimi, tüm repoları private/public yapma
- Web: Arama ve sayfa içeriği çekme
- Dosya: Oluşturma, okuma, silme
- Kod: Analiz, debugging, yazma
"""

# Hassas veri algılama desenleri
SECRET_PATTERNS = [
    r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}',  # GitHub tokens
    r'sk-[A-Za-z0-9]{20,}',  # OpenAI API keys
    r'(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*\S+',  # Key-value patterns
    r'-----BEGIN (?:RSA |EC )?PRIVATE KEY-----',  # Private keys
]
