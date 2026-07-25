# Telegram AI Code Agent

Bu proje, belirli bir admin kullanıcısına hizmet veren, yapay zeka destekli bir Telegram botudur. Bot, yazılım geliştirme süreçlerinde yardımcı olmak üzere tasarlanmıştır. Proje bazlı çalışır, konuşma geçmişini ve secret'ları Supabase üzerinde yönetir.

## Özellikler

- **Token/API Verimliliği**: Kısa sistem prompt'ları, gerektiğinde özetleme ve gereksiz API çağrılarından kaçınma ile optimize edilmiş token kullanımı.
- **Admin Kontrolü**: Sadece `ADMIN_CHAT_ID` olarak belirlenen kullanıcıya hizmet verir.
- **Render Free Plan Uyumlu**: FastAPI ve webhook modu kullanarak Render'ın ücretsiz planında çalışacak şekilde tasarlanmıştır.
- **Mistral API Key Rotasyonu**: Rate limit sorunlarını aşmak için 4 farklı Mistral API anahtarı arasında otomatik geçiş yapar.
- **Görsel Okuma**: Mistral'in vision özelliği (pixtral modeli) ile kullanıcı tarafından gönderilen görselleri analiz eder.
- **Web Araştırma**: DuckDuckGo arama motorunu kullanarak ücretsiz web araştırması yapar.
- **Secret Şifreleme**: Python `cryptography` kütüphanesi (Fernet) ile hassas verileri şifreleyerek saklar.
- **Günlük Görev Yönetimi**: Supabase üzerinde görevleri yönetir, ekleme, listeleme ve tamamlama imkanı sunar.
- **Proje Bazlı Çalışma**: Her proje için ayrı konuşma geçmişi ve secret yönetimi.
- **GitHub Entegrasyonu**: GitHub repoları oluşturma, dosya okuma/yazma/güncelleme yeteneği.
- **Kod Yürütme**: Python kodlarını sandbox ortamında çalıştırma (şimdilik).
- **Supabase Entegrasyonu**: Konuşma geçmişi, projeler, secret'lar, özetler ve görevler için Supabase veritabanı kullanımı.

## Mimari

Proje aşağıdaki ana bileşenlerden oluşmaktadır:

- `main.py`: FastAPI uygulaması, webhook endpoint'i ve sağlık kontrolü (`/health`) endpoint'i.
- `src/config.py`: Tüm ortam değişkenlerini yükler ve doğrular.
- `src/telegram_bot.py`: Bot komutları, mesaj işleme, admin kontrolü, fotoğraf işleme ve görev yönetimi.
- `src/llm_manager.py`: Mistral AI entegrasyonu, API anahtar rotasyonu, verimli token kullanımı ve görsel analiz (`vision`) özelliği.
- `src/memory.py`: Supabase'de konuşma geçmişini saklama ve özetleme.
- `src/security.py`: Admin chat ID kontrolü, yetkisiz erişim engelleme, secret şifreleme ve deşifreleme.
- `src/tools.py`: Agent'ın kullanabileceği araçlar (GitHub, kod çalıştırma, DuckDuckGo web araştırma).
- `src/supabase_client.py`: Supabase bağlantısı ve tablo oluşturma (eğer yoksa).
- `src/project_manager.py`: Proje oluşturma, yönetme, proje bazlı secret'ları ve görevleri saklama.

## Kurulum

### 1. Ortam Değişkenleri

`.env.example` dosyasını kopyalayarak `.env` adında bir dosya oluşturun ve aşağıdaki değişkenleri doldurun:

```
ADMIN_CHAT_ID=<Telegram Admin Chat ID'niz>
SUPABASE_URL=<Supabase Proje URL'niz>
SUPABASE_KEY=<Supabase Anon Key'iniz>
MISTRAL_API_KEY_1=<Mistral API Key 1>
MISTRAL_API_KEY_2=<Mistral API Key 2 (isteğe bağlı)>
MISTRAL_API_KEY_3=<Mistral API Key 3 (isteğe bağlı)>
MISTRAL_API_KEY_4=<Mistral API Key 4 (isteğe bağlı)>
TELEGRAM_BOT_TOKEN=<Telegram Bot Token'ınız>
WEBHOOK_URL=<Render tarafından sağlanacak webhook URL'niz>
ENCRYPTION_KEY=<Secret'ları şifrelemek için kullanılan anahtar. Boş bırakılırsa otomatik oluşturulur ve loglanır, ancak üretim ortamında manuel olarak ayarlamanız önerilir.>
```

**Not**: `WEBHOOK_URL` değeri, Render'da uygulamanızı dağıttıktan sonra alacağınız URL olacaktır. İlk dağıtımda boş bırakabilirsiniz, ancak botun çalışması için daha sonra güncellemeniz gerekecektir. `ENCRYPTION_KEY` boş bırakılırsa, uygulama başlatıldığında otomatik olarak bir anahtar oluşturulur ve konsola yazdırılır. Bu anahtarı güvenli bir yere kaydetmeniz ve `.env` dosyanıza eklemeniz şiddetle tavsiye edilir, aksi takdirde şifrelenmiş secret'lara erişilemez.

### 2. Bağımlılıkların Yüklenmesi

```bash
pip install -r requirements.txt
```

### 3. Supabase Tablolarının Oluşturulması

Supabase projenizde aşağıdaki tabloları oluşturmanız gerekmektedir. Bu tabloların şemaları `src/supabase_client.py` dosyasında belirtilmiştir. Tabloları manuel olarak oluşturabilir veya Supabase CLI/UI kullanarak şemaları içe aktarabilirsiniz.

- `conversations`
- `projects`
- `secrets`
- `summaries`
- `tasks`

Örnek SQL şemaları:

```sql
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    project_id UUID NOT NULL
);

CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    status TEXT
);

CREATE TABLE secrets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL,
    key_name TEXT NOT NULL,
    encrypted_value TEXT NOT NULL
);

CREATE TABLE summaries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL,
    summary_text TEXT NOT NULL,
    message_range TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES projects(id),
    description TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);
```

### 4. Uygulamayı Çalıştırma (Yerel)

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. Render'a Dağıtım

Bu proje, Render üzerinde ücretsiz bir web hizmeti olarak dağıtılabilir. Render'da yeni bir web hizmeti oluştururken aşağıdaki ayarları kullanın:

- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Ortam değişkenlerinizi Render paneli üzerinden ayarlayın.

Dağıtım tamamlandıktan sonra Render size bir `WEBHOOK_URL` sağlayacaktır. Bu URL'yi `.env` dosyanızdaki ve Render ortam değişkenlerinizdeki `WEBHOOK_URL` alanına eklemeyi unutmayın. Ayrıca, Telegram botunuzun webhook'unu bu URL'ye ayarlamanız gerekecektir (bu işlem uygulama başlatıldığında otomatik olarak yapılacaktır).

## Bot Komutları

- `/start`: Botu başlatır ve karşılama mesajı gönderir.
- `/newproject [isim]`: Yeni bir proje oluşturur ve onu aktif proje yapar.
- `/projects`: Mevcut tüm projeleri listeler.
- `/switch [proje_adı_veya_id]`: Aktif projeyi değiştirir.
- `/secret [anahtar] [değer]`: Aktif projeye özel bir secret kaydeder.
- `/secrets`: Aktif projenin kayıtlı secret anahtarlarını listeler (değerleri gizlidir).
- `/clear`: Aktif projenin konuşma geçmişini temizler (WIP).
- `/task [açıklama]`: Yeni görev ekler.
- `/tasks`: Bugünkü ve bekleyen görevleri listeler.
- `/done [task_id veya numara]`: Görevi tamamlar.
- `/help`: Tüm komutları listeler.

## Geliştirme Notları

- `src/tools.py` içindeki `execute_code` fonksiyonu şu an için basit bir `subprocess` kullanımıyla Python kodunu çalıştırmaktadır. Güvenlik ve izolasyon için daha gelişmiş bir sandbox ortamı entegrasyonu düşünülebilir.
- `src/memory.py` içindeki `summarize_messages` fonksiyonu şu an için basit bir özetleme yapmaktadır. LLM tabanlı daha gelişmiş özetleme mantığı eklenecektir.

---

**Manus AI** tarafından oluşturulmuştur.
