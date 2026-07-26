from src.supabase_client import supabase_client
from src.security import encryptor
import uuid
import datetime
import asyncio

class ProjectManager:
    def __init__(self):
        self.active_project_id: str | None = None

    async def _retry_on_lock(self, func, *args, max_retries=3, delay=0.5):
        """Database locked hatası için retry mekanizması"""
        for attempt in range(max_retries):
            try:
                return await func(*args)
            except Exception as e:
                error_msg = str(e).lower()
                if 'locked' in error_msg or 'timeout' in error_msg:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(delay * (attempt + 1))
                        continue
                raise
        raise Exception(f"İşlem {max_retries} denemeden sonra başarısız oldu")

    async def create_project(self, name: str, description: str) -> dict:
        async def _create():
            project_id = str(uuid.uuid4())
            data, count = await supabase_client.table("projects").insert({
                "id": project_id,
                "name": name,
                "description": description,
                "created_at": datetime.datetime.now().isoformat(),
                "status": "active"
            }).execute()
            self.active_project_id = project_id
            return data.data[0]
        return await self._retry_on_lock(_create)

    async def list_projects(self) -> list[dict]:
        async def _list():
            data, count = await supabase_client.table("projects")\
                .select("id,name,description,status")\
                .order("created_at", desc=True)\
                .execute()
            return data.data
        return await self._retry_on_lock(_list)

    async def switch_project(self, project_identifier: str) -> dict | None:
        async def _switch():
            data, count = await supabase_client.table("projects")\
                .select("id,name,description,status")\
                .or_(f"name.eq.{project_identifier},id.eq.{project_identifier}")\
                .limit(1)\
                .execute()
            
            if data.data:
                self.active_project_id = data.data[0]["id"]
                return data.data[0]
            return None
        return await self._retry_on_lock(_switch)

    async def save_secret(self, project_id: str, key_name: str, value: str):
        async def _save():
            encrypted_value = encryptor.encrypt(value)
            data, count = await supabase_client.table("secrets").insert({
                "id": str(uuid.uuid4()),
                "project_id": project_id,
                "key_name": key_name,
                "encrypted_value": encrypted_value
            }).execute()
            return data.data
        return await self._retry_on_lock(_save)

    async def get_secrets(self, project_id: str) -> list[dict]:
        async def _get():
            data, count = await supabase_client.table("secrets")\
                .select("key_name")\
                .eq("project_id", project_id)\
                .execute()
            return data.data
        return await self._retry_on_lock(_get)

    async def get_secret_value(self, project_id: str, key_name: str) -> str | None:
        async def _get():
            data, count = await supabase_client.table("secrets")\
                .select("encrypted_value")\
                .eq("project_id", project_id)\
                .eq("key_name", key_name)\
                .limit(1)\
                .execute()
            if data.data:
                return encryptor.decrypt(data.data[0]["encrypted_value"])
            return None
        return await self._retry_on_lock(_get)

    async def add_task(self, project_id: str, description: str) -> dict:
        data, count = await supabase_client.table("tasks").insert({
            "id": str(uuid.uuid4()),
            "project_id": project_id,
            "description": description,
            "status": "pending",
            "created_at": datetime.datetime.now().isoformat()
        }).execute()
        return data.data[0]

    async def list_tasks(self, project_id: str) -> list[dict]:
        today = datetime.date.today().isoformat()
        data, count = await supabase_client.table("tasks")\
            .select("id,description,status,created_at,completed_at")\
            .eq("project_id", project_id)\
            .or_(f"status.eq.pending,created_at.gte.{today}")\
            .order("created_at", desc=True)\
            .execute()
        return data.data

    async def complete_task(self, project_id: str, task_identifier: str) -> dict | None:
        # Try to find by ID first
        data, count = await supabase_client.table("tasks")\
            .select("id")\
            .eq("project_id", project_id)\
            .eq("id", task_identifier)\
            .limit(1)\
            .execute()
        
        task_id = None
        if data.data:
            task_id = data.data[0]["id"]
        else:
            # If not found by ID, try to find by index (assuming list_tasks order)
            tasks = await self.list_tasks(project_id)
            try:
                task_index = int(task_identifier) - 1
                if 0 <= task_index < len(tasks):
                    task_id = tasks[task_index]["id"]
            except ValueError:
                pass # Not a valid ID or number
        
        if task_id:
            data, count = await supabase_client.table("tasks")\
                .update({"status": "completed", "completed_at": datetime.datetime.now().isoformat()})\
                .eq("id", task_id)\
                .execute()
            if data.data:
                return data.data[0]
        return None

project_manager = ProjectManager()
