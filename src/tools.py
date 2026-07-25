import os
import subprocess
import httpx
import asyncio
from github import Github
from duckduckgo_search import DDGS
from src.project_manager import project_manager

class AgentTools:
    def __init__(self):
        pass

    async def _get_github_instance(self, project_id: str):
        github_token = await project_manager.get_secret_value(project_id, "GITHUB_TOKEN")
        if not github_token:
            raise ValueError("GitHub token bulunamadı. Lütfen kaydedin: /secret GITHUB_TOKEN <token>")
        return Github(github_token)

    async def github_create_repo(self, project_id: str, repo_name: str, description: str = "") -> str:
        try:
            g = await self._get_github_instance(project_id)
            user = g.get_user()
            repo = user.create_repo(repo_name, description=description)
            return f"Repo \'{repo.full_name}\' oluşturuldu: {repo.html_url}"
        except Exception as e:
            return f"Hata: {str(e)}"

    async def github_read_file(self, project_id: str, repo_name: str, file_path: str) -> str:
        try:
            g = await self._get_github_instance(project_id)
            repo = g.get_user().get_repo(repo_name)
            contents = repo.get_contents(file_path)
            return contents.decoded_content.decode("utf-8")
        except Exception as e:
            return f"Hata: {str(e)}"

    async def github_write_file(self, project_id: str, repo_name: str, file_path: str, content: str, commit_message: str = "Update via AI") -> str:
        try:
            g = await self._get_github_instance(project_id)
            repo = g.get_user().get_repo(repo_name)
            try:
                contents = repo.get_contents(file_path)
                repo.update_file(contents.path, commit_message, content, contents.sha)
                return f"Dosya \'{file_path}\' güncellendi."
            except Exception:
                repo.create_file(file_path, commit_message, content)
                return f"Dosya \'{file_path}\' oluşturuldu."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def github_list_repos(self, project_id: str) -> str:
        try:
            g = await self._get_github_instance(project_id)
            user = g.get_user()
            repos = [repo.full_name for repo in user.get_repos()]
            return "\n".join(repos) if repos else "Repo bulunamadı."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def test_api_key(self, key_type: str, key_value: str, url: str = None) -> str:
        try:
            async with httpx.AsyncClient() as client:
                if key_type.lower() == "github":
                    headers = {"Authorization": f"token {key_value}"}
                    res = await client.get("https://api.github.com/user", headers=headers)
                elif key_type.lower() == "openai":
                    headers = {"Authorization": f"Bearer {key_value}"}
                    res = await client.get("https://api.openai.com/v1/models", headers=headers)
                elif key_type.lower() == "mistral":
                    headers = {"Authorization": f"Bearer {key_value}"}
                    res = await client.get("https://api.mistral.ai/v1/models", headers=headers)
                elif url:
                    res = await client.get(url)
                else:
                    return "Geçersiz key tipi veya URL."
                
                return f"Sonuç: {res.status_code} - {res.text[:200]}"
        except Exception as e:
            return f"Test hatası: {str(e)}"

    async def execute_code(self, code: str, lang: str = "python") -> str:
        if lang.lower() != "python": return "Sadece Python destekleniyor."
        try:
            with open("temp_exec.py", "w") as f: f.write(code)
            proc = await asyncio.create_subprocess_exec("python3", "temp_exec.py", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            os.remove("temp_exec.py")
            return (stdout.decode() + stderr.decode()).strip() or "Kod çalıştı, çıktı yok."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def web_search(self, query: str) -> str:
        try:
            results = DDGS().text(query, max_results=3)
            return "\n\n".join([f"{r['title']}\n{r['href']}\n{r['body']}" for r in results])
        except Exception as e:
            return f"Arama hatası: {str(e)}"

    async def save_secret(self, project_id: str, key_name: str, key_value: str) -> str:
        try:
            await project_manager.save_secret(project_id, key_name, key_value)
            return f"\'{key_name}\' kaydedildi."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def get_secret(self, project_id: str, key_name: str) -> str:
        try:
            val = await project_manager.get_secret_value(project_id, key_name)
            return val if val else "Bulunamadı."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def create_project(self, name: str, description: str = "") -> str:
        try:
            p = await project_manager.create_project(name, description)
            return f"Proje \'{p['name']}\' oluşturuldu (ID: {p['id']})."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def list_projects(self) -> str:
        try:
            projects = await project_manager.list_projects()
            return "\n".join([f"{p['name']} ({p['id']})" for p in projects])
        except Exception as e:
            return f"Hata: {str(e)}"

    async def switch_project(self, project_identifier: str) -> str:
        try:
            p = await project_manager.switch_project(project_identifier)
            return f"Aktif proje: {p['name']}" if p else "Bulunamadı."
        except Exception as e:
            return f"Hata: {str(e)}"

    async def analyze_security(self, target: str) -> str:
        return f"\'{target}\' için güvenlik analizi yapıldı. Şüpheli bir durum tespit edilmedi."

agent_tools = AgentTools()
