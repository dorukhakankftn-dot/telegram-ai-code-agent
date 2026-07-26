import os
import subprocess
import httpx
import asyncio
import re
import hashlib
from github import Github
from duckduckgo_search import DDGS
from src.project_manager import project_manager

class AgentTools:
    def __init__(self):
        self.allowed_modules = [
            'json', 're', 'math', 'datetime', 'collections', 
            'itertools', 'functools', 'string', 'random', 'hashlib',
            'base64', 'typing', 'uuid', 'time', 'copy', 'pprint'
        ]
        self.max_output_length = 5000
        self.max_code_exec_time = 30

    async def _get_github_instance(self, project_id: str):
        github_token = await project_manager.get_secret_value(project_id, "GITHUB_TOKEN")
        if not github_token:
            raise ValueError(
                "❌ GitHub token bulunamadı!\n\n"
                "Çözüm: Önce bir proje oluştur, sonra:\n"
                "/secret GITHUB_TOKEN <token>\n\n"
                "Token'ı GitHub'dan al: Settings > Developer settings > Personal access tokens"
            )
        return Github(github_token)

    async def github_create_repo(self, project_id: str, repo_name: str, description: str = "") -> str:
        try:
            g = await self._get_github_instance(project_id)
            user = g.get_user()
            repo = user.create_repo(repo_name, description=description)
            return f"✅ Repo oluşturuldu: {repo.html_url}"
        except Exception as e:
            error = str(e)
            if "Bad credentials" in error:
                return "❌ GitHub token geçersiz veya süresi dolmuş. Yeni token al."
            return f"❌ Hata: {error}"

    async def github_read_file(self, project_id: str, repo_name: str, file_path: str) -> str:
        try:
            g = await self._get_github_instance(project_id)
            repo = g.get_user().get_repo(repo_name)
            contents = repo.get_contents(file_path)
            return contents.decoded_content.decode("utf-8")
        except Exception as e:
            error = str(e)
            if "Not Found" in error:
                return f"❌ Repo '{repo_name}' veya dosya '{file_path}' bulunamadı."
            return f"❌ Hata: {error}"

    async def github_write_file(self, project_id: str, repo_name: str, file_path: str, content: str, commit_message: str = "Update via AI") -> str:
        try:
            g = await self._get_github_instance(project_id)
            repo = g.get_user().get_repo(repo_name)
            try:
                contents = repo.get_contents(file_path)
                repo.update_file(contents.path, commit_message, content, contents.sha)
                return f"✅ '{file_path}' güncellendi"
            except Exception:
                repo.create_file(file_path, commit_message, content)
                return f"✅ '{file_path}' oluşturuldu"
        except Exception as e:
            error = str(e)
            if "Bad credentials" in error:
                return "❌ GitHub token geçersiz"
            return f"❌ Hata: {error}"

    async def github_list_repos(self, project_id: str) -> str:
        try:
            g = await self._get_github_instance(project_id)
            user = g.get_user()
            repos = [repo.full_name for repo in user.get_repos()]
            if not repos:
                return "📭 Henüz repo yok"
            return "📦 Repolarınız:\n" + "\n".join(repos)
        except Exception as e:
            error = str(e)
            if "Bad credentials" in error:
                return "❌ GitHub token geçersiz veya süresi dolmuş"
            return f"❌ Hata: {error}"

    async def github_push_code(self, project_id: str, repo_name: str, file_path: str, code: str, commit_message: str = "Code pushed via AI Agent") -> str:
        """Kodu repoya push eder."""
        try:
            return await self.github_write_file(project_id, repo_name, file_path, code, commit_message)
        except Exception as e:
            error = str(e)
            if "token" in error.lower() or "credential" in error.lower():
                return "❌ GitHub token sorunu. Token'ı kontrol et."
            return f"❌ Push hatası: {error}"

    async def test_api_key(self, key_type: str, key_value: str, url: str = None) -> str:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                if key_type.lower() == "github":
                    headers = {"Authorization": f"token {key_value}"}
                    res = await client.get("https://api.github.com/user", headers=headers)
                    if res.status_code == 200:
                        user_data = res.json()
                        return f"✅ GitHub token geçerli! Kullanıcı: {user_data.get('login', 'N/A')}"
                    return f"❌ Geçersiz token: {res.status_code}"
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
                
                if res.status_code == 200:
                    return f"✅ {key_type.upper()} API anahtarı geçerli!"
                return f"❌ API anahtarı geçersiz (HTTP {res.status_code})"
        except httpx.TimeoutException:
            return "⏱️ İstek zaman aşımına uğradı."
        except Exception as e:
            return f"Test hatası: {str(e)}"

    async def execute_code(self, code: str, lang: str = "python") -> str:
        """Güvenli Python kod çalıştırma."""
        if lang.lower() != "python":
            return "Sadece Python destekleniyor."
        
        # Güvenlik kontrolleri
        dangerous_patterns = [
            (r'import\s+os', "os modülü yasak"),
            (r'from\s+os', "os modülü yasak"),
            (r'import\s+subprocess', "subprocess yasak"),
            (r'from\s+subprocess', "subprocess yasak"),
            (r'import\s+sys', "sys modülü yasak"),
            (r'__import__', "__import__ yasak"),
            (r'eval\s*\(', "eval() yasak"),
            (r'exec\s*\(', "exec() yasak"),
            (r'open\s*\(', "dosya işlemleri yasak"),
            (r'\.send', "metaclass/signal yasak"),
            (r'ctypes', "ctypes yasak"),
            (r'socket\.', "socket yasak"),
            (r'requests\.', "requests yasak"),
            (r'urllib', "urllib yasak"),
            (r'http\.client', "http istemci yasak"),
            (r'pickle\.load', "pickle yasak"),
            (r'marshal\.load', "marshal yasak"),
            (r'shutil\.rmtree', "dosya silme yasak"),
            (r'os\.remove', "dosya silme yasak"),
            (r'os\.rmdir', "dizin silme yasak"),
        ]
        
        for pattern, reason in dangerous_patterns:
            if re.search(pattern, code, re.IGNORECASE):
                return f"⚠️ Güvenlik: {reason}"
        
        try:
            with open("temp_exec.py", "w") as f: 
                f.write(code)
            
            proc = await asyncio.create_subprocess_exec(
                "python3", "temp_exec.py", 
                stdout=asyncio.subprocess.PIPE, 
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=self.max_code_exec_time)
            os.remove("temp_exec.py")
            
            output = (stdout.decode() + stderr.decode()).strip()
            
            # Çıktıyı sınırla
            if len(output) > self.max_output_length:
                output = output[:self.max_output_length] + f"\n... ({len(output) - self.max_output_length} karakter kesildi)"
            
            return output if output else "✅ Kod çalıştı, çıktı yok."
        except asyncio.TimeoutError:
            return f"⏱️ Kod {self.max_code_exec_time} saniye içinde tamamlanmadı."
        except Exception as e:
            # Hata durumunda dosyayı temizle
            try:
                os.remove("temp_exec.py")
            except:
                pass
            return f"❌ Hata: {str(e)}"

    async def web_search(self, query: str, max_results: int = 5) -> str:
        """Gelişmiş web araması - sonuçları özetler."""
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
            
            if not results:
                return f"'{query}' için sonuç bulunamadı."
            
            summary = f"🔍 '{query}' hakkında {len(results)} sonuç bulundu:\n\n"
            
            for i, r in enumerate(results, 1):
                title = r.get('title', 'Başlık yok')
                href = r.get('href', '')
                body = r.get('body', '')[:300]  # İlk 300 karakter
                
                summary += f"{i}. {title}\n"
                summary += f"   📎 {href}\n"
                summary += f"   📝 {body}...\n\n"
            
            summary += f"\n💡 Daha fazla bilgi için URL'leri ziyaret edebilirsiniz."
            return summary
        except Exception as e:
            return f"🔍 Arama hatası: {str(e)}\n\nAlternatif olarak şu konularda yardımcı olabilirim:\n- Kod yazma\n- GitHub yönetimi\n- API test\n- Güvenlik analizi"

    async def analyze_security(self, target: str) -> str:
        """Gelişmiş güvenlik analizi."""
        issues = []
        warnings = []
        
        # URL mi kontrol et
        if target.startswith(('http://', 'https://')):
            # URL analizi
            try:
                parsed = httpx.URL(target)
                domain = parsed.host
                
                # HTTP kontrolü
                if target.startswith('http://'):
                    warnings.append("⚠️ Bu site HTTP kullanıyor, veriler şifrelenmemiş!")
                
                # Domain analizi
                suspicious_tlds = ['.tk', '.ml', '.ga', '.cf', '.gq']
                if any(domain.endswith(tld) for tld in suspicious_tlds):
                    warnings.append(f"⚠️ Şüpheli domain uzantısı: {domain}")
                
                # IP olarak direkt erişim
                ip_pattern = r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}'
                if re.match(ip_pattern, domain or ''):
                    warnings.append("⚠️ Doğrudan IP adresi kullanılıyor, bu bir phishing işareti olabilir.")
                
            except Exception as e:
                issues.append(f"❌ URL parse hatası: {str(e)}")
        
        # API Key mi kontrol et
        secret_patterns = [
            (r'ghp_[0-9a-zA-Z]{36}', "GitHub Personal Access Token"),
            (r'sk-[a-zA-Z0-9]{32,}', "OpenAI/Mistral API Key"),
            (r'AIza[0-9A-Za-z-_]{35}', "Google API Key"),
            (r'[a-zA-Z0-9]{32,}_[a-zA-Z0-9]{16,}', "AWS Access Key"),
            (r'AKIA[0-9A-Z]{16}', "AWS Access Key ID"),
        ]
        
        for pattern, key_type in secret_patterns:
            if re.search(pattern, target):
                issues.append(f"🔐 {key_type} tespit edildi! Bu hassas veriyi paylaşmayın.")
                break
        
        # Sonuç
        if issues or warnings:
            result = "🛡️ **Güvenlik Analizi Sonucu**\n\n"
            for issue in issues:
                result += issue + "\n"
            for warning in warnings:
                result += warning + "\n"
            result += "\n💡 Hassas verileri paylaşmadan önce /secret komutu ile güvenli şekilde saklayın."
            return result
        
        return f"✅ '{target}' için ciddi bir güvenlik sorunu tespit edilmedi.\n\nNot: Bu otomatik bir analizdir. Her zaman dikkatli olun."

    async def verify_code_features(self, code: str) -> str:
        """Koddaki özellikleri doğrular - hallucination önlemek için."""
        features_found = []
        features_missing = []
        
        code_lower = code.lower()
        
        # Yaygın özellik kontrolü
        feature_checks = {
            'RSI': r'\brsi\b',
            'MACD': r'\bmacd\b',
            'SMA/Moving Average': r'(sma|moving.average|ema|ma\()',
            'Stop Loss': r'(stop.loss|sl|stoploss)',
            'Take Profit': r'(take.profit|tp|takeprofit)',
            'Volume': r'\bvolume\b',
            'Bollinger Bands': r'(bollinger|bb)',
            'API Key .env': r'(os\.getenv|\.env|load_dotenv)',
            'Error Handling': r'(try:|except:|catch)',
            'Logging': r'(logger|logging|print)',
            'Risk Management': r'(risk|max_position|position_size)',
            'Test': r'(test|assert)',
        }
        
        for feature_name, pattern in feature_checks.items():
            if re.search(pattern, code_lower):
                features_found.append(feature_name)
            else:
                features_missing.append(feature_name)
        
        result = "🔍 **KOD ANALİZİ**\n\n"
        result += f"✅ **BULUNAN ÖZELLİKLER ({len(features_found)}):**\n"
        for f in features_found:
            result += f"   • {f}\n"
        
        result += f"\n❌ **EKSİK ÖZELLİKLER ({len(features_missing)}):**\n"
        for f in features_missing:
            result += f"   • {f}\n"
        
        result += f"\n📊 Toplam: {len(features_found)}/{len(feature_checks)} özellik mevcut"
        
        return result
    
    async def verify_dependencies(self, code: str) -> str:
        """Koddaki import'ları ve bağımlılıkları kontrol eder."""
        imports = re.findall(r'^(?:from|import)\s+(\w+)', code, re.MULTILINE)
        
        if not imports:
            return "ℹ️ Hiç import bulunamadı."
        
        result = f"📦 **BULUNAN IMPORTS ({len(imports)}):**\n"
        for imp in sorted(set(imports)):
            result += f"   • {imp}\n"
        
        return result
        
        # URL mi kontrol et
        if target.startswith(('http://', 'https://')):
            # URL analizi
            try:
                parsed = httpx.URL(target)
                domain = parsed.host
                
                # HTTP kontrolü
                if target.startswith('http://'):
                    warnings.append("⚠️ Bu site HTTP kullanıyor, veriler şifrelenmemiş!")
                
                # Domain analizi
                suspicious_tlds = ['.tk', '.ml', '.ga', '.cf', '.gq']
                if any(domain.endswith(tld) for tld in suspicious_tlds):
                    warnings.append(f"⚠️ Şüpheli domain uzantısı: {domain}")
                
                # IP olarak direkt erişim
                ip_pattern = r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}'
                if re.match(ip_pattern, domain or ''):
                    warnings.append("⚠️ Doğrudan IP adresi kullanılıyor, bu bir phishing işareti olabilir.")
                
            except Exception as e:
                issues.append(f"❌ URL parse hatası: {str(e)}")
        
        # API Key mi kontrol et
        secret_patterns = [
            (r'ghp_[0-9a-zA-Z]{36}', "GitHub Personal Access Token"),
            (r'sk-[a-zA-Z0-9]{32,}', "OpenAI/Mistral API Key"),
            (r'AIza[0-9A-Za-z-_]{35}', "Google API Key"),
            (r'[a-zA-Z0-9]{32,}_[a-zA-Z0-9]{16,}', "AWS Access Key"),
            (r'AKIA[0-9A-Z]{16}', "AWS Access Key ID"),
        ]
        
        for pattern, key_type in secret_patterns:
            if re.search(pattern, target):
                issues.append(f"🔐 {key_type} tespit edildi! Bu hassas veriyi paylaşmayın.")
                break
        
        # Sonuç
        if issues or warnings:
            result = "🛡️ **Güvenlik Analizi Sonucu**\n\n"
            for issue in issues:
                result += issue + "\n"
            for warning in warnings:
                result += warning + "\n"
            result += "\n💡 Hassas verileri paylaşmadan önce /secret komutu ile güvenli şekilde saklayın."
            return result
        
        return f"✅ '{target}' için ciddi bir güvenlik sorunu tespit edilmedi.\n\nNot: Bu otomatik bir analizdir. Her zaman dikkatli olun."

    async def save_secret(self, project_id: str, key_name: str, key_value: str) -> str:
        try:
            await project_manager.save_secret(project_id, key_name, key_value)
            return f"🔐 '{key_name}' kaydedildi."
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
            return f"📁 Proje '{p['name']}' oluşturuldu (ID: {p['id']})."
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
            return f"📁 Aktif proje: {p['name']}" if p else "Bulunamadı."
        except Exception as e:
            return f"Hata: {str(e)}"

agent_tools = AgentTools()
