# Telegram AI Code Agent

Protrader698'in kişisel AI kod agenti. Ultra profesyonel yazılım mühendisi ve siber güvenlik uzmanı seviyesinde hizmet verir.

## Güncellemeler (V2.1)
- **Mistral SDK Entegrasyonu**: Mistral'in resmi Python SDK'sı (`mistralai`) kullanılmaya başlandı.
- **Gelişmiş Function Calling**: Mistral'in yerel function calling sistemi ile tool kullanımı stabilize edildi.
- **Hata Yönetimi**: API hataları ve istisnalar artık kullanıcıya debug amaçlı gösteriliyor.
- **Key Rotation**: API anahtarı hatalarında otomatik olarak bir sonraki anahtara geçiş yapılıyor.
- **Vision Desteği**: `pixtral-12b-2409` modeli ile görsel analiz yeteneği iyileştirildi.

## Özellikler
- **Tool-Calling**: GitHub, kod yürütme, web araştırma, API testi vb. için akıllı araç kullanımı.
- **Otomatik Secret Algılama**: Mesajlardaki hassas verileri algılar ve maskeler.
- **Proje Yönetimi**: Çoklu proje desteği ve her projeye özel secret/context yönetimi.
- **Güvenlik**: Sadece admin chat ID'ye yanıt verir, secret'ları şifreli saklar.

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
```

---
**Manus AI** tarafından geliştirilmiştir.
