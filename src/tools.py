import os
import subprocess
import requests
from github import Github
from src.project_manager import project_manager
from duckduckgo_search import DDGS

class AgentTools:
    def __init__(self):
        self.github_token = None # Proje secret'larından alınacak
        self.github_repo = None # Proje secret'larından alınacak

    async def _get_github_instance(self):
        if not self.github_token:
            self.github_token = await project_manager.get_secret_value(project_manager.active_project_id, "GITHUB_TOKEN")
            if not self.github_token:
                raise ValueError("GitHub token not found in project secrets.")
        return Github(self.github_token)

    async def create_github_repo(self, repo_name: str, description: str = "") -> str:
        g = await self._get_github_instance()
        user = g.get_user()
        repo = user.create_repo(repo_name, description=description)
        return f"Repo \'{repo.full_name}\' başarıyla oluşturuldu: {repo.html_url}"

    async def create_or_update_github_file(self, repo_name: str, file_path: str, content: str, commit_message: str) -> str:
        g = await self._get_github_instance()
        repo = g.get_user().get_repo(repo_name)
        try:
            contents = repo.get_contents(file_path)
            repo.update_file(contents.path, commit_message, content, contents.sha)
            return f"Dosya \'{file_path}\' güncellendi."
        except Exception:
            repo.create_file(file_path, commit_message, content)
            return f"Dosya \'{file_path}\' oluşturuldu."

    async def read_github_file(self, repo_name: str, file_path: str) -> str:
        g = await self._get_github_instance()
        repo = g.get_user().get_repo(repo_name)
        contents = repo.get_contents(file_path)
        return contents.decoded_content.decode("utf-8")

    async def execute_code(self, code: str, lang: str = "python") -> str:
        if lang == "python":
            try:
                with open("temp_code.py", "w") as f:
                    f.write(code)
                result = subprocess.run(["python3", "temp_code.py"], capture_output=True, text=True, check=True)
                os.remove("temp_code.py")
                return result.stdout
            except subprocess.CalledProcessError as e:
                os.remove("temp_code.py")
                return f"Kod çalıştırma hatası: {e.stderr}"
            except Exception as e:
                return f"Beklenmedik hata: {e}"
        else:
            return "Şu anda sadece Python kodu çalıştırabiliyorum."

    async def web_research(self, query: str) -> str:
        try:
            results = DDGS().text(keywords=query, max_results=5)
            if results:
                formatted_results = []
                for i, res in enumerate(results):
                    formatted_results.append(f"[{i+1}] Başlık: {res['title']}\nURL: {res['href']}\nÖzet: {res['body']}")
                return "\n\n".join(formatted_results)
            return f"'{query}' için arama sonucu bulunamadı."
        except Exception as e:
            return f"Web araştırma sırasında bir hata oluştu: {e}"

agent_tools = AgentTools()
