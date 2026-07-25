from src.supabase_client import supabase_client
import uuid
import datetime

class ProjectManager:
    def __init__(self):
        self.active_project_id: str | None = None

    async def create_project(self, name: str, description: str) -> dict:
        project_id = str(uuid.uuid4())
        data, count = await supabase_client.table("projects").insert({
            "id": project_id,
            "name": name,
            "description": description,
            "created_at": datetime.datetime.now().isoformat(),
            "status": "active"
        }).execute()
        self.active_project_id = project_id
        return data[1][0]

    async def list_projects(self) -> list[dict]:
        data, count = await supabase_client.table("projects")\
            .select("id,name,description,status")\
            .order("created_at", desc=True)\
            .execute()
        return data[1]

    async def switch_project(self, project_name_or_id: str) -> dict | None:
        # Proje adına göre veya ID'ye göre arama yap
        data, count = await supabase_client.table("projects")\
            .select("id,name,description,status")\
            .or_(f"name.eq.{project_name_or_id},id.eq.{project_name_or_id}")\
            .limit(1)\
            .execute()
        
        if data[1]:
            self.active_project_id = data[1][0]["id"]
            return data[1][0]
        return None

    async def save_secret(self, project_id: str, key_name: str, value: str):
        # TODO: Şifreleme eklenecek
        data, count = await supabase_client.table("secrets").insert({
            "id": str(uuid.uuid4()),
            "project_id": project_id,
            "key_name": key_name,
            "encrypted_value": value # Şimdilik düz metin
        }).execute()
        return data

    async def get_secrets(self, project_id: str) -> list[dict]:
        data, count = await supabase_client.table("secrets")\
            .select("key_name")\
            .eq("project_id", project_id)\
            .execute()
        return data[1]

    async def get_secret_value(self, project_id: str, key_name: str) -> str | None:
        data, count = await supabase_client.table("secrets")\
            .select("encrypted_value")\
            .eq("project_id", project_id)\
            .eq("key_name", key_name)\
            .limit(1)\
            .execute()
        if data[1]:
            return data[1][0]["encrypted_value"]
        return None

project_manager = ProjectManager()
