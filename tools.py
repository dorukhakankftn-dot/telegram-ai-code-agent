"""
Araçlar (Tools) modülü - Ajanın yeteneklerini tanımlar.
GitHub API, Web Arama/Kazıma, Dosya İşlemleri, Kod Analizi.
"""
import os
import re
import logging
import httpx
from typing import Optional, Dict, List
from github import Github, GithubException
from config import GITHUB_TOKEN

logger = logging.getLogger(__name__)


# ==================== GITHUB ARAÇLARI ====================

class GitHubTool:
    """GitHub API işlemleri - PyGithub kullanarak."""

    def __init__(self):
        self.token = GITHUB_TOKEN
        self.client = Github(self.token) if self.token else None

    def _check_auth(self) -> str:
        if not self.client:
            return "❌ GitHub token tanımlı değil. GITHUB_TOKEN ortam değişkenini ayarlayın."
        return ""

    def list_repos(self, username: str = None) -> str:
        """Kullanıcının repolarını listeler."""
        err = self._check_auth()
        if err:
            return err

        try:
            if username:
                user = self.client.get_user(username)
            else:
                user = self.client.get_user()

            repos = user.get_repos(sort="updated")
            result = f"📂 **{user.login}** kullanıcısının repoları:\n\n"
            for i, repo in enumerate(repos[:20], 1):
                visibility = "🔒 Private" if repo.private else "🌐 Public"
                result += f"{i}. **{repo.name}** ({visibility})\n"
                result += f"   ⭐ {repo.stargazers_count} | 🍴 {repo.forks_count}\n"
                if repo.description:
                    result += f"   📝 {repo.description[:80]}\n"
                result += "\n"
            return result

        except GithubException as e:
            return f"❌ GitHub hatası: {e.data.get('message', str(e))}"

    def create_repo(self, name: str, description: str = "", private: bool = False) -> str:
        """Yeni repo oluşturur."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repo = user.create_repo(
                name=name,
                description=description,
                private=private,
                auto_init=True,
            )
            return f"✅ Repo başarıyla oluşturuldu!\n\n📂 **{repo.name}**\n🔗 {repo.html_url}\n{'🔒 Private' if private else '🌐 Public'}"

        except GithubException as e:
            return f"❌ Repo oluşturma hatası: {e.data.get('message', str(e))}"

    def delete_repo(self, repo_name: str) -> str:
        """Repo siler."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repo = user.get_repo(repo_name)
            repo.delete()
            return f"✅ **{repo_name}** reposu silindi."

        except GithubException as e:
            return f"❌ Repo silme hatası: {e.data.get('message', str(e))}"

    def rename_repo(self, old_name: str, new_name: str) -> str:
        """Repo adını değiştirir."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repo = user.get_repo(old_name)
            repo.edit(name=new_name)
            return f"✅ Repo adı değiştirildi: **{old_name}** → **{new_name}**\n🔗 {repo.html_url}"

        except GithubException as e:
            return f"❌ Repo yeniden adlandırma hatası: {e.data.get('message', str(e))}"

    def set_repo_visibility(self, repo_name: str, private: bool) -> str:
        """Tek bir reponun görünürlüğünü değiştirir."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repo = user.get_repo(repo_name)
            repo.edit(private=private)
            visibility = "Private 🔒" if private else "Public 🌐"
            return f"✅ **{repo_name}** → {visibility}"

        except GithubException as e:
            return f"❌ Görünürlük değiştirme hatası: {e.data.get('message', str(e))}"

    def set_all_repos_visibility(self, private: bool) -> str:
        """Tüm repoların görünürlüğünü değiştirir."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repos = list(user.get_repos(affiliation="owner"))
            target = "Private 🔒" if private else "Public 🌐"

            results = []
            success_count = 0
            error_count = 0

            for repo in repos:
                try:
                    if repo.private != private:
                        repo.edit(private=private)
                        results.append(f"✅ {repo.name} → {target}")
                        success_count += 1
                    else:
                        results.append(f"⏭️ {repo.name} (zaten {target})")
                except GithubException as e:
                    results.append(f"❌ {repo.name}: {e.data.get('message', 'hata')}")
                    error_count += 1

            summary = f"📊 **Toplu Görünürlük Değişikliği Tamamlandı**\n"
            summary += f"Hedef: {target}\n"
            summary += f"✅ Başarılı: {success_count} | ❌ Hata: {error_count} | Toplam: {len(repos)}\n\n"
            summary += "\n".join(results[:30])  # İlk 30'u göster

            return summary

        except GithubException as e:
            return f"❌ Toplu işlem hatası: {e.data.get('message', str(e))}"

    def get_file_content(self, repo_name: str, file_path: str, branch: str = "main") -> str:
        """Repo'daki bir dosyanın içeriğini okur."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repo = user.get_repo(repo_name)
            content = repo.get_contents(file_path, ref=branch)

            if isinstance(content, list):
                files = [f"📄 {item.path}" for item in content]
                return f"📂 {file_path} dizini:\n" + "\n".join(files)

            return f"📄 **{file_path}**:\n```\n{content.decoded_content.decode()}\n```"

        except GithubException as e:
            return f"❌ Dosya okuma hatası: {e.data.get('message', str(e))}"

    def create_or_update_file(
        self, repo_name: str, file_path: str, content: str, message: str, branch: str = "main"
    ) -> str:
        """Repo'da dosya oluşturur veya günceller."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self.client.get_user()
            repo = user.get_repo(repo_name)

            try:
                existing = repo.get_contents(file_path, ref=branch)
                repo.update_file(
                    file_path, message, content, existing.sha, branch=branch
                )
                return f"✅ Dosya güncellendi: {file_path}"
            except GithubException:
                repo.create_file(file_path, message, content, branch=branch)
                return f"✅ Dosya oluşturuldu: {file_path}"

        except GithubException as e:
            return f"❌ Dosya işlem hatası: {e.data.get('message', str(e))}"

    def search_repos(self, query: str, limit: int = 10) -> str:
        """GitHub'da repo arar."""
        err = self._check_auth()
        if err:
            return err

        try:
            repos = self.client.search_repositories(query, sort="stars")
            result = f"🔍 '{query}' araması sonuçları:\n\n"
            for i, repo in enumerate(repos[:limit], 1):
                result += f"{i}. **{repo.full_name}** ⭐ {repo.stargazers_count}\n"
                if repo.description:
                    result += f"   {repo.description[:100]}\n"
                result += f"   🔗 {repo.html_url}\n\n"
            return result

        except GithubException as e:
            return f"❌ Arama hatası: {e.data.get('message', str(e))}"


# ==================== WEB ARAMA / KAZIMA ====================

class WebTool:
    """Web arama ve kazıma araçları."""

    @staticmethod
    async def search(query: str, num_results: int = 5) -> str:
        """DuckDuckGo üzerinden web araması yapar."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    "https://html.duckduckgo.com/html/",
                    params={"q": query},
                    headers={"User-Agent": "Mozilla/5.0 (compatible; TelegramBot/1.0)"},
                )

                if response.status_code != 200:
                    return f"❌ Arama hatası (HTTP {response.status_code})"

                text = response.text
                results = []
                links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>([^<]+)', text)
                snippets = re.findall(r'class="result__snippet"[^>]*>([^<]+)', text)

                for i, (link, title) in enumerate(links[:num_results]):
                    snippet = snippets[i] if i < len(snippets) else ""
                    results.append(f"{i+1}. **{title.strip()}**\n   🔗 {link}\n   {snippet.strip()}\n")

                if results:
                    return f"🔍 '{query}' araması:\n\n" + "\n".join(results)
                else:
                    return f"🔍 '{query}' için sonuç bulunamadı."

        except Exception as e:
            return f"❌ Web arama hatası: {str(e)}"

    @staticmethod
    async def fetch_url(url: str, max_length: int = 3000) -> str:
        """Bir URL'nin içeriğini çeker."""
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; TelegramBot/1.0)"},
                )

                if response.status_code != 200:
                    return f"❌ Sayfa yüklenemedi (HTTP {response.status_code})"

                text = response.text
                text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL)
                text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
                text = re.sub(r'<[^>]+>', ' ', text)
                text = re.sub(r'\s+', ' ', text).strip()

                if len(text) > max_length:
                    text = text[:max_length] + "\n\n... [kırpıldı]"

                return f"🌐 **{url}** içeriği:\n\n{text}"

        except Exception as e:
            return f"❌ URL çekme hatası: {str(e)}"


# ==================== DOSYA İŞLEMLERİ ====================

class FileTool:
    """Dosya okuma/yazma işlemleri."""

    WORKSPACE = "data/workspace"

    def __init__(self):
        os.makedirs(self.WORKSPACE, exist_ok=True)

    def write_file(self, filename: str, content: str) -> str:
        """Dosya yazar."""
        try:
            filepath = os.path.join(self.WORKSPACE, filename)
            dir_path = os.path.dirname(filepath)
            if dir_path:
                os.makedirs(dir_path, exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            return f"✅ Dosya yazıldı: {filename} ({len(content)} karakter)"
        except Exception as e:
            return f"❌ Dosya yazma hatası: {str(e)}"

    def read_file(self, filename: str) -> str:
        """Dosya okur."""
        try:
            filepath = os.path.join(self.WORKSPACE, filename)
            if not os.path.exists(filepath):
                return f"❌ Dosya bulunamadı: {filename}"
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            return f"📄 **{filename}**:\n```\n{content}\n```"
        except Exception as e:
            return f"❌ Dosya okuma hatası: {str(e)}"

    def list_files(self, directory: str = "") -> str:
        """Dizindeki dosyaları listeler."""
        try:
            dirpath = os.path.join(self.WORKSPACE, directory)
            if not os.path.exists(dirpath):
                return f"❌ Dizin bulunamadı: {directory}"

            items = []
            for item in os.listdir(dirpath):
                full_path = os.path.join(dirpath, item)
                if os.path.isdir(full_path):
                    items.append(f"📂 {item}/")
                else:
                    size = os.path.getsize(full_path)
                    items.append(f"📄 {item} ({size} bytes)")

            if items:
                return f"📂 Workspace/{directory}:\n" + "\n".join(items)
            else:
                return "📂 Dizin boş."
        except Exception as e:
            return f"❌ Listeleme hatası: {str(e)}"

    def delete_file(self, filename: str) -> str:
        """Dosya siler."""
        try:
            filepath = os.path.join(self.WORKSPACE, filename)
            if not os.path.exists(filepath):
                return f"❌ Dosya bulunamadı: {filename}"
            os.remove(filepath)
            return f"✅ Dosya silindi: {filename}"
        except Exception as e:
            return f"❌ Dosya silme hatası: {str(e)}"


# ==================== KOD ANALİZİ ====================

class CodeAnalysisTool:
    """Adım adım kod analizi aracı."""

    @staticmethod
    def analyze_code(code: str, language: str = "python") -> str:
        """Kodu analiz eder ve yapısal bilgi döndürür."""
        analysis = f"🔍 **Kod Analizi** ({language}):\n\n"

        lines = code.split("\n")
        analysis += f"📊 **Genel Bilgiler:**\n"
        analysis += f"  • Toplam satır: {len(lines)}\n"
        analysis += f"  • Boş satır: {sum(1 for l in lines if not l.strip())}\n"
        analysis += f"  • Yorum satırı: {sum(1 for l in lines if l.strip().startswith('#'))}\n\n"

        if language == "python":
            functions = re.findall(r'def\s+(\w+)\s*\(([^)]*)\)', code)
            if functions:
                analysis += f"🔧 **Fonksiyonlar ({len(functions)}):**\n"
                for name, params in functions:
                    analysis += f"  • {name}({params})\n"
                analysis += "\n"

            classes = re.findall(r'class\s+(\w+)\s*(?:\(([^)]*)\))?:', code)
            if classes:
                analysis += f"🏗️ **Sınıflar ({len(classes)}):**\n"
                for name, parent in classes:
                    parent_str = f" (← {parent})" if parent else ""
                    analysis += f"  • {name}{parent_str}\n"
                analysis += "\n"

            imports = re.findall(r'^(?:from\s+\S+\s+)?import\s+.+$', code, re.MULTILINE)
            if imports:
                analysis += f"📦 **Import'lar ({len(imports)}):**\n"
                for imp in imports[:10]:
                    analysis += f"  • {imp.strip()}\n"
                analysis += "\n"

            issues = []
            if re.search(r'except\s*:', code):
                issues.append("⚠️ Bare except kullanımı (spesifik exception belirtin)")
            if re.search(r'eval\s*\(', code):
                issues.append("🚨 eval() kullanımı (güvenlik riski)")
            if re.search(r'exec\s*\(', code):
                issues.append("🚨 exec() kullanımı (güvenlik riski)")

            if issues:
                analysis += "⚠️ **Potansiyel Sorunlar:**\n"
                for issue in issues:
                    analysis += f"  {issue}\n"

        return analysis


# Global tool instances
github_tool = GitHubTool()
web_tool = WebTool()
file_tool = FileTool()
code_tool = CodeAnalysisTool()
