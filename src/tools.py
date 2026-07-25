import os
import subprocess
import requests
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
            raise ValueError("GitHub token not found in project secrets. Please save it using /secret GITHUB_TOKEN <your_token>")
        return Github(github_token)

    async def github_create_repo(self, project_id: str, repo_name: str, description: str = "") -> str:
        try:
            g = await self._get_github_instance(project_id)
            user = g.get_user()
            repo = user.create_repo(repo_name, description=description)
            return f"Repo \'{repo.full_name}\' başarıyla oluşturuldu: {repo.html_url}"
        except Exception as e:
            return f"GitHub repo oluşturulurken hata oluştu: {e}"

    async def github_read_file(self, project_id: str, repo_name: str, file_path: str) -> str:
        try:
            g = await self._get_github_instance(project_id)
            repo = g.get_user().get_repo(repo_name)
            contents = repo.get_contents(file_path)
            return contents.decoded_content.decode("utf-8")
        except Exception as e:
            return f"GitHub dosya okunurken hata oluştu: {e}"

    async def github_write_file(self, project_id: str, repo_name: str, file_path: str, content: str, commit_message: str) -> str:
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
            return f"GitHub dosyasına yazılırken hata oluştu: {e}"

    async def github_list_repos(self, project_id: str) -> str:
        try:
            g = await self._get_github_instance(project_id)
            user = g.get_user()
            repos = user.get_repos()
            repo_list = [repo.full_name for repo in repos]
            return "\n".join(repo_list) if repo_list else "Hiç GitHub reposu bulunamadı."
        except Exception as e:
            return f"GitHub repoları listelenirken hata oluştu: {e}"

    async def test_api_key(self, key_type: str, key_value: str, url: str = None) -> str:
        headers = {"Authorization": f"Bearer {key_value}"}
        test_url = ""

        if key_type.lower() == "github":
            test_url = "https://api.github.com/user"
            headers["Authorization"] = f"token {key_value}"
        elif key_type.lower() == "openai":
            test_url = "https://api.openai.com/v1/models"
        elif key_type.lower() == "mistral":
            test_url = "https://api.mistral.ai/v1/models"
        elif key_type.lower() == "supabase":
            # Supabase key için basit bir health check veya anon key ile public bir tabloya erişim denenebilir.
            # Şimdilik sadece URL'nin erişilebilirliğini kontrol edelim.
            if url:
                test_url = url
            else:
                return "Supabase key testi için bir URL belirtmelisiniz (örn: Supabase projenizin URL'si)."
            headers = {}
        elif url:
            test_url = url
            headers = {}
        else:
            return "Geçersiz anahtar tipi veya test edilecek URL belirtilmedi."

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(test_url, headers=headers, timeout=10.0)
                response.raise_for_status()
                return f"{key_type} anahtarı geçerli görünüyor. HTTP Durum Kodu: {response.status_code}"
        except httpx.HTTPStatusError as e:
            return f"{key_type} anahtarı geçersiz veya yetkisiz. HTTP Hatası: {e.response.status_code} - {e.response.text}"
        except httpx.RequestError as e:
            return f"{key_type} anahtarı testi sırasında ağ hatası oluştu: {e}"
        except Exception as e:
            return f"{key_type} anahtarı testi sırasında beklenmedik bir hata oluştu: {e}"

    async def execute_code(self, code: str, lang: str = "python") -> str:
        if lang.lower() == "python":
            try:
                # Kodu güvenli bir şekilde çalıştırmak için geçici dosya kullan
                temp_file_path = "temp_code_exec.py"
                with open(temp_file_path, "w") as f:
                    f.write(code)
                
                # subprocess ile kodu çalıştır, timeout ekle
                process = await asyncio.create_subprocess_exec(
                    "python3", temp_file_path,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=30)
                
                os.remove(temp_file_path)

                if stderr:
                    return f"Kod çalıştırma hatası:\n{stderr.decode().strip()}"
                return f"Kod çıktısı:\n{stdout.decode().strip()}"
            except asyncio.TimeoutError:
                process.kill()
                process.wait()
                os.remove(temp_file_path)
                return "Kod çalıştırma zaman aşımına uğradı (30 saniye)."
            except subprocess.CalledProcessError as e:
                os.remove(temp_file_path)
                return f"Kod çalıştırma hatası: {e.stderr}"
            except Exception as e:
                return f"Beklenmedik hata: {e}"
        else:
            return "Şu anda sadece Python kodu çalıştırabiliyorum."

    async def web_search(self, query: str) -> str:
        try:
            results = DDGS().text(keywords=query, max_results=5)
            if results:
                formatted_results = []
                for i, res in enumerate(results):
                    formatted_results.append(f"[{i+1}] Başlık: {res["title"]}\nURL: {res["href"]}\nÖzet: {res["body"]}")
                return "\n\n".join(formatted_results)
            return f"\'{query}\' için arama sonucu bulunamadı."
        except Exception as e:
            return f"Web araştırma sırasında bir hata oluştu: {e}"

    async def save_secret(self, project_id: str, key_name: str, key_value: str) -> str:
        try:
            await project_manager.save_secret(project_id, key_name, key_value)
            return f"Secret \'{key_name}\' başarıyla kaydedildi."
        except Exception as e:
            return f"Secret kaydedilirken hata oluştu: {e}"

    async def get_secret(self, project_id: str, key_name: str) -> str:
        try:
            secret_value = await project_manager.get_secret_value(project_id, key_name)
            return secret_value if secret_value else f"Secret \'{key_name}\' bulunamadı."
        except Exception as e:
            return f"Secret okunurken hata oluştu: {e}"

    async def create_project(self, name: str, description: str = "") -> str:
        try:
            project = await project_manager.create_project(name, description)
            return f"Proje \'{project["name"]}\' başarıyla oluşturuldu (ID: {project["id"]})."
        except Exception as e:
            return f"Proje oluşturulurken hata oluştu: {e}"

    async def list_projects(self) -> str:
        try:
            projects = await project_manager.list_projects()
            if not projects:
                return "Henüz bir proje bulunmuyor."
            project_list_text = "Mevcut Projeler:\n"
            for p in projects:
                project_list_text += f"- {p["name"]} (ID: {p["id"]})\n"
            return project_list_text
        except Exception as e:
            return f"Projeler listelenirken hata oluştu: {e}"

    async def switch_project(self, project_identifier: str) -> str:
        try:
            project = await project_manager.switch_project(project_identifier)
            if project:
                return f"Aktif proje \'{project["name"]}\' olarak değiştirildi."
            return f"\'{project_identifier}\' adında veya ID'sinde bir proje bulunamadı."
        except Exception as e:
            return f"Proje değiştirilirken hata oluştu: {e}"

    async def analyze_security(self, target: str) -> str:
        # Bu fonksiyon güvenlik analizi için bir placeholder'dır.
        # Gerçek bir implementasyon, statik kod analizi, zafiyet taraması vb. içerebilir.
        return f"\'{target}\' için güvenlik analizi yapıldı. (Bu özellik henüz tam olarak implement edilmedi.)"

agent_tools = AgentTools()
