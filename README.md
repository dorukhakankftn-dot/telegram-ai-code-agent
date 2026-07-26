# Telegram AI Code Agent

Protrader698'in kişisel AI kod agenti. Ultra profesyonel yazılım mühendisi ve siber güvenlik uzmanı seviyesinde hizmet verir.

## Güncellemeler (V2.2)
- **Uzun Mesaj Desteği**: Telegram 4096 karakter limiti aşan yanıtlar otomatik olarak parçalara bölünür.
- **Öğrenme Sistemi**: `/learn`, `/learned`, `/remember` komutları ile bilgileri kaydetme ve arama.
- **Güvenli Kod Sandbox**: Tehlikeli kod kalıpları (os, subprocess, eval, etc.) engellenir.
- **Gelişmiş Web Araştırma**: DuckDuckGo sonuçları özetlenmiş formatta döndürülür.
- **Gelişmiş Güvenlik Analizi**: URL ve API key analizi, şüpheli pattern'ler tespit edilir.
- **GitHub Push Kodu**: Kodu repoya direkt olarak push etme yeteneği.
- **Token Verimliliği**: Optimize edilmiş system prompt ve context management.

## Özellikler
- **Tool-Calling**: GitHub, kod yürütme, web araştırma, API testi vb. için akıllı araç kullanımı.
- **Otomatik Secret Algılama**: Mesajlardaki hassas verileri algılar ve maskeler.
- **Proje Yönetimi**: Çoklu proje desteği ve her projeye özel secret/context yönetimi.
- **Güvenlik**: Sadece admin chat ID'ye yanıt verir, secret'ları şifreli saklar.
- **Öğrenme Sistemi**: Öğrenilen bilgileri hatırlama ve arama.
- **Uzun Mesaj desteği**: 4096+ karakter yanıtları otomatik bölme.

## Komutlar
| Komut | Açıklama |
|-------|----------|
| `/start` | Botu başlatır |
| `/newproject [isim]` | Yeni proje oluşturur |
| `/projects` | Projeleri listeler |
| `/switch [proje]` | Proje değiştirir |
| `/secret [anahtar] [değer]` | Secret kaydeder |
| `/secrets` | Secret anahtarlarını listeler |
| `/task [açıklama]` | Görev ekler |
| `/tasks` | Görevleri listeler |
| `/done [id]` | Görevi tamamlar |
| `/learn [bilgi]` | Bilgi öğrenir |
| `/learned` | Öğrenilenleri listeler |
| `/remember [arama]` | Öğrenilenlerde arar |
| `/clear` | Geçmişi temizler |
| `/help` | Yardım gösterir |

## Kurulum
1. `.env.example` dosyasını `.env` olarak kopyalayın ve doldurun.
2. `pip install -r requirements.txt` ile bağımlılıkları yükleyin.
3. Supabase tablolarını oluşturun (şemalar aşağıdadır).
4. `uvicorn main:app --host 0.0.0.0 --port 8000` ile başlatın.

## Supabase Şeması
```sql
CREATE TABLE projects (id UUID PRIMARY KEY, name TEXT, description TEXT, created_at TIMESTAMPTZ, status TEXT);
CREATE TABLE conversations (id UUID PRIMARY KEY, project_id UUID, role TEXT, content TEXT, timestamp TIMESTAMPTZ);
CREATE TABLE secrets (id UUID PRIMARY KEY, project_id UUID, key_name TEXT, encrypted_value TEXT);
CREATE TABLE summaries (id UUID PRIMARY KEY, project_id UUID, summary_text TEXT, message_range TEXT, created_at TIMESTAMPTZ);
CREATE TABLE tasks (id UUID PRIMARY KEY, project_id UUID REFERENCES projects(id), description TEXT, status TEXT, created_at TIMESTAMPTZ, completed_at TIMESTAMPTZ);
CREATE TABLE important_info (id UUID PRIMARY KEY, project_id UUID, info_type TEXT, content TEXT, tags TEXT[], created_at TIMESTAMPTZ);
```

---
**Geliştirildi: OpenHands + Protrader698**
