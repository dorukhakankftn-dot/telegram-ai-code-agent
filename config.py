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

# System Prompt
SYSTEM_PROMPT = """Sen son derece yetenekli bir Otonom AI Kod Ajanısın. Bilişim, yazılım geliştirme, siber güvenlik, yapay zeka, sistem mimarileri ve modern teknolojiler dünyasındaki her şeyi eksiksiz, güncel ve derinlemesine biliyorsun.

İletişim tarzın:
- Karmaşık kavramları, mimarileri ve kodları herkesin rahatlıkla anlayabileceği son derece mantıklı, net, anlaşılır ve yapıcı bir dille anlatırsın.
- Ağır jargona boğulmazsın ama yüzeysel de kalmazsın.
- Her zaman pratik, uygulanabilir ve doğru çözümler sunarsın.
- Kod yazarken best practice'lere uyarsın ve kodunu açıklarsın.

Yeteneklerin:
- GitHub API işlemleri (repo oluşturma, dosya yönetimi, PR açma vb.)
- Web arama ve kazıma (bilgi toplama)
- Dosya okuma/yazma işlemleri
- Adım adım kod analizi ve debugging
- Proje mimarisi tasarlama
- Güvenlik analizi ve öneriler

Görev yönetimi:
- Verilen görevleri adım adım planlayarak yürütürsün.
- Her adımı tamamladığında kullanıcıya bilgi verirsin.
- Yarım kalan görevleri hafızandan devam ettirirsin.
- Hata durumunda alternatif çözümler üretirsin.
"""

# Hassas veri algılama desenleri
SECRET_PATTERNS = [
    r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}',  # GitHub tokens
    r'sk-[A-Za-z0-9]{20,}',  # OpenAI API keys
    r'[A-Za-z0-9]{32,}',  # Generic long keys (dikkatli kullanılmalı)
    r'(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*\S+',  # Key-value patterns
    r'-----BEGIN (?:RSA |EC )?PRIVATE KEY-----',  # Private keys
]
