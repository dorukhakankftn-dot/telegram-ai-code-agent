"""
Araçlar (Tools) modülü - Ajanın yeteneklerini tanımlar.
GitHub API, Web Arama/Kazıma, Dosya İşlemleri, Kod Analizi, API Doğrulama.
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

    def _get_client(self):
        """Aktif GitHub client'ı döndürür. Env var yoksa vault'tan alır."""
        if self.client:
            return self.client
        # Vault'tan GitHub token ara
        try:
            from security import list_secrets, decrypt_secret
            secrets = list_secrets()
            for s in secrets:
                if 'github' in s['name'].lower() or s.get('type') == 'github_token':
                    token = decrypt_secret(s['name'])
                    if token:
                        self.token = token
                        self.client = Github(token)
                        return self.client
        except Exception:
            pass
        return None

    def _check_auth(self) -> str:
        client = self._get_client()
        if not client:
            return "❌ GitHub token bulunamadı. Render'da GITHUB_TOKEN tanımlayın veya Telegram'dan bir GitHub token gönderin."
        return ""

    def list_repos(self, username: str = None) -> str:
        """Kullanıcının repolarını listeler."""
        err = self._check_auth()
        if err:
            return err

        try:
            client = self._get_client()
            if username:
                user = client.get_user(username)
            else:
                user = client.get_user()

            repos = list(user.get_repos(sort="updated", affiliation="owner"))
            result = f"📂 **{user.login}** ({len(repos)} repo):\n\n"
            for i, repo in enumerate(repos[:25], 1):
                visibility = "🔒" if repo.private else "🌐"
                result += f"{i}. {visibility} **{repo.name}**"
                if repo.description:
                    result += f" - {repo.description[:60]}"
                result += f"\n   ⭐{repo.stargazers_count} | 🍴{repo.forks_count} | 📝{repo.language or 'N/A'}\n"
            return result

        except GithubException as e:
            return f"❌ GitHub hatası: {e.data.get('message', str(e))}"

    def create_repo(self, name: str, description: str = "", private: bool = False) -> str:
        """Yeni repo oluşturur."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self._get_client().get_user()
            repo = user.create_repo(
                name=name,
                description=description,
                private=private,
                auto_init=True,
            )
            return f"✅ Repo oluşturuldu!\n📂 **{repo.name}**\n🔗 {repo.html_url}\n{'🔒 Private' if private else '🌐 Public'}"

        except GithubException as e:
            return f"❌ Repo oluşturma hatası: {e.data.get('message', str(e))}"

    def delete_repo(self, repo_name: str) -> str:
        """Repo siler."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self._get_client().get_user()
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
            user = self._get_client().get_user()
            repo = user.get_repo(old_name)
            repo.edit(name=new_name)
            return f"✅ Repo yeniden adlandırıldı: **{old_name}** → **{new_name}**\n🔗 {repo.html_url}"

        except GithubException as e:
            return f"❌ Yeniden adlandırma hatası: {e.data.get('message', str(e))}"

    def set_repo_visibility(self, repo_name: str, private: bool) -> str:
        """Tek bir reponun görünürlüğünü değiştirir."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self._get_client().get_user()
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
            user = self._get_client().get_user()
            repos = list(user.get_repos(affiliation="owner"))
            target = "Private 🔒" if private else "Public 🌐"

            results = []
            success_count = 0
            skip_count = 0
            error_count = 0

            for repo in repos:
                try:
                    if repo.private != private:
                        repo.edit(private=private)
                        results.append(f"  ✅ {repo.name}")
                        success_count += 1
                    else:
                        skip_count += 1
                except GithubException as e:
                    results.append(f"  ❌ {repo.name}: {e.data.get('message', 'hata')}")
                    error_count += 1

            summary = f"📊 **Toplu Görünürlük Değişikliği**\n"
            summary += f"🎯 Hedef: {target}\n"
            summary += f"✅ Değiştirildi: {success_count}\n"
            summary += f"⏭️ Zaten {target}: {skip_count}\n"
            if error_count:
                summary += f"❌ Hata: {error_count}\n"
            summary += f"📦 Toplam: {len(repos)}\n"
            if results:
                summary += "\n" + "\n".join(results[:20])

            return summary

        except GithubException as e:
            return f"❌ Toplu işlem hatası: {e.data.get('message', str(e))}"

    def get_file_content(self, repo_name: str, file_path: str, branch: str = "main") -> str:
        """Repo'daki bir dosyanın içeriğini okur."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self._get_client().get_user()
            repo = user.get_repo(repo_name)
            
            # Önce main dene, yoksa master
            try:
                content = repo.get_contents(file_path, ref=branch)
            except GithubException:
                content = repo.get_contents(file_path, ref="master")

            if isinstance(content, list):
                files = [f"{'📂' if item.type == 'dir' else '📄'} {item.path}" for item in content]
                return f"📂 **{repo_name}/{file_path}**:\n" + "\n".join(files)

            decoded = content.decoded_content.decode()
            if len(decoded) > 3000:
                decoded = decoded[:3000] + "\n\n... [kırpıldı - toplam {len(decoded)} karakter]"
            return f"📄 **{repo_name}/{file_path}**:\n```\n{decoded}\n```"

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
            user = self._get_client().get_user()
            repo = user.get_repo(repo_name)

            try:
                existing = repo.get_contents(file_path, ref=branch)
                repo.update_file(file_path, message, content, existing.sha, branch=branch)
                return f"✅ Dosya güncellendi: **{repo_name}/{file_path}**"
            except GithubException:
                try:
                    repo.create_file(file_path, message, content, branch=branch)
                    return f"✅ Dosya oluşturuldu: **{repo_name}/{file_path}**"
                except GithubException:
                    # master branch dene
                    try:
                        existing = repo.get_contents(file_path, ref="master")
                        repo.update_file(file_path, message, content, existing.sha, branch="master")
                        return f"✅ Dosya güncellendi: **{repo_name}/{file_path}** (master)"
                    except GithubException:
                        repo.create_file(file_path, message, content, branch="master")
                        return f"✅ Dosya oluşturuldu: **{repo_name}/{file_path}** (master)"

        except GithubException as e:
            return f"❌ Dosya işlem hatası: {e.data.get('message', str(e))}"

    def search_repos(self, query: str, limit: int = 10) -> str:
        """GitHub'da repo arar."""
        err = self._check_auth()
        if err:
            return err

        try:
            repos = self._get_client().search_repositories(query, sort="stars")
            result = f"🔍 '{query}' araması:\n\n"
            for i, repo in enumerate(repos[:limit], 1):
                result += f"{i}. **{repo.full_name}** ⭐{repo.stargazers_count}\n"
                if repo.description:
                    result += f"   {repo.description[:100]}\n"
                result += f"   🔗 {repo.html_url}\n\n"
            return result

        except GithubException as e:
            return f"❌ Arama hatası: {e.data.get('message', str(e))}"

    def get_repo_info(self, repo_name: str) -> str:
        """Repo detay bilgilerini döndürür."""
        err = self._check_auth()
        if err:
            return err

        try:
            user = self._get_client().get_user()
            repo = user.get_repo(repo_name)
            
            info = f"📂 **{repo.name}**\n\n"
            info += f"📝 {repo.description or 'Açıklama yok'}\n"
            info += f"🔗 {repo.html_url}\n"
            info += f"{'🔒 Private' if repo.private else '🌐 Public'}\n"
            info += f"📝 Dil: {repo.language or 'N/A'}\n"
            info += f"⭐ Stars: {repo.stargazers_count}\n"
            info += f"🍴 Forks: {repo.forks_count}\n"
            info += f"📊 Size: {repo.size} KB\n"
            info += f"🌿 Default branch: {repo.default_branch}\n"
            
            return info

        except GithubException as e:
            return f"❌ Repo bilgi hatası: {e.data.get('message', str(e))}"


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
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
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
    async def fetch_url(url: str, max_length: int = 4000) -> str:
        """Bir URL'nin içeriğini çeker."""
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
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

                return f"🌐 **{url}**:\n\n{text}"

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
            return f"✅ Dosya yazıldı: **{filename}** ({len(content)} karakter)"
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
            for item in sorted(os.listdir(dirpath)):
                full_path = os.path.join(dirpath, item)
                if os.path.isdir(full_path):
                    items.append(f"📂 {item}/")
                else:
                    size = os.path.getsize(full_path)
                    items.append(f"📄 {item} ({size} bytes)")

            if items:
                return f"📂 **Workspace/{directory}**:\n" + "\n".join(items)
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
            return f"✅ Dosya silindi: **{filename}**"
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
        non_empty = [l for l in lines if l.strip()]
        comments = [l for l in lines if l.strip().startswith('#') or l.strip().startswith('//')]
        
        analysis += f"📊 **Metrikler:**\n"
        analysis += f"  • Toplam satır: {len(lines)}\n"
        analysis += f"  • Kod satırı: {len(non_empty) - len(comments)}\n"
        analysis += f"  • Yorum satırı: {len(comments)}\n"
        analysis += f"  • Boş satır: {len(lines) - len(non_empty)}\n\n"

        if language == "python":
            # Fonksiyonları bul
            functions = re.findall(r'def\s+(\w+)\s*\(([^)]*)\)', code)
            if functions:
                analysis += f"🔧 **Fonksiyonlar ({len(functions)}):**\n"
                for name, params in functions:
                    analysis += f"  • `{name}({params})`\n"
                analysis += "\n"

            # Sınıfları bul
            classes = re.findall(r'class\s+(\w+)\s*(?:\(([^)]*)\))?:', code)
            if classes:
                analysis += f"🏗️ **Sınıflar ({len(classes)}):**\n"
                for name, parent in classes:
                    parent_str = f" ← {parent}" if parent else ""
                    analysis += f"  • `{name}{parent_str}`\n"
                analysis += "\n"

            # Import'ları bul
            imports = re.findall(r'^(?:from\s+\S+\s+)?import\s+.+$', code, re.MULTILINE)
            if imports:
                analysis += f"📦 **Import'lar ({len(imports)}):**\n"
                for imp in imports[:15]:
                    analysis += f"  • `{imp.strip()}`\n"
                analysis += "\n"

            # Güvenlik ve kalite kontrolleri
            issues = []
            suggestions = []

            if re.search(r'except\s*:', code):
                issues.append("⚠️ Bare `except:` kullanımı → spesifik exception belirtin")
            if re.search(r'eval\s*\(', code):
                issues.append("🚨 `eval()` kullanımı → güvenlik riski, alternatif kullanın")
            if re.search(r'exec\s*\(', code):
                issues.append("🚨 `exec()` kullanımı → güvenlik riski")
            if re.search(r'import\s+os.*system', code) or re.search(r'subprocess.*shell\s*=\s*True', code):
                issues.append("🚨 Shell injection riski → shell=False kullanın")
            if re.search(r'password.*=.*["\'][^"\']+["\']', code, re.IGNORECASE):
                issues.append("🚨 Hardcoded password → environment variable kullanın")
            if not re.search(r'(logging|logger)', code) and len(non_empty) > 20:
                suggestions.append("💡 Logging ekleyin")
            if not re.search(r'(try|except)', code) and len(non_empty) > 30:
                suggestions.append("💡 Error handling ekleyin")
            if not re.search(r'""".*?"""|\'\'\'.*?\'\'\'', code, re.DOTALL) and len(functions) > 2:
                suggestions.append("💡 Docstring ekleyin")

            if issues:
                analysis += "🚨 **Sorunlar:**\n"
                for issue in issues:
                    analysis += f"  {issue}\n"
                analysis += "\n"

            if suggestions:
                analysis += "💡 **Öneriler:**\n"
                for s in suggestions:
                    analysis += f"  {s}\n"
                analysis += "\n"

            # Genel değerlendirme
            score = 10
            score -= len(issues) * 2
            score -= max(0, (len(non_empty) - len(comments)) / len(non_empty) * 2 - 1) if non_empty else 0
            score = max(1, min(10, score))
            
            analysis += f"📈 **Kalite Skoru:** {'⭐' * int(score)} ({score:.0f}/10)\n"

        return analysis


# Global tool instances
github_tool = GitHubTool()
web_tool = WebTool()
file_tool = FileTool()
code_tool = CodeAnalysisTool()
