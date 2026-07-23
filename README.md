# 🤖 Telegram Otonom AI Kod Ajanı

Mistral AI (codestral-latest) destekli, Telegram üzerinden çalışan otonom kod ajanı. Render Web Service üzerinde ücretsiz deploy edilebilir.

## 🏗️ Mimari

```
┌─────────────────────────────────────────────────┐
│                  FastAPI Server                   │
│              (Render Web Service)                 │
├─────────────────────────────────────────────────┤
│  /health  │  /ping  │  /webhook                  │
├─────────────────────────────────────────────────┤
│           Telegram Bot Handler                   │
│     (Typing Indicator + Message Router)          │
├──────────┬──────────┬──────────┬────────────────┤
│ Security │   LLM    │  Memory  │     Tools      │
│ (Fernet) │(Mistral) │ (SQLite) │ (GitHub/Web)   │
└──────────┴──────────┴──────────┴────────────────┘
```

## ✨ Özellikler

- **Çift Beyin (Key Rotasyonu):** İki Mistral API anahtarı arasında otomatik geçiş
- **Kalıcı Hafıza:** SQLite tabanlı konuşma geçmişi ve görev checkpoint'leri
- **Güvenlik:** API key/şifre otomatik algılama, sansürleme ve Fernet şifreleme
- **Typing Indicator:** İşlem sırasında sürekli "yazıyor..." durumu
- **Araçlar:** GitHub API, Web Arama, Dosya İşlemleri, Kod Analizi
- **Render Uyumlu:** Ücretsiz plan, /health endpoint ile uptime monitoring

## 🚀 Kurulum (Render)

### 1. GitHub'dan Deploy

1. Bu repoyu fork'layın veya Render'a bağlayın
2. Render Dashboard → New → Web Service
3. GitHub reposunu seçin
4. Ayarlar:
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`

### 2. Ortam Değişkenleri

| Değişken | Zorunlu | Açıklama |
|----------|---------|----------|
| `TELEGRAM_BOT_TOKEN` | ✅ | BotFather'dan alınan bot token |
| `MISTRAL_API_KEY_1` | ✅ | Mistral AI API anahtarı #1 |
| `MISTRAL_API_KEY_2` | ❌ | Mistral AI API anahtarı #2 (rotasyon için) |
| `GITHUB_TOKEN` | ❌ | GitHub Personal Access Token |
| `FERNET_KEY` | ❌ | Şifreleme anahtarı (otomatik üretilir) |
| `RENDER_EXTERNAL_URL` | ❌ | Render tarafından otomatik sağlanır |
| `PORT` | ❌ | Render tarafından otomatik sağlanır |

### 3. Webhook Ayarı

Deploy sonrası Render URL'niz otomatik olarak webhook olarak ayarlanır:
```
https://your-service.onrender.com/webhook
```

### 4. Uptime Monitoring

Render ücretsiz plan 15 dakika inaktiviteden sonra uyur. Bunu önlemek için:
- [UptimeRobot](https://uptimerobot.com/) veya [Cron-job.org](https://cron-job.org/) kullanın
- Monitor URL: `https://your-service.onrender.com/health`
- Interval: 5-10 dakika

## 🛠️ Yerel Geliştirme

```bash
# Bağımlılıkları kur
pip install -r requirements.txt

# Ortam değişkenlerini ayarla
export TELEGRAM_BOT_TOKEN="your-token"
export MISTRAL_API_KEY_1="your-key"

# Polling modunda çalıştır
python main.py
```

## 📁 Proje Yapısı

```
telegram-ai-code-agent/
├── main.py              # FastAPI ana uygulama + webhook
├── telegram_bot.py      # Telegram bot handler ve komutlar
├── llm_manager.py       # Mistral API load balancer
├── memory.py            # SQLite hafıza ve checkpoint
├── security.py          # Fernet şifreleme ve secret yönetimi
├── tools.py             # GitHub, Web, Dosya, Kod araçları
├── config.py            # Konfigürasyon ve sabitler
├── requirements.txt     # Python bağımlılıkları
├── render.yaml          # Render deploy konfigürasyonu
└── README.md            # Bu dosya
```

## 🔐 Güvenlik

- Sohbette gönderilen API key/şifre otomatik algılanır
- Mesaj Telegram'dan silinir
- Değer Fernet ile şifrelenerek `.secret_keys/vault.enc` dosyasına kaydedilir
- `/secrets` komutuyla kayıtlı anahtarlar listelenebilir

## 📝 Lisans

MIT License
