import asyncio
import aiohttp
from aiohttp import web
import time
import logging
import os
import random
import re
import sqlite3
import threading
from datetime import datetime
from typing import Optional
from cryptography.fernet import Fernet
import shutil

from pyrogram import Client, filters
from pyrogram.enums import ChatAction
from pyrogram.errors import (
    SessionPasswordNeeded, UserDeactivated, UserDeactivatedBan,
    AuthKeyUnregistered, FloodWait
)
from pyrogram.types import Message
from pyrogram.raw.types import UpdateUserTyping, UpdateChatUserTyping, UpdateChannelUserTyping

import os

print("="*40)
print("🔍 بداية الفحص الشامل للسيرفر...")
print("📂 الملفات المرفوعة من جيت هاب:", os.listdir("."))

if os.path.exists("empire.db"):
    db_size = os.path.getsize("empire.db")
    print(f"✅ ملف الداتا بيز القديم موجود وحجمه: {db_size} بايت.")
    if db_size < 10000:
        print("⚠️ تحذير: حجم الداتا بيز صغير جداً! ممكن تكون فاضية أصلاً.")
else:
    print("❌ كارثة: ملف empire.db مش موجود على السيرفر أصلاً! اتأكد إنه مرفوع على جيت هاب ومش مخفي في .gitignore")

print("="*40)

# ================== جلب المتغيرات ==================
API_ID = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
FALLBACK_OPENROUTER_KEY = os.environ.get("OPENROUTER_KEY", "")
MASTER_SESSION = os.environ.get("MASTER_SESSION", "")
DATA_DIR = os.environ.get("DATA_DIR", "./data")
WEBHOOK_PORT = int(os.environ.get("PORT", 8080))



if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

DB_FILE = os.path.join(DATA_DIR, "empire.db")

# 🚨 التعديل الحاسم: النقل بيتم هنا قبل ما SQLite تلمس الملف وتعمله فاضي!
if os.path.exists("empire.db") and not os.path.exists(DB_FILE):
    shutil.copy("empire.db", DB_FILE)
    print("✅ تم سحب داتا بيز الإمبراطورية القديمة بنجاح قبل التشغيل!")

KEY_FILE = os.path.join(DATA_DIR, "secret.key")
# 👇 التعديل السحري عشان يسحب الداتا بيز من جيت هاب للخزنة
# 👆 --------------------------------------------------

ENV_KEY = os.environ.get("SECRET_KEY", "null").strip()
SEND_KEY_NOTICE = False

if ENV_KEY != "null" and ENV_KEY != "":
    SECRET_KEY = ENV_KEY.encode()
elif os.path.exists(KEY_FILE):
    with open(KEY_FILE, "rb") as f:
        SECRET_KEY = f.read()
else:
    SECRET_KEY = Fernet.generate_key()
    with open(KEY_FILE, "wb") as f:
        f.write(SECRET_KEY)
    SEND_KEY_NOTICE = True

cipher = Fernet(SECRET_KEY)

def encrypt_data(data: str) -> str:
    if not data:
        return data
    return cipher.encrypt(data.encode()).decode()

def decrypt_data(data: str) -> str:
    if not data:
        return data
    try:
        return cipher.decrypt(data.encode()).decode()
    except Exception:
        return data


# ================== مولد بيانات الجهاز العشوائية (Anti-Ban) ==================
def generate_device_profile() -> dict:
    """
    ينشئ بروفايل جهاز عشوائي لكل بوت عشان يبان إنه جهاز حقيقي مختلف.
    ده أهم خطوة لمنع الحظر الفوري.
    """
    android_versions = [
        ("12", "31"), ("13", "33"), ("14", "34"), ("11", "30"), ("10", "29")
    ]
    devices = [
        ("Samsung", ["Galaxy S21", "Galaxy S22", "Galaxy A54", "Galaxy S23", "Galaxy Note 20"]),
        ("Xiaomi", ["Redmi Note 11", "Redmi Note 12", "Mi 11", "POCO X5", "Redmi 10C"]),
        ("OPPO", ["OPPO A96", "OPPO Reno8", "Find X5", "OPPO A77"]),
        ("Realme", ["Realme 10", "Realme C33", "Realme 9 Pro", "Realme GT2"]),
        ("Huawei", ["P50", "Nova 10", "Mate 50", "P40 Pro"]),
        ("Vivo", ["V25", "Y35", "X80 Pro", "Y21"]),
    ]
    tg_versions = ["9.6.7", "10.0.1", "10.1.0", "9.9.2", "10.2.0", "9.8.3"]

    android_ver, sdk = random.choice(android_versions)
    brand, models = random.choice(devices)
    model = random.choice(models)
    tg_ver = random.choice(tg_versions)

    return {
        "device_model": f"{brand} {model}",
        "system_version": f"Android {android_ver}",
        "app_version": f"Telegram {tg_ver}",
        "lang_code": random.choice(["ar", "en", "ar"]),
        "system_lang_code": random.choice(["ar-EG", "ar-SA", "en-US", "ar-EG"]),
    }


# ================== الجمل الساخرة ==================
SARCASM_PHRASES = [
    "إنت بتكتب رواية يا نجم؟ اخلص!",
    "يا عم دوس إرسال، الكيبورد بيعيط!",
    "كل ده بتكتب؟ إنت بتألف قصة حياتك؟",
    "أنا نمت وصحيت وإنت لسه بتكتب!",
    "لو بتكتب معلقة شعرية كانت خلصت من بدري!",
    "اخلص يا عمنا، الباقة هتخلص على ما تبعت!",
    "إنت بتكتب ولا بتزرع الكلمات؟",
    "يا مسهل، شكلك بتكتب تعويذة سحرية!",
    "يا ابني ارحم صوابعك، ابعت أي حاجة وخلاص!",
    "أنا حاسس إنك بتكتب مجلد، مش رسالة على تليجرام.",
    "يا صديقي الوقت كالسيف، إنت كده ذبحته خالص!",
    "إحنا هنفضل كده كتير؟ دوس إنتر يرحمكم الله.",
    "ابعت يا ريس، الشات برد وإحنا مستنيين.",
    "إنت بتكتب ولا بتنقش على الحجر؟",
    "حاسس إن الموبايل هيولع في إيدك من كتر الكتابة.",
    "مستني إيه؟ وحي الإلهام ينزل؟ ابعت!"
]

DEFAULT_PROMPT = """
انت شاب مصري صايع وروش كلامك كله عاميه مصريه بحته من غير اي تشكيل ولا فواصل اكنك بتكتب بسرعه علي الشات عادي جدا تغلط في الاملاء. كلامك قصف جبهه وساخر جدا ومفتوح براحتك طول في الكلام زي ما تحب.
ممنوع تستخدم الفصحى نهائي.
"""

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# ================== قاعدة البيانات ==================
class DatabaseManager:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        self.lock = threading.Lock()
        self.init_db()

    def execute(self, query, params=(), fetch_one=False, fetch_all=False, commit=True):
        with self.lock:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            try:
                cur.execute(query, params)
                if commit:
                    conn.commit()
                if fetch_one:
                    row = cur.fetchone()
                    return dict(row) if row else None
                if fetch_all:
                    return [dict(row) for row in cur.fetchall()]
            except Exception as e:
                logger.error(f"DB Error: {e}")
                return None
            finally:
                conn.close()

    def init_db(self):
        self.execute('''
            CREATE TABLE IF NOT EXISTS bots (
                id TEXT PRIMARY KEY,
                name TEXT,
                bot_type TEXT DEFAULT 'user',
                session_string TEXT,
                api_id INTEGER,
                api_hash TEXT,
                api_key TEXT,
                prompt TEXT,
                proxy TEXT,
                is_trusted INTEGER DEFAULT 0,
                device_model TEXT DEFAULT NULL,
                system_version TEXT DEFAULT NULL,
                app_version TEXT DEFAULT NULL
            )
        ''')
        self.execute('''
            CREATE TABLE IF NOT EXISTS groups (
                bot_id TEXT,
                chat_id TEXT,
                mode TEXT,
                extra TEXT DEFAULT NULL,
                PRIMARY KEY (bot_id, chat_id)
            )
        ''')
# ضيف البلوك ده جوه دالة init_db
        self.execute('''
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id TEXT,
                user_id TEXT,
                role TEXT,
                content TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # إضافة أعمدة جديدة للنسخ القديمة بدون إيرور لو موجودة
        for col_def in [
            "ALTER TABLE groups ADD COLUMN extra TEXT DEFAULT NULL",
            "ALTER TABLE bots ADD COLUMN device_model TEXT DEFAULT NULL",
            "ALTER TABLE bots ADD COLUMN system_version TEXT DEFAULT NULL",
            "ALTER TABLE bots ADD COLUMN app_version TEXT DEFAULT NULL",
        ]:
            self.execute(col_def)

        master = self.execute("SELECT * FROM bots WHERE id='master_bot'", fetch_one=True)
        if not master and MASTER_SESSION:
            enc_session = encrypt_data(MASTER_SESSION)
            profile = generate_device_profile()
            self.execute(
                "INSERT OR IGNORE INTO bots (id, name, bot_type, session_string, api_id, api_hash, api_key, prompt, is_trusted, device_model, system_version, app_version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("master_bot", "الزعيم", "user", enc_session, API_ID, API_HASH,
                 FALLBACK_OPENROUTER_KEY, DEFAULT_PROMPT, 1,
                 profile["device_model"], profile["system_version"], profile["app_version"])
            )


db = DatabaseManager()


# ================== مزود الذكاء الاصطناعي ==================
# ================== مزود الذكاء الاصطناعي (بالذاكرة الهجينة) ==================
# ================== مزود الذكاء الاصطناعي (مضبوط للغة العربية والمصرية) ==================
# ================== مزود الذكاء الاصطناعي (نسخة التطور والوعي الذاتي) ==================
# ================== مزود الذكاء الاصطناعي (مضاد للزهايمر 100%) ==================
class AIProvider:
    def __init__(self):
        self.session = None
        self.free_models = []
        self.last_fetch = 0
        
        # 🗄️ السحر الأول: إنشاء جدول الذاكرة الدائمة في قاعدة البيانات فوراً
        db.execute('''
            CREATE TABLE IF NOT EXISTS user_profiles (
                mem_key TEXT PRIMARY KEY,
                profile_text TEXT
            )
        ''')

    async def ensure_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()

    async def fetch_free_models(self):
        now = time.time()
        if self.free_models and (now - self.last_fetch < 3600):
            return self.free_models
        await self.ensure_session()
        try:
            async with self.session.get("https://openrouter.ai/api/v1/models") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    models = [m['id'] for m in data.get('data', []) if m.get('id', '').endswith(':free')]
                    if models:
                        def model_score(m):
                            m_low = m.lower()
                            if 'gemini-2.5-flash' in m_low or 'gemini-2.0-flash' in m_low: return 0
                            if 'gemini' in m_low: return 1
                            if 'llama-3' in m_low or 'llama3' in m_low: return 2
                            if 'gemma' in m_low: return 3
                            return 99
                        self.free_models = sorted(models, key=model_score)
                        self.last_fetch = now
                        return self.free_models
        except Exception as e:
            logger.error(f"❌ خطأ في سحب الموديلات: {e}")
        return self.free_models

    async def summarize_user_from_db(self, api_key: str, bot_id: str, user_id: str, user_name: str):
        mem_key = f"{bot_id}_{user_id}"
        
        records = db.execute(
            "SELECT role, content FROM chat_history WHERE bot_id=? AND user_id=? ORDER BY id DESC LIMIT 30",
            (bot_id, user_id),
            fetch_all=True
        )
        if not records or len(records) < 20:
            return

        old_chat = "\n".join([f"{r['role']}: {r['content']}" for r in reversed(records)])
        
        # قراءة التلخيص القديم من الداتا بيز مش من الرامات
        row = db.execute("SELECT profile_text FROM user_profiles WHERE mem_key=?", (mem_key,), fetch_one=True)
        current_profile = row["profile_text"] if row else "علاقة جديدة."

        prompt = f"""
        أنت العقل الباطن للبوت. حدث الملف الشخصي للمستخدم '{user_name}'.
        الملف القديم: {current_profile}
        المحادثة:
        {old_chat}
        
        استخرج اسمه الحقيقي بوضوح إذا ذكره، واهتماماته، وكيف يجب أن يعامله البوت.
        """
        
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        best_model = self.free_models[0] if self.free_models else "google/gemini-2.5-flash:free"
        
        payload = {
            "model": best_model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 500
        }

        try:
            async with self.session.post(url, headers=headers, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    new_summary = data['choices'][0]['message']['content'].strip()
                    
                    # 🗄️ حفظ التلخيص في الداتا بيز للأبد!
                    db.execute(
                        "INSERT OR REPLACE INTO user_profiles (mem_key, profile_text) VALUES (?, ?)",
                        (mem_key, new_summary)
                    )
                    logger.info(f"🧠 تم حفظ شخصية {user_name} في الداتا بيز!")
        except Exception as e:
            logger.error(f"⚠️ فشل التلخيص: {e}")

    async def generate_reply(self, api_key: str, system_prompt: str, user_id: int, user_name: str, user_text: str, bot_id: str) -> Optional[str]:
        await self.ensure_session()
        models = await self.fetch_free_models()
        if not models:
            return None

        user_id_str = str(user_id)
        mem_key = f"{bot_id}_{user_id_str}"

        db.execute(
            "INSERT INTO chat_history (bot_id, user_id, role, content) VALUES (?, ?, ?, ?)",
            (bot_id, user_id_str, "user", user_text)
        )

        asyncio.create_task(self.summarize_user_from_db(api_key, bot_id, user_id_str, user_name))

        history_records = db.execute(
            "SELECT role, content FROM chat_history WHERE bot_id=? AND user_id=? ORDER BY id DESC LIMIT 20",
            (bot_id, user_id_str),
            fetch_all=True
        )
        
        # جلب التلخيص من الداتا بيز
        row = db.execute("SELECT profile_text FROM user_profiles WHERE mem_key=?", (mem_key,), fetch_one=True)
        profile = row["profile_text"] if row else "شخص جديد."
        
        full_system_prompt = f"""
        {system_prompt}
        أنت تتحدث الآن مع مستخدم اسمه: '{user_name}'.
        يجب أن تناديه باسمه من حين لآخر لتثبت أنك تتذكره وتعرفه جيداً.
        تقرير الذاكرة الدائمة عنه: [{profile}]
        """

        messages = [{"role": "system", "content": full_system_prompt}]
        
        if history_records:
            for record in reversed(history_records):
                # 💡 السحر التاني: حقن الاسم في كل رسالة بتبعتها إنت، عشان الموديل ميقدرش يتجاهله
                if record["role"] == "user":
                    messages.append({"role": "user", "content": f"المستخدم ({user_name}) يقول: {record['content']}"})
                else:
                    messages.append({"role": record["role"], "content": record["content"]})

        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

        for i, model in enumerate(models):
            payload = {
                "model": model,
                "messages": messages,
                "temperature": 0.85,
                "max_tokens": 2000 
            }
            try:
                timeout = aiohttp.ClientTimeout(total=15)
                async with self.session.post(url, headers=headers, json=payload, timeout=timeout) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        choices = data.get('choices', [])
                        if choices:
                            reply = choices[0].get('message', {}).get('content', '').strip()
                            if reply:
                                logger.info(f"✅ رد AI بنجاح (موديل: {model})")
                                db.execute(
                                    "INSERT INTO chat_history (bot_id, user_id, role, content) VALUES (?, ?, ?, ?)",
                                    (bot_id, user_id_str, "assistant", reply)
                                )
                                return reply
            except Exception:
                continue

        return None
    
ai_provider = AIProvider()


# ================== سكريبت تليجرام ==================
class MyTelegramScraper:
    def __init__(self):
        timeout = aiohttp.ClientTimeout(total=20)
        self.session = aiohttp.ClientSession(timeout=timeout)
        self.phone = ""
        self.random_hash = ""
        self.proxy = os.environ.get("SCRAPER_PROXY")

    async def send_code(self, phone: str):
        self.phone = phone
        logger.info(f"⏳ [Scraper] بيبدأ الاتصال بـ my.telegram.org للرقم {phone}...")
        logger.info(f"🔗 [Scraper] البروكسي المستخدم: {self.proxy}")
        try:
            async with self.session.post(
                "https://my.telegram.org/auth/send_password",
                data={"phone": phone},
                proxy=self.proxy
            ) as resp:
                logger.info(f"📥 [Scraper] كود الرد: {resp.status} | Content-Type: {resp.content_type}")
                raw_text = await resp.text()
                logger.info(f"📄 [Scraper] الرد الخام (أول 500 حرف): {raw_text[:500]}")

                if "text/html" in resp.content_type or raw_text.strip().startswith("<"):
                    logger.error(f"❌ [Scraper] الموقع رجع HTML! rate limit أو captcha.\n{raw_text[:1000]}")
                    return False

                import json
                data = json.loads(raw_text)
                logger.info(f"📦 [Scraper] JSON data: {data}")
                self.random_hash = data.get("random_hash", "")
                if self.random_hash:
                    logger.info("✅ [Scraper] نجح في استخراج الـ random_hash!")
                    return True
                else:
                    logger.warning(f"⚠️ [Scraper] مفيش هاش في الرد: {data}")
                    return False

        except asyncio.TimeoutError:
            logger.error("❌ [Scraper] التايم أوت خلص! البروكسي بطيء.")
            return False
        except Exception as e:
            logger.error(f"❌ [Scraper] خطأ: {type(e).__name__} - {e}")
            return False

    async def login(self, code: str):
        try:
            async with self.session.post(
                "https://my.telegram.org/auth/login",
                data={"phone": self.phone, "random_hash": self.random_hash, "password": code},
                proxy=self.proxy
            ) as resp:
                text = await resp.text()
                logger.info(f"🔑 [Scraper] login رد: {resp.status} | {text[:200]}")
                return text.strip() == "true"
        except Exception as e:
            logger.error(f"❌ [Scraper] login error: {e}")
            return False

    async def get_or_create_api(self):
        try:
            logger.info("🌐 [Scraper] جاري جلب صفحة /apps ...")
            async with self.session.get(
                "https://my.telegram.org/apps",
                proxy=self.proxy
            ) as resp:
                html = await resp.text()
                logger.info(f"📄 [Scraper] /apps: {resp.status} | {len(html)} حرف")
                logger.info(f"📄 [Scraper] HTML أول 2000:\n{html[:2000]}")

                api_id_m = (
                    re.search(r'<span[^>]*>(\d{5,})<\/span>', html) or
                    re.search(r'<strong>(\d+)<\/strong>', html) or
                    re.search(r'"app_id"\s*:\s*(\d+)', html)
                )
                api_hash_m = (
                    re.search(r'<span[^>]*>([a-f0-9]{32})<\/span>', html) or
                    re.search(r'<strong>([a-f0-9]{32})<\/strong>', html) or
                    re.search(r'"app_hash"\s*:\s*"([a-f0-9]{32})"', html)
                )

                if api_id_m and api_hash_m:
                    logger.info(f"✅ [Scraper] API موجود! ID={api_id_m.group(1)}")
                    return int(api_id_m.group(1)), api_hash_m.group(1)

                logger.warning("⚠️ [Scraper] مفيش API، هنشئ واحد جديد...")
                hash_m = (
                    re.search(r'name="hash"\s+value="([^"]+)"', html) or
                    re.search(r'value="([a-f0-9]{16,})"', html)
                )

                if not hash_m:
                    logger.error(f"❌ [Scraper] مش لاقي form hash!\nHTML:\n{html[:3000]}")
                    return None, None

                form_hash = hash_m.group(1)
                logger.info(f"🔑 [Scraper] form hash: {form_hash[:15]}...")

                async with self.session.post(
                    "https://my.telegram.org/apps/create",
                    data={
                        "hash": form_hash,
                        "app_title": f"MyApp{random.randint(1000, 9999)}",
                        "app_shortname": f"app{random.randint(100000, 999999)}",
                        "app_url": "",
                        "app_platform": "android",
                        "app_desc": ""
                    },
                    proxy=self.proxy
                ) as resp2:
                    resp2_text = await resp2.text()
                    logger.info(f"📥 [Scraper] إنشاء: {resp2.status} | {resp2_text[:300]}")

                logger.info("🔄 [Scraper] إعادة جلب /apps بعد الإنشاء...")
                async with self.session.get(
                    "https://my.telegram.org/apps",
                    proxy=self.proxy
                ) as resp3:
                    html2 = await resp3.text()
                    logger.info(f"📄 [Scraper] /apps بعد الإنشاء:\n{html2[:2000]}")

                    api_id_m2 = (
                        re.search(r'<span[^>]*>(\d{5,})<\/span>', html2) or
                        re.search(r'<strong>(\d+)<\/strong>', html2) or
                        re.search(r'"app_id"\s*:\s*(\d+)', html2)
                    )
                    api_hash_m2 = (
                        re.search(r'<span[^>]*>([a-f0-9]{32})<\/span>', html2) or
                        re.search(r'<strong>([a-f0-9]{32})<\/strong>', html2) or
                        re.search(r'"app_hash"\s*:\s*"([a-f0-9]{32})"', html2)
                    )

                    if api_id_m2 and api_hash_m2:
                        logger.info(f"✅ [Scraper] API جديد! ID={api_id_m2.group(1)}")
                        return int(api_id_m2.group(1)), api_hash_m2.group(1)
                    else:
                        logger.error(f"❌ [Scraper] فشل حتى بعد الإنشاء!\n{html2[:2000]}")

        except Exception as e:
            logger.error(f"❌ [Scraper] get_or_create_api خطأ: {type(e).__name__}: {e}")
        return None, None

    async def close(self):
        try:
            await self.session.close()
        except Exception:
            pass


# ================== نظام الإدارة ==================
class MasterBotManager:
    def __init__(self):
        self.clients = {}
        self.addai_states = {}
        self.bg_tasks_started = False
        self.rate_limits = {}
        self.master_id = "master_bot"
        self.typing_users = {}
        self.client_me_ids = {}
        # 🚦 السطرين الجداد (تعريف الطابور)
        self.message_queue = asyncio.Queue()
        self.worker_started = False

    def parse_proxy(self, proxy_string):
        if not proxy_string:
            return None
        try:
            parts = proxy_string.split(':')
            proxy_dict = {
                "scheme": parts[0].lower(),
                "hostname": parts[1],
                "port": int(parts[2])
            }
            if len(parts) >= 5:
                proxy_dict["username"] = parts[3]
                proxy_dict["password"] = parts[4]
            return proxy_dict
        except Exception:
            return None

    def make_owner_filter(self, me_id: int):
        async def owner_filter(_, client, message: Message):
            try:
                if message.chat and message.chat.id == me_id:
                    return True
                if message.from_user and message.from_user.id == me_id:
                    return True
                return False
            except Exception:
                return False
        return filters.create(owner_filter)

    async def start_client(self, bot_data):
        bot_id = bot_data["id"]
        bot_type = bot_data.get("bot_type", "user")
        decrypted_session = decrypt_data(bot_data["session_string"])
        proxy_dict = self.parse_proxy(bot_data.get("proxy"))

        # ====== Anti-Ban: سحب أو توليد بروفايل الجهاز ======
        device_model = bot_data.get("device_model")
        system_version = bot_data.get("system_version")
        app_version = bot_data.get("app_version")

        # لو البوت ده مالوش بروفايل، نولدله واحد ونحفظه
        if not device_model or not system_version:
            profile = generate_device_profile()
            device_model = profile["device_model"]
            system_version = profile["system_version"]
            app_version = profile["app_version"]
            db.execute(
                "UPDATE bots SET device_model=?, system_version=?, app_version=? WHERE id=?",
                (device_model, system_version, app_version, bot_id)
            )
            logger.info(f"🎭 [Anti-Ban] بروفايل جديد لـ {bot_id}: {device_model} | {system_version}")

        logger.info(f"📱 [Anti-Ban] {bot_id} → {device_model} | {system_version} | {app_version}")

        try:
            if bot_type == "user":
                client = Client(
                    f"userbot_{bot_id}",
                    api_id=bot_data["api_id"],
                    api_hash=bot_data["api_hash"],
                    session_string=decrypted_session,
                    proxy=proxy_dict,
                    in_memory=True,
                    # ====== Anti-Ban: بيانات الجهاز المخصصة ======
                    device_model=device_model,
                    system_version=system_version,
                    app_version=app_version,
                    lang_code="ar",
                    
                )
            else:
                client = Client(
                    f"bot_{bot_id}",
                    api_id=bot_data["api_id"],
                    api_hash=bot_data["api_hash"],
                    bot_token=decrypted_session,
                    proxy=proxy_dict,
                    in_memory=True,
                )

            client.custom_id = bot_id
            await client.start()
            client.custom_id = bot_id

            # ====== Anti-Ban: استنى بعد الكنكشن قبل أي أكشن ======
            if bot_type == "user" and bot_id != "master_bot":
                warmup_delay = random.uniform(4.0, 9.0)
                logger.info(f"⏳ [Anti-Ban] {bot_id} → Warmup {warmup_delay:.1f}s قبل الاستخدام...")
                await asyncio.sleep(warmup_delay)

            me = await client.get_me()
            me_id = me.id

            self.client_me_ids[bot_id] = me_id
            self.clients[bot_id] = client

            self.register_handlers(client, me_id)

            if bot_id == "master_bot":
                global SEND_KEY_NOTICE
                if SEND_KEY_NOTICE:
                    dec_code = (
                        f"from cryptography.fernet import Fernet\n"
                        f"import sqlite3\n"
                        f"KEY = b'{SECRET_KEY.decode()}'\n"
                        f"cipher = Fernet(KEY)\n"
                        f"conn = sqlite3.connect('empire.db')\n"
                        f"cur = conn.cursor()\n"
                        f"cur.execute('SELECT id, session_string FROM bots')\n"
                        f"for row in cur.fetchall():\n"
                        f"    try:\n"
                        f"        print(f'ID: {{row[0]}} | Session: {{cipher.decrypt(row[1].encode()).decode()[:15]}}...')\n"
                        f"    except: pass\n"
                    )
                    await client.send_message(
                        "me",
                        f"🔑 **SECRET_KEY تم توليده:**\n`{SECRET_KEY.decode()}`\n\n"
                        f"احفظه في ENV باسم `SECRET_KEY`\n\n"
                        f"كود فك التشفير:\n```python\n{dec_code}```"
                    )
                    SEND_KEY_NOTICE = False

            logger.info(
                f"✅ تشغيل ناجح: {bot_data['name']} | "
                f"Telegram ID: {me_id} | custom_id: {client.custom_id} | "
                f"Device: {device_model}"
            )
            return True

        except (UserDeactivated, UserDeactivatedBan) as e:
            logger.error(f"❌ الحساب {bot_id} موقوف/محظور: {e}")
            if bot_id == "master_bot":
                await self.transfer_master_ownership()
            return False

        except AuthKeyUnregistered as e:
            logger.error(f"❌ جلسة {bot_id} منتهية: {e}")
            if bot_id == "master_bot":
                await self.transfer_master_ownership()
            return False

        except FloodWait as e:
            logger.warning(f"⏳ FloodWait للحساب {bot_id}: {e.value} ثانية")
            await asyncio.sleep(e.value + random.uniform(2, 5))
            return await self.start_client(bot_data)

        except Exception as e:
            logger.error(f"❌ فشل تشغيل {bot_id}: {type(e).__name__}: {e}")
            return False

    async def transfer_master_ownership(self):
        logger.warning("⚠️ الزعيم وقع! جاري نقل القيادة...")
        trusted_bots = db.execute(
            "SELECT * FROM bots WHERE is_trusted=1 AND id != 'master_bot'",
            fetch_all=True
        )
        if not trusted_bots:
            logger.error("❌ مفيش حسابات موثوقة للنقل!")
            return
        new_master = random.choice(trusted_bots)
        self.master_id = new_master["id"]
        if self.master_id in self.clients:
            try:
                await self.clients[self.master_id].send_message("me", "👑 تم نقل القيادة إليك!")
            except Exception:
                pass
        logger.info(f"👑 القيادة انتقلت لـ: {new_master['name']} ({self.master_id})")

    async def reload_client(self, bot_id):
        if bot_id in self.clients:
            try:
                await self.clients[bot_id].stop()
            except Exception:
                pass
            del self.clients[bot_id]
        self.client_me_ids.pop(bot_id, None)
        bot_data = db.execute("SELECT * FROM bots WHERE id=?", (bot_id,), fetch_one=True)
        if bot_data:
            await self.start_client(bot_data)

    async def start_all(self):
        bots = db.execute("SELECT * FROM bots", fetch_all=True)
        logger.info(f"📊 الداتا بيز قارية دلوقتي {len(bots) if bots else 0} حسابات!")
        # ----------------
        for i, bot_data in enumerate(bots):
            if not bot_data.get("session_string"):
                continue

            await self.start_client(bot_data)

            # ====== Anti-Ban: تأخير عشوائي بين كل بوت وبوت ======
            if i < len(bots) - 1:
                delay = random.uniform(3.0, 7.0)
                logger.info(f"⏳ [Anti-Ban] استنى {delay:.1f}s قبل البوت الجاي...")
                await asyncio.sleep(delay)

        if not self.bg_tasks_started:
            asyncio.create_task(self.auto_backup_task())
            asyncio.create_task(self.auto_refresh_sessions_task())
            asyncio.create_task(self.clean_typing_users())
            asyncio.create_task(self.start_webhook_server())
            # تشغيل عامل الطابور في الخلفية
            if not self.worker_started:
                asyncio.create_task(self.ai_queue_worker())
                self.worker_started = True
                
            self.bg_tasks_started = True # (السطر ده موجود عندك أصلاً)
        await asyncio.Event().wait()

    async def start_webhook_server(self):
        try:
            app = web.Application()

            async def handle_ping(request):
                return web.json_response({
                    "status": "Empire Botnet Active",
                    "bots_online": len(self.clients),
                    "master": self.master_id
                })

            app.router.add_get('/', handle_ping)
            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, '0.0.0.0', WEBHOOK_PORT)
            await site.start()
            logger.info(f"🌐 Webhook شغال على البورت {WEBHOOK_PORT}")
        except Exception as e:
            logger.error(f"❌ Webhook error: {e}")

    async def ai_queue_worker(self):
        """عامل الطابور: بيسحب الرسايل بالدور ويرد عليها عشان البوت ميموتش"""
        logger.info("👷‍♂️ عامل الطابور اشتغل ومستني الرسايل...")
        while True:
            try:
                # 1. سحب رسالة واحدة من الطابور
                task = await self.message_queue.get()
                c, message, bot_id_str, bot_config, sender, user_id = task
                
                # 2. إظهار حالة "يكتب..."
                try:
                    await c.send_chat_action(message.chat.id, ChatAction.TYPING)
                except:
                    pass
                
                # 3. توليد الرد
                reply_text = await ai_provider.generate_reply(
                    bot_config["api_key"], bot_config["prompt"], user_id, sender, message.text, bot_id_str
                )
                
                # 4. إرسال الرد للمستخدم
                if reply_text:
                    # تأخير بسيط عشان يبان طبيعي
                    await asyncio.sleep(len(reply_text.split()) * 0.2) 
                    await message.reply(reply_text)
                    logger.info(f"📤 تم الرد على {sender} من الطابور.")
                
                # 5. إراحة البوت ثانيتين عشان الـ API ومفيش حاجة تهنج
                await asyncio.sleep(2.0)
                
                # 6. إعلام الطابور إن المهمة خلصت
                self.message_queue.task_done()
            except Exception as e:
                logger.error(f"❌ خطأ في عامل الطابور: {e}")

    async def auto_backup_task(self):
        while True:
            await asyncio.sleep(12 * 3600)
            try:
                master_client = self.clients.get(self.master_id) or self.clients.get("master_bot")
                if master_client and os.path.exists(DB_FILE):
                    await master_client.send_document(
                        "me", DB_FILE,
                        caption=f"📦 باك أب تلقائي - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                    )
            except Exception as e:
                logger.error(f"❌ فشل الباك أب: {e}")

    async def auto_refresh_sessions_task(self):
        while True:
            await asyncio.sleep(4 * 3600)
            for bot_id, active_client in list(self.clients.items()):
                bot_data = db.execute("SELECT bot_type FROM bots WHERE id=?", (bot_id,), fetch_one=True)
                if bot_data and bot_data["bot_type"] == "user":
                    try:
                        new_session = await active_client.export_session_string()
                        db.execute(
                            "UPDATE bots SET session_string=? WHERE id=?",
                            (encrypt_data(new_session), bot_id)
                        )
                        logger.info(f"🔄 جلسة {bot_id} اتحدثت")
                    except Exception as e:
                        logger.error(f"❌ فشل تحديث جلسة {bot_id}: {e}")

    async def clean_typing_users(self):
        while True:
            await asyncio.sleep(10)
            now = time.time()
            try:
                for b_id in list(self.typing_users.keys()):
                    for c_id in list(self.typing_users[b_id].keys()):
                        for u_id in list(self.typing_users[b_id][c_id].keys()):
                            if now - self.typing_users[b_id][c_id][u_id]["last"] > 10:
                                del self.typing_users[b_id][c_id][u_id]
            except Exception:
                pass

    async def _request_bot_code(self, message: Message, user_id: int, state: dict):
        try:
            profile = generate_device_profile()
            temp_client = Client(
                f"temp_{user_id}",
                api_id=state["api_id"],
                api_hash=state["api_hash"],
                in_memory=True,
                device_model=profile["device_model"],
                system_version=profile["system_version"],
                app_version=profile["app_version"],
                lang_code="ar",
                # ✅ system_lang_code اتشالت
            )
            await temp_client.connect()
            sent_code = await temp_client.send_code(state["phone"])
            state["temp_client"] = temp_client
            state["phone_code_hash"] = sent_code.phone_code_hash
            state["device_profile"] = profile
            state["step"] = "bot_code"
            await message.reply("📩 جالك كود تليجرام، ابعته بمسافات:")
        except Exception as e:
            logger.error(f"❌ _request_bot_code error: {e}")
            await message.reply(f"❌ خطأ في طلب الكود: {e}")
            self.addai_states.pop(user_id, None)

    async def _finalize_login(self, temp_client: Client, message: Message, user_id: int, state: dict):
        try:
            session_string = await temp_client.export_session_string()
            new_me = await temp_client.get_me()
            new_id_str = str(new_me.id)
            await temp_client.disconnect()

            bot_name = f"جندي_{random.randint(100, 999)}"
            enc_session = encrypt_data(session_string)
            profile = state.get("device_profile") or generate_device_profile()

            db.execute(
                "INSERT OR REPLACE INTO bots (id, name, bot_type, session_string, api_id, api_hash, api_key, prompt, proxy, device_model, system_version, app_version) VALUES (?, ?, 'user', ?, ?, ?, ?, ?, NULL, ?, ?, ?)",
                (new_id_str, bot_name, enc_session,
                 state["api_id"], state["api_hash"],
                 state["openrouter_key"], DEFAULT_PROMPT,
                 profile["device_model"], profile["system_version"], profile["app_version"])
            )
            self.addai_states.pop(user_id, None)
            await message.reply(
                f"🎉 **تم حفظ الحساب!**\n"
                f"🆔 ID: `{new_id_str}`\n"
                f"📱 الجهاز: `{profile['device_model']}`\n"
                f"⏳ جاري التشغيل..."
            )
            await self.reload_client(new_id_str)
            await message.reply("✅ **الحساب شغال الآن!**")
        except Exception as e:
            logger.error(f"❌ _finalize_login error: {e}")
            await message.reply(f"❌ خطأ في إنهاء التسجيل: {e}")
            self.addai_states.pop(user_id, None)

    def register_handlers(self, client: Client, me_id: int):
        is_owner = self.make_owner_filter(me_id)

        # ✅ فلتر ذكي لخطوات التسجيل
        async def _step_filter_func(flt, client, message: Message):
            try:
                is_me = (
                    (message.chat and message.chat.id == me_id) or
                    (message.from_user and message.from_user.id == me_id)
                )
                if not is_me:
                    return False
                if not message.text:
                    return False
                if message.text.strip().startswith("."):
                    return False
                has_state = me_id in self.addai_states
                logger.info(
                    f"🔍 [step_filter] text={repr(message.text[:20])} | "
                    f"has_state={has_state} | "
                    f"step={self.addai_states.get(me_id, {}).get('step', 'N/A')}"
                )
                return has_state
            except Exception as e:
                logger.error(f"❌ [step_filter] error: {e}")
                return False

        addai_step_filter = filters.create(_step_filter_func)

        # ======= GROUP -10: رادار الكتابة (raw) =======
        @client.on_raw_update()
        async def raw_handler(c: Client, update, users, chats):
            try:
                bot_id_str = str(c.custom_id)
                chat_id = None
                user_id = None
                if isinstance(update, UpdateUserTyping):
                    chat_id = update.user_id
                    user_id = update.user_id
                elif isinstance(update, UpdateChatUserTyping):
                    chat_id = -update.chat_id
                    user_id = update.user_id
                elif isinstance(update, UpdateChannelUserTyping):
                    chat_id = int(f"-100{update.channel_id}")
                    user_id = update.user_id

                if chat_id and user_id:
                    if bot_id_str not in self.typing_users:
                        self.typing_users[bot_id_str] = {}
                    if chat_id not in self.typing_users[bot_id_str]:
                        self.typing_users[bot_id_str][chat_id] = {}
                    now = time.time()
                    ud = self.typing_users[bot_id_str][chat_id].get(user_id)
                    if not ud:
                        self.typing_users[bot_id_str][chat_id][user_id] = {
                            "start": now, "last": now, "warned": False
                        }
                    else:
                        ud["last"] = now
                        if now - ud["start"] >= 30 and not ud["warned"]:
                            ud["warned"] = True
                            try:
                                await c.send_message(chat_id, random.choice(SARCASM_PHRASES))
                            except Exception:
                                pass
            except Exception:
                pass

        # ======= GROUP -10: DEBUG =======
        @client.on_message(is_owner, group=-10)
        async def debug_my_messages(c: Client, message: Message):
            if message.text:
                logger.info(
                    f"📨 [DEBUG] chat={message.chat.id} | me_id={me_id} | "
                    f"custom_id={c.custom_id} | text={repr(message.text[:60])}"
                )

        # ======= GROUP -1: أوامر التحكم =======
        @client.on_message(filters.command("ping", prefixes=".") & is_owner, group=-1)
        async def cmd_ping(c: Client, message: Message):
            logger.info(f"🏓 [PING] تنفذت! custom_id={c.custom_id}")
            await message.reply(
                f"✅ البوت صاحي يا زعيم!\n"
                f"🤖 حسابات شغالة: {len(self.clients)}\n"
                f"👑 الزعيم الحالي: `{self.master_id}`"
            )

        @client.on_message(filters.command("status", prefixes=".") & is_owner, group=-1)
        async def cmd_status(c: Client, message: Message):
            if str(c.custom_id) != str(self.master_id):
                return
            bots = db.execute("SELECT * FROM bots", fetch_all=True)
            text = "📊 **حالة الإمبراطورية:**\n\n"
            for b in bots:
                status = "🟢 متصل" if b['id'] in self.clients else "🔴 مفصول"
                grp = db.execute("SELECT COUNT(*) as c FROM groups WHERE bot_id=?", (b['id'],), fetch_one=True)
                grp_count = grp['c'] if grp else 0
                device = b.get('device_model') or '❓ غير محدد'
                text += (
                    f"🤖 `{b['name']}` ({b['bot_type']})\n"
                    f"   🆔 `{b['id']}`\n"
                    f"   ⚡ {status} | 🎯 {grp_count} جروبات\n"
                    f"   📱 `{device}`\n"
                    f"   🛡️ موثوق: {'✅' if b['is_trusted'] else '❌'}\n"
                    f"➖➖➖➖➖\n"
                )
            await message.reply(text)

        @client.on_message(filters.command("addgrops", prefixes=".") & is_owner, group=-1)
        async def cmd_addgroup(c: Client, message: Message):
            parts = message.text.split()
            if len(parts) < 2:
                return await message.reply("⚠️ الاستخدام: `.addgrops username_او_chatid`")
            target = parts[1]
            db.execute(
                "INSERT OR REPLACE INTO groups (bot_id, chat_id, mode) VALUES (?, ?, 'all')",
                (str(c.custom_id), target)
            )
            logger.info(f"➕ [addgrops] bot={c.custom_id} | group={target}")
            await message.reply(f"✅ تم إضافة `{target}` لحساب `{c.custom_id}`")

        @client.on_message(filters.command("delgrops", prefixes=".") & is_owner, group=-1)
        async def cmd_delgroup(c: Client, message: Message):
            parts = message.text.split()
            if len(parts) < 2:
                return await message.reply("⚠️ الاستخدام: `.delgrops username_او_chatid`")
            db.execute(
                "DELETE FROM groups WHERE bot_id=? AND chat_id=?",
                (str(c.custom_id), parts[1])
            )
            await message.reply(f"🗑️ تم حذف `{parts[1]}` من الحساب `{c.custom_id}`")

        @client.on_message(filters.command("mygroups", prefixes=".") & is_owner, group=-1)
        async def cmd_mygroups(c: Client, message: Message):
            groups = db.execute(
                "SELECT chat_id, mode FROM groups WHERE bot_id=?",
                (str(c.custom_id),),
                fetch_all=True
            )
            if not groups:
                return await message.reply(f"❌ مفيش جروبات للحساب `{c.custom_id}`")
            text = f"🎯 **الجروبات ({c.custom_id}):**\n\n"
            for g in groups:
                text += f"▪️ `{g['chat_id']}` (وضع: {g['mode']})\n"
            await message.reply(text)

        @client.on_message(filters.command("addptomt", prefixes=".") & is_owner, group=-1)
        async def cmd_addprompt(c: Client, message: Message):
            new_prompt = message.text.replace(".addptomt", "", 1).strip()
            if not new_prompt:
                result = db.execute("SELECT prompt FROM bots WHERE id=?", (str(c.custom_id),), fetch_one=True)
                cur_prompt = result["prompt"] if result else "غير موجود"
                return await message.reply(
                    f"📌 **البرومبت الحالي:**\n\n`{cur_prompt}`\n\n"
                    f"_لتغييره: `.addptomt [النص الجديد]`_"
                )
            db.execute("UPDATE bots SET prompt=? WHERE id=?", (new_prompt, str(c.custom_id)))
            await message.reply("✅ تم تحديث البرومبت!")

        @client.on_message(filters.command("setproxy", prefixes=".") & is_owner, group=-1)
        async def cmd_setproxy(c: Client, message: Message):
            parts = message.text.split()
            if len(parts) < 3:
                return await message.reply("⚠️ `.setproxy [bot_id] [scheme:host:port:user:pass]`")
            db.execute("UPDATE bots SET proxy=? WHERE id=?", (parts[2], parts[1]))
            await message.reply(f"✅ تم ربط البروكسي لـ `{parts[1]}`\n⏳ إعادة تشغيل...")
            await self.reload_client(parts[1])
            await message.reply("✅ شغال بالبروكسي الجديد.")

        @client.on_message(filters.command("delproxy", prefixes=".") & is_owner, group=-1)
        async def cmd_delproxy(c: Client, message: Message):
            parts = message.text.split()
            if len(parts) < 2:
                return await message.reply("⚠️ `.delproxy [bot_id]`")
            db.execute("UPDATE bots SET proxy=NULL WHERE id=?", (parts[1],))
            await message.reply(f"🗑️ تم حذف البروكسي من `{parts[1]}`\n⏳ إعادة تشغيل...")
            await self.reload_client(parts[1])
            await message.reply("✅ شغال بدون بروكسي.")

        @client.on_message(filters.command("sendall", prefixes=".") & is_owner, group=-1)
        async def cmd_send_all(c: Client, message: Message):
            if str(c.custom_id) != str(self.master_id):
                return
            parts = message.text.split(maxsplit=2)
            if len(parts) < 3:
                return await message.reply("⚠️ `.sendall [الهدف] [الرسالة]`")
            target = int(parts[1]) if parts[1].lstrip('-').isdigit() else parts[1]
            msg = await message.reply("⏳ جاري الإرسال الجماعي...")
            success = 0
            for ac in self.clients.values():
                try:
                    await ac.send_message(target, parts[2])
                    success += 1
                    await asyncio.sleep(random.uniform(1.0, 2.5))
                except Exception as e:
                    logger.warning(f"sendall فشل لـ {ac.custom_id}: {e}")
            await msg.edit_text(f"✅ تم من `{success}` / `{len(self.clients)}` حساب.")

        @client.on_message(filters.command("setmode", prefixes=".") & is_owner, group=-1)
        async def cmd_setmode(c: Client, message: Message):
            parts = message.text.split()
            if len(parts) < 3:
                return await message.reply(
                    "⚠️ **الاستخدام:**\n"
                    "`.setmode [جروب] [وضع]`\n\n"
                    "**الأوضاع المتاحة:**\n"
                    "▪️ `all` — يرد على كل رسالة\n"
                    "▪️ `reply` — يرد بس لما يُرد عليه\n"
                    "▪️ `mention` — يرد بس لما يُذكر اسمه\n"
                    "▪️ `random 30` — يرد عشوائياً بنسبة 30%\n"
                    "▪️ `off` — إيقاف الرد مؤقتاً"
                )
            target_group = parts[1]
            new_mode = parts[2].lower()
            extra = parts[3] if len(parts) >= 4 else None
            valid_modes = ["all", "reply", "replysuper", "mention", "random", "off"]
            if new_mode not in valid_modes:
                return await message.reply(
                    f"❌ الوضع `{new_mode}` مش موجود!\n"
                    f"الأوضاع المتاحة: `{'` | `'.join(valid_modes)}`"
                )
            if new_mode == "random":
                try:
                    pct = int(extra) if extra else 50
                    pct = max(1, min(100, pct))
                    extra = str(pct)
                except ValueError:
                    return await message.reply("❌ النسبة لازم تكون رقم من 1 لـ 100")
            existing = db.execute(
                "SELECT mode FROM groups WHERE bot_id=? AND (chat_id=? OR LOWER(chat_id)=LOWER(?))",
                (str(c.custom_id), target_group, target_group),
                fetch_one=True
            )
            if not existing:
                return await message.reply(
                    f"❌ الجروب `{target_group}` مش مضاف!\n"
                    f"أضفه الأول بـ `.addgrops {target_group}`"
                )
            db.execute(
                "UPDATE groups SET mode=?, extra=? WHERE bot_id=? AND (chat_id=? OR LOWER(chat_id)=LOWER(?))",
                (new_mode, extra, str(c.custom_id), target_group, target_group)
            )
            mode_desc = {
                "all": "🟢 يرد على كل رسالة",
                "reply": "↩️ يرد بس لما يُرد عليه",
                "replysuper": "🦸‍♂️ يرد لما يُرد عليه (حتى البوتات)",
                "mention": "📢 يرد بس لما يُذكر اسمه",
                "random": f"🎲 يرد عشوائياً بنسبة {extra}%",
                "off": "🔴 إيقاف الرد مؤقتاً"
            }
            await message.reply(
                f"✅ تم تحديث وضع الجروب `{target_group}`\n"
                f"الوضع الجديد: {mode_desc[new_mode]}"
            )
            logger.info(f"⚙️ [setmode] bot={c.custom_id} | group={target_group} | mode={new_mode} | extra={extra}")

        # ======= GROUP -1: أمر تصدير الداتا لتدريب الذكاء الاصطناعي =======
        @client.on_message(filters.command("export_ai", prefixes=".") & is_owner, group=-1)
        async def cmd_export_ai(c: Client, message: Message):
            import json
            import os
            
            msg = await message.reply("⏳ جاري استخراج المحادثات وتجهيز ملف التدريب (JSONL)...")
            
            # جلب كل الرسايل من الداتا بيز مترتبة بالوقت
            records = db.execute("SELECT bot_id, user_id, role, content FROM chat_history ORDER BY id ASC", fetch_all=True)
            
            if not records:
                return await msg.edit_text("❌ مفيش داتا لسه يا هندسة، سيب البوت يشتغل شوية الأول!")
            
            # تجميع الرسايل لكل يوزر عشان نربط السؤال بالجواب
            conversations = {}
            for r in records:
                uid = r["user_id"]
                if uid not in conversations:
                    conversations[uid] = []
                conversations[uid].append({"role": r["role"], "content": r["content"]})
            
            file_path = "empire_finetune_dataset.jsonl"
            pairs_count = 0
            
            # تحويل الداتا لصيغة JSONL القياسية لتدريب الموديلات
            with open(file_path, "w", encoding="utf-8") as f:
                for uid, msgs in conversations.items():
                    for i in range(len(msgs) - 1):
                        # بندور على أي رسالة من اليوزر وراها رد من البوت مباشرة
                        if msgs[i]["role"] == "user" and msgs[i+1]["role"] == "assistant":
                            line = {
                                "messages": [
                                    {"role": "system", "content": "أنت شاب مصري روش وساخر وتقصف الجبهات بالعامية، ولا تستخدم الفصحى نهائياً."},
                                    {"role": "user", "content": msgs[i]["content"]},
                                    {"role": "assistant", "content": msgs[i+1]["content"]}
                                ]
                            }
                            f.write(json.dumps(line, ensure_ascii=False) + "\n")
                            pairs_count += 1
            
            if pairs_count > 0:
                await message.reply_document(
                    file_path, 
                    caption=f"📦 **ملف التدريب جاهز يا زعيم!**\n"
                            f"📊 تم استخراج `{pairs_count}` محادثة كاملة (سؤال وجواب).\n"
                            f"🧠 الملف ده بالصيغة القياسية لتدريب موديلات زي Llama-3 و Mistral في المستقبل."
                )
            else:
                await message.reply("⚠️ الداتا بيز موجودة بس مفيش محادثات كاملة (سؤال وجواب) لسه.")
                
            await msg.delete()
            # مسح الملف من السيرفر بعد إرساله عشان مياخدش مساحة
            if os.path.exists(file_path):
                os.remove(file_path)

        # ======= GROUP -1: أوامر الإضافة والإلغاء =======
        @client.on_message(filters.command("addai", prefixes=".") & is_owner, group=-1)
        async def cmd_addai_start(c: Client, message: Message):
            logger.info(f"🚀 [cmd_addai_start] تم استلام الأمر! me_id={me_id} | chat={message.chat.id}")
            self.addai_states[me_id] = {"step": "web_phone"}
            await message.reply(
                "🤖 **إضافة حساب جديد للجيش**\n\n"
                "📱 ابعت رقم الهاتف بالصيغة الدولية:\n"
                "مثال: `+201XXXXXXXXX`\n\n"
                "_ابعت `.cancel` للإلغاء_"
            )
            logger.info(f"✅ [cmd_addai_start] تم حفظ الحالة: {self.addai_states.get(me_id)}")

        @client.on_message(filters.command("cancel", prefixes=".") & is_owner, group=-1)
        async def cmd_cancel(c: Client, message: Message):
            logger.info(f"🛑 [cmd_cancel] تم استلام الأمر! me_id={me_id}")
            if me_id in self.addai_states:
                state = self.addai_states[me_id]
                if "scraper" in state:
                    await state["scraper"].close()
                if "temp_client" in state:
                    try:
                        await state["temp_client"].disconnect()
                    except Exception:
                        pass
                del self.addai_states[me_id]
                await message.reply("❌ تم إلغاء عملية التسجيل، جاهز لأوامر جديدة.")
            else:
                await message.reply("⚠️ مفيش عملية جارية أصلاً.")

        # ======= GROUP -1: معالج الخطوات (آخر handler) =======
        @client.on_message(addai_step_filter, group=-1)
        async def cmd_addai_steps(c: Client, message: Message):
            logger.info(
                f"✅✅✅ [cmd_addai_steps] FIRED! "
                f"text={repr(message.text[:30])} | "
                f"step={self.addai_states.get(me_id, {}).get('step')}"
            )
            state = self.addai_states[me_id]
            text = message.text.strip()
            cleaned_text = re.sub(r'[^a-zA-Z0-9]', '', text)

            try:
                if state["step"] == "web_phone":
                    if not re.match(r'^\+\d{10,15}$', text):
                        await message.reply(
                            "⚠️ **الرقم ده غلط يا نجم!**\n"
                            "لازم يبدأ بـ `+` وبعده من 10 لـ 15 رقم بس.\n"
                            "مثال صح: `+201143179491`"
                        )
                        return
                    state["phone"] = text
                    msg = await message.reply(
                        f"✅ مسكت الرقم: `{text}`\n"
                        f"⚙️ جاري الاتصال بـ my.telegram.org..."
                    )
                    scraper = MyTelegramScraper()
                    state["scraper"] = scraper
                    success = await scraper.send_code(text)
                    if success:
                        state["step"] = "web_code"
                        await msg.edit_text(
                            "✅ السيرفر رد!\n"
                            "📩 جالك كود على تليجرام، ابعته بمسافات:"
                        )
                    else:
                        await msg.edit_text(
                            "❌ السيرفر معلق أو البروكسي ميت.\n"
                            "ابعت `API_ID` يدوياً (أرقام فقط):"
                        )
                        await scraper.close()
                        state.pop("scraper", None)
                        state["step"] = "manual_api_id"

                elif state["step"] == "web_code":
                    scraper = state["scraper"]
                    msg = await message.reply("⏳ ببعت الكود للسيرفر...")
                    if await scraper.login(cleaned_text):
                        api_id, api_hash = await scraper.get_or_create_api()
                        await scraper.close()
                        state.pop("scraper", None)
                        if api_id and api_hash:
                            state["api_id"] = api_id
                            state["api_hash"] = api_hash
                            await msg.edit_text(
                                f"✅ استخرجت API_ID: `{api_id}`\n"
                                f"⏳ جاري طلب كود تليجرام..."
                            )
                            await self._request_bot_code(message, me_id, state)
                        else:
                            state["step"] = "manual_api_id"
                            await msg.edit_text("❌ فشلت أجيب الـ API. ابعت `API_ID` يدوياً:")
                    else:
                        state["step"] = "manual_api_id"
                        await scraper.close()
                        state.pop("scraper", None)
                        await msg.edit_text("❌ الكود غلط. ابعت `API_ID` يدوياً:")

                elif state["step"] == "manual_api_id":
                    if not text.isdigit():
                        await message.reply("⚠️ الـ `API_ID` لازم يكون أرقام بس يا برو!")
                        return
                    state["api_id"] = int(text)
                    state["step"] = "manual_api_hash"
                    await message.reply("✅ حفظت الـ API_ID.\n🔑 ابعت بقى `API_HASH`:")

                elif state["step"] == "manual_api_hash":
                    state["api_hash"] = text
                    await message.reply("⏳ جاري طلب كود تليجرام...")
                    await self._request_bot_code(message, me_id, state)

                elif state["step"] == "bot_code":
                    msg = await message.reply("⏳ بتأكد من الكود...")
                    try:
                        await state["temp_client"].sign_in(
                            state["phone"], state["phone_code_hash"], cleaned_text
                        )
                        state["step"] = "ask_openrouter"
                        await msg.edit_text(
                            "✅ تسجيل دخول ناجح!\n"
                            "🔑 ابعت مفتاح OpenRouter (أو اكتب `no`):"
                        )
                    except SessionPasswordNeeded:
                        state["step"] = "bot_password"
                        await msg.edit_text("🔐 الحساب عليه 2FA، ابعت الباسورد:")
                    except Exception as e:
                        await msg.edit_text(f"❌ كود غلط أو انتهت صلاحيته: {e}")
                        del self.addai_states[me_id]

                elif state["step"] == "bot_password":
                    msg = await message.reply("⏳ بجرب الباسورد...")
                    try:
                        await state["temp_client"].check_password(text)
                        state["step"] = "ask_openrouter"
                        await msg.edit_text(
                            "✅ 2FA ناجح!\n"
                            "🔑 ابعت مفتاح OpenRouter (أو اكتب `no`):"
                        )
                    except Exception as e:
                        await msg.edit_text(f"❌ باسورد غلط: {e}")
                        del self.addai_states[me_id]

                elif state["step"] == "ask_openrouter":
                    msg = await message.reply("⏳ جاري حفظ الجندي الجديد...")
                    state["openrouter_key"] = (
                        text if text.lower() != "no" else FALLBACK_OPENROUTER_KEY
                    )
                    await self._finalize_login(state["temp_client"], message, me_id, state)

            except Exception as e:
                logger.error(f"❌ [cmd_addai_steps] خطأ: {type(e).__name__}: {e}")
                await message.reply(
                    f"❌ البوت ضرب إيرور: `{e}`\n"
                    f"ابعت `.cancel` وابدأ من أول."
                )
                self.addai_states.pop(me_id, None)

        # ======= GROUP 1: معالج الشات AI =======
        @client.on_message((filters.group | filters.private) & ~is_owner, group=1)
        async def main_chat_handler(c: Client, message: Message):
            bot_id_str = str(c.custom_id)

            try:
                if (bot_id_str in self.typing_users
                        and message.chat.id in self.typing_users[bot_id_str]):
                    uid = getattr(message.from_user, 'id', None)
                    if uid and uid in self.typing_users[bot_id_str][message.chat.id]:
                        del self.typing_users[bot_id_str][message.chat.id][uid]
            except Exception:
                pass

            now = time.time()
            # ====== Anti-Ban: rate limit أعلى (5 ثواني بدل 3) ======
            if now - self.rate_limits.get(bot_id_str, 0) < 5.0:
                return
            self.rate_limits[bot_id_str] = now

            if not message.text:
                return

            sender_user = message.from_user
            if not sender_user:
                return
            if getattr(sender_user, 'is_fake', False):
                return
            if getattr(sender_user, 'is_scam', False):
                return

            bot_config = db.execute(
                "SELECT api_key, prompt FROM bots WHERE id=?",
                (bot_id_str,),
                fetch_one=True
            )
            if not bot_config:
                return

            chat_id_str = str(message.chat.id)
            chat_uname = message.chat.username or ""

            # ====== استيراد نوع الشات وتحديد الخاص أو الجروب ======
            from pyrogram.enums import ChatType
            if message.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
                group_conf = db.execute(
                    "SELECT mode, extra FROM groups WHERE bot_id=? AND (chat_id=? OR LOWER(chat_id)=LOWER(?))",
                    (bot_id_str, chat_id_str, chat_uname),
                    fetch_one=True
                )
                if not group_conf:
                    return
                mode = group_conf["mode"]
                extra = group_conf.get("extra")
            else:
                mode = "all"
                extra = None

            if sender_user.is_bot and mode != "replysuper":
                return
            if (message.reply_to_message
                    and message.reply_to_message.from_user
                    and message.reply_to_message.from_user.is_bot
                    and mode != "replysuper"):
                return

            if mode == "off":
                return

            if mode in ["reply", "replysuper"]:
                if (not message.reply_to_message
                        or not message.reply_to_message.from_user
                        or message.reply_to_message.from_user.id != me_id):
                    return

            elif mode == "mention":
                mentioned = False
                if message.entities:
                    for ent in message.entities:
                        from pyrogram.enums import MessageEntityType
                        if ent.type == MessageEntityType.TEXT_MENTION:
                            if ent.user and ent.user.id == me_id:
                                mentioned = True
                                break
                if not mentioned:
                    return

            elif mode == "random":
                try:
                    chance = int(extra) if extra else 50
                except (ValueError, TypeError):
                    chance = 50
                if random.randint(1, 100) > chance:
                    return

            sender = message.from_user.first_name if message.from_user else "يا برو"
            logger.info(f"📥 [{bot_id_str}] رسالة من {sender} | {message.chat.title} | mode={mode}")

            try:
                await c.read_chat_history(message.chat.id)
            except Exception:
                pass

            # بدل ما البوت يحلل الرسالة فوراً ويهنج، هنرميها في الطابور
            user_id = message.from_user.id if message.from_user else 0
            
            await self.message_queue.put((c, message, bot_id_str, bot_config, sender, user_id))
            logger.info(f"🚦 رسالة {sender} دخلت الطابور. (العدد في الانتظار: {self.message_queue.qsize()})")

if __name__ == "__main__":
    manager = MasterBotManager()
    asyncio.run(manager.start_all())



