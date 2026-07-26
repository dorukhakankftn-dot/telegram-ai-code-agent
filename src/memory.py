from src.supabase_client import supabase_client
import uuid
import datetime
from src.llm_manager import llm_manager

class MemoryManager:
    def __init__(self):
        self.max_context_messages = 15  # LLM'e gönderilecek max mesaj sayısı
        self.summary_threshold = 15     # Kaç mesajdan sonra özet yapılacak
    
    async def save_message(self, project_id: str, role: str, content: str):
        data, count = await supabase_client.table("conversations").insert({
            "id": str(uuid.uuid4()),
            "project_id": project_id,
            "role": role,
            "content": content,
            "timestamp": datetime.datetime.now().isoformat()
        }).execute()
        return data.data

    async def get_messages(self, project_id: str, limit: int = 10) -> list[dict]:
        data, count = await supabase_client.table("conversations")\
            .select("role,content,timestamp")\
            .eq("project_id", project_id)\
            .order("timestamp", desc=True)\
            .limit(limit)\
            .execute()
        return data.data

    async def get_context_messages(self, project_id: str) -> list[dict]:
        """Özet ve son mesajları birlikte döndürür - token verimliliği için."""
        messages = await self.get_messages(project_id, limit=self.max_context_messages)
        summary = await self.get_latest_summary(project_id)
        
        context = {
            "messages": messages,
            "summary": summary
        }
        return context

    async def save_important_info(self, project_id: str, info_type: str, content: str, tags: list = None):
        """Önemli bilgileri (API bilgisi, çözüm, öğrenme) ayrı kaydeder."""
        data, count = await supabase_client.table("important_info").insert({
            "id": str(uuid.uuid4()),
            "project_id": project_id,
            "info_type": info_type,  # 'api_info', 'solution', 'learning', 'preference'
            "content": content,
            "tags": tags or [],
            "created_at": datetime.datetime.now().isoformat()
        }).execute()
        return data.data

    async def get_important_info(self, project_id: str, info_type: str = None) -> list[dict]:
        """Kaydedilmiş önemli bilgileri getirir."""
        query = supabase_client.table("important_info")\
            .select("id,info_type,content,tags,created_at")\
            .eq("project_id", project_id)
        
        if info_type:
            query = query.eq("info_type", info_type)
        
        data, count = await query.order("created_at", desc=True).execute()
        return data.data

    async def search_learned(self, project_id: str, query_text: str) -> list[dict]:
        """Öğrenilen bilgilerde arama yapar."""
        # Basit string matching - gerçek uygulamada full-text search kullanılabilir
        all_learned = await self.get_important_info(project_id, info_type="learning")
        
        query_lower = query_text.lower()
        results = []
        
        for item in all_learned:
            if query_lower in item.get("content", "").lower():
                results.append(item)
        
        return results[:10]  # Max 10 sonuç

    async def summarize_messages(self, project_id: str, messages: list[dict]) -> str:
        # LLM'e gönderilecek mesaj formatı
        messages_for_llm = [{"role": msg["role"], "content": msg["content"]} for msg in messages]
        
        # LLM'den özetleme isteği
        # Burada LLM'in sadece metin yanıtı vermesi beklenir, tool call değil.
        response_type, summary_text = await llm_manager.generate_response(messages_for_llm, project_id)
        
        if response_type != "text_response":
            return "Özetleme sırasında bir hata oluştu veya beklenmedik bir yanıt alındı."

        first_message_timestamp = messages[-1]["timestamp"] if messages else datetime.datetime.now().isoformat()
        last_message_timestamp = messages[0]["timestamp"] if messages else datetime.datetime.now().isoformat()

        data, count = await supabase_client.table("summaries").insert({
            "id": str(uuid.uuid4()),
            "project_id": project_id,
            "summary_text": summary_text,
            "message_range": f"{first_message_timestamp}-{last_message_timestamp}",
            "created_at": datetime.datetime.now().isoformat()
        }).execute()
        return summary_text

    async def get_latest_summary(self, project_id: str) -> str | None:
        data, count = await supabase_client.table("summaries")\
            .select("summary_text")\
            .eq("project_id", project_id)\
            .order("created_at", desc=True)\
            .limit(1)\
            .execute()
        if data.data:
            return data.data[0]["summary_text"]
        return None

memory_manager = MemoryManager()
