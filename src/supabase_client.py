from supabase import create_client, Client
from src.config import config

class SupabaseClient:
    def __init__(self):
        self._client: Client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)
        self._create_tasks_table()

    def _create_tasks_table(self):
        # Bu kısım Supabase'de tabloyu otomatik oluşturmak için değil, 
        # uygulamanın başlatılması sırasında tablonun varlığını kontrol etmek veya 
        # bir SQL dosyası çalıştırmak için kullanılabilir. 
        # Supabase Python kütüphanesi doğrudan tablo oluşturma SQL'i çalıştırmaz.
        # Bu nedenle, kullanıcının Supabase arayüzünden veya CLI ile tabloyu oluşturması gerekmektedir.
        # Şimdilik bu metod sadece bir placeholder olarak kalacaktır.
        print("Supabase 'tasks' tablosunun varlığı kontrol ediliyor veya oluşturulması bekleniyor.")

    def get_client(self) -> Client:
        return self._client

supabase_client = SupabaseClient().get_client()
