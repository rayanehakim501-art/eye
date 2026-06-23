"""
╔══════════════════════════════════════════════════════════════╗
║              Discord Bot — Multipurpose Platform             ║
║         discord.py 2.3+ | Python 3.11+ | Async-first        ║
╚══════════════════════════════════════════════════════════════╝

Setup:
  1. pip install -r requirements.txt
  2. cp .env.example .env  (fill in your values)
  3. python run.py

Features:
  • Interactive Help Center with pagination
  • Moderation suite (warn/kick/ban/mute + automod)
  • Economy system with daily/work/shop/gambling
  • Leveling with rank cards, role rewards
  • Music system with Spotify playlists + YouTube
  • Ticket system with categories/transcripts
  • AI moderation
  • Anti-raid, anti-nuke, anti-spam protection
  • Logging suite
  • Slash commands + hybrid commands
"""

from __future__ import annotations

# ════════════════════════════════════════════════════════════
#  IMPORTS
# ════════════════════════════════════════════════════════════

import os
import re
import io
import sys
import json
import time
import random
import asyncio
import base64
import logging
import sqlite3
import textwrap
import itertools
import functools
from io import BytesIO
from enum import Enum
from pathlib import Path
from typing import (
    Any, Dict, List, Optional, Tuple, Union, 
    TypeVar, Generic, Callable, ClassVar
)
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field

import aiohttp
import discord
import yt_dlp
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

# Optional imports
try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# PyNaCl (voice) detection
try:
    import nacl  # type: ignore
    HAS_PYNACL = True
except Exception:
    HAS_PYNACL = False

# Load environment
load_dotenv()


# ════════════════════════════════════════════════════════════
#  JSON CONFIG LOADER
# ════════════════════════════════════════════════════════════

_CONFIG_PATH = Path(__file__).resolve().parent / "godseye_merged.json"
try:
    with open(_CONFIG_PATH, encoding="utf-8") as _f:
        CONFIG: dict = json.load(_f)
except (FileNotFoundError, json.JSONDecodeError) as _e:
    print(f"WARNING: Could not load {_CONFIG_PATH}: {_e}")
    CONFIG: dict = {}


# ════════════════════════════════════════════════════════════
#  CONFIGURATION
# ════════════════════════════════════════════════════════════

class Config:
    """Centralized configuration with validation."""

    # Required
    DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")

    # Optional APIs
    SPOTIFY_CLIENT_ID: str = os.getenv("SPOTIFY_CLIENT_ID", "")
    SPOTIFY_CLIENT_SECRET: str = os.getenv("SPOTIFY_CLIENT_SECRET", "")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GENIUS_API_KEY: str = os.getenv("GENIUS_API_KEY", "")
    OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "")
    TRANSLATE_API_KEY: str = os.getenv("TRANSLATE_API_KEY", "") # For a translation service like Google Cloud Translate
    NASA_API_KEY: str = os.getenv("NASA_API_KEY", "DEMO_KEY")

    # Lavalink
    LAVALINK_HOST: str = os.getenv("LAVALINK_HOST", "127.0.0.1")
    LAVALINK_PORT: int = int(os.getenv("LAVALINK_PORT", "2333"))
    LAVALINK_PASSWORD: str = os.getenv("LAVALINK_PASSWORD", "youshallnotpass")

    # Bot
    PREFIX: str = os.getenv("PREFIX", CONFIG.get("bot", {}).get("prefix", "!"))
    BOT_NAME: str = CONFIG.get("bot", {}).get("name", "Ryan's Slave")
    _bot_colors = CONFIG.get("bot", {}).get("colors", {})
    COLOR_PRIMARY: int = _bot_colors.get("primary", 0x5865F2)
    COLOR_PREMIUM: int = _bot_colors.get("premium", 0xEB459E)
    COLOR_SUCCESS: int = _bot_colors.get("success", 0x57F287)
    COLOR_WARNING: int = _bot_colors.get("warning", 0xFEE75C)
    COLOR_DANGER: int = _bot_colors.get("danger", 0xED4245)
    COLOR_INFO: int = _bot_colors.get("info", 0x5865F2)
    COLOR_DARK_RED: int = _bot_colors.get("dark_red", 0x8B0000)
    _bot_paths = CONFIG.get("bot", {}).get("paths", {})
    DATA_DIR: Path = Path(_bot_paths.get("data_dir", "./data"))
    LOG_FILE: Path = Path(_bot_paths.get("log_file", "./logs/bot.log"))

    # Unique identity for this bot instance (used for unique activity/status/profile)
    BOT_INSTANCE_SEED: str = os.getenv("BOT_INSTANCE_SEED", "")

    OSINT_USER_AGENT: str = "DiscordBot/1.0"

    @classmethod
    def validate(cls) -> List[str]:
        """Validate required config. Returns list of errors."""
        errors = []
        if not cls.DISCORD_TOKEN or len(cls.DISCORD_TOKEN) < 50:
            errors.append("DISCORD_TOKEN is missing or invalid")
        if cls.DISCORD_TOKEN.count(".") != 2:
            errors.append("DISCORD_TOKEN format appears invalid")
        return errors


    
    @classmethod
    def setup_dirs(cls) -> None:
        cls.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cls.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


Config.setup_dirs()


def is_process_alive(pid: int) -> bool:
    """Check whether a process with the given PID is currently alive (cross-platform)."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x400, False, pid)  # PROCESS_QUERY_INFORMATION
        if not handle:
            return False
        kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


# ════════════════════════════════════════════════════════════
#  LOGGING
# ════════════════════════════════════════════════════════════

def setup_logging() -> logging.Logger:
    """Configure production logging."""
    logger = logging.getLogger("godseye")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    
    # File handler
    file_handler = logging.FileHandler(Config.LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    
    # Console handler
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(
        "\033[36m%(asctime)s\033[0m | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S"
    ))
    
    logger.addHandler(file_handler)
    logger.addHandler(console)
    return logger

log = setup_logging()


# ════════════════════════════════════════════════════════════
#  DESIGN SYSTEM
# ════════════════════════════════════════════════════════════

class Icons:
    """Centralized emoji icons."""
    SUCCESS = "✅"
    ERROR = "❌"
    WARNING = "⚠️"
    INFO = "ℹ️"
    LOADING = "⏳"
    MUSIC = "🎵"
    MOD = "🛡️"
    MONEY = "💰"
    LEVEL = "⭐"
    TICKET = "🎫"
    FIRE = "🔥"
    SPARKLES = "✨"
    CROWN = "👑"
    ROCKET = "🚀"
    GEAR = "⚙️"
    LOCK = "🔒"
    UNLOCK = "🔓"
    SHIELD = "🛡️"
    SWORD = "⚔️"
    HEART = "❤️"
    STAR = "⭐"
    GEM = "💎"
    TIMER = "⏰"
    CHART = "📊"
    BOOK = "📖"
    HOUSE = "🏠"
    USER = "👤"
    USERS = "👥"
    CHANNEL = "💬"
    VOICE = "🔊"
    MICROPHONE = "🎤"
    GLOBE = "🌐"
    KEY = "🔑"
    TROPHY = "🏆"
    DICE = "🎲"
    CARD = "🃏"
    ROBOT = "🤖"
    MAGIC = "🪄"
    PIN = "📌"
    TRASH = "🗑️"
    EDIT = "✏️"
    PLUS = "➕"
    MINUS = "➖"
    SPACE = "🚀"
    SEARCH = "🔍"
    ARROW_RIGHT = "➡️"
    ARROW_LEFT = "⬅️"
    DOUBLE_ARROW_RIGHT = "⏩"
    DOUBLE_ARROW_LEFT = "⏪"
    EYE = "👁️"


def make_bar(current: int, total: int, length: int = 10, filled: str = "█", empty: str = "░") -> str:
    """Create a progress bar string."""
    if total <= 0:
        return empty * length
    filled_count = int(length * current / total)
    filled_count = max(0, min(length, filled_count))
    return filled * filled_count + empty * (length - filled_count)


def fmt_duration(seconds: int) -> str:
    """Format seconds as HH:MM:SS or MM:SS."""
    if seconds < 0:
        return "0:00"
    hours, remainder = divmod(int(seconds), 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def fmt_number(num: int) -> str:
    """Format number with commas."""
    return f"{num:,}"


class EmbedFactory:
    """Consistent embed builder."""
    
    @staticmethod
    def base(title: str, description: str = "", color: int = Config.COLOR_PRIMARY) -> discord.Embed:
        embed = discord.Embed(
            title=f"| {title}",
            description=description,
            color=color,
            timestamp=discord.utils.utcnow()
        )
        embed.set_author(name=Config.BOT_NAME, icon_url="https://cdn.discordapp.com/emojis/1090382346747121664.png")
        return embed
    
    @staticmethod
    def success(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, Config.COLOR_SUCCESS)
    
    @staticmethod
    def error(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, Config.COLOR_DANGER)
    
    @staticmethod
    def warning(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, Config.COLOR_WARNING)
    
    @staticmethod
    def info(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, Config.COLOR_INFO)
    
    @staticmethod
    def premium(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, Config.COLOR_PREMIUM)

    @staticmethod
    def osint(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(f"Report: {title}", description, 0x2b2d31)

    @staticmethod
    def space(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base("Space", f"### {title}\n{description}", 0x0B3D91)

    @staticmethod
    def music(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, 0x1DB954)


# ════════════════════════════════════════════════════════════
#  DATABASE
# ════════════════════════════════════════════════════════════

class Database:
    """Async SQLite database manager."""
    
    def __init__(self, path: Path = Config.DATA_DIR / "godseye.db"):
        self.path = path
        self._lock: Optional[asyncio.Lock] = None
        self._init_db()
    
    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.path) as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            
            CREATE TABLE IF NOT EXISTS playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                tracks TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER NOT NULL,
                track_name TEXT NOT NULL,
                track_url TEXT NOT NULL,
                PRIMARY KEY (user_id, track_url)
            );

            CREATE TABLE IF NOT EXISTS market (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                seller_id INTEGER NOT NULL,
                item_id TEXT NOT NULL,
                price INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS ai_memory (
                user_id INTEGER PRIMARY KEY,
                history TEXT DEFAULT '[]',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS ghost_pings (
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                content TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS daily_stats (
                guild_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                messages INTEGER DEFAULT 0,
                voice_minutes INTEGER DEFAULT 0,
                ai_calls INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, day)
            );

            CREATE TABLE IF NOT EXISTS reputation (
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                points INTEGER DEFAULT 0,
                badges TEXT DEFAULT '[]',
                PRIMARY KEY (user_id, guild_id)
            );

            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_warnings_guild_user 
                ON warnings(guild_id, user_id);
            
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                xp INTEGER DEFAULT 0,
                level INTEGER DEFAULT 0,
                prestige INTEGER DEFAULT 0,
                messages INTEGER DEFAULT 0,
                voice_time INTEGER DEFAULT 0,
                last_xp_time REAL DEFAULT 0,
                multiplier REAL DEFAULT 1.0,
                PRIMARY KEY (user_id, guild_id)
            );
            
            CREATE TABLE IF NOT EXISTS economy (
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                wallet INTEGER DEFAULT 0,
                bank INTEGER DEFAULT 0,
                last_daily REAL DEFAULT 0,
                last_work REAL DEFAULT 0,
                streak INTEGER DEFAULT 0,
                last_streak_time REAL DEFAULT 0,
                inventory TEXT DEFAULT '{}',
                PRIMARY KEY (user_id, guild_id)
            );
            
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                category TEXT DEFAULT 'general',
                priority TEXT DEFAULT 'normal',
                claimed_by INTEGER,
                status TEXT DEFAULT 'open',
                transcript TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                guild_id INTEGER,
                channel_id INTEGER,
                message TEXT NOT NULL,
                trigger_at REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS automod (
                guild_id INTEGER PRIMARY KEY,
                enabled INTEGER DEFAULT 0,
                anti_spam INTEGER DEFAULT 1,
                anti_invite INTEGER DEFAULT 1,
                anti_scam INTEGER DEFAULT 1,
                anti_mention INTEGER DEFAULT 1,
                max_mentions INTEGER DEFAULT 5,
                anti_nuke_enabled INTEGER DEFAULT 0,
                toxicity_threshold REAL DEFAULT 0.7,
                mod_mode TEXT DEFAULT 'balanced',
                log_channel INTEGER
            );
            
            CREATE TABLE IF NOT EXISTS infractions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER,
                type TEXT NOT NULL,
                reason TEXT,
                duration INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS level_rewards (
                guild_id INTEGER NOT NULL,
                level INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, level)
            );
            
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                welcome_channel INTEGER,
                goodbye_channel INTEGER,
                log_channel INTEGER,
                mod_log_channel INTEGER,
                ticket_category INTEGER,
                auto_role INTEGER,
                verification_role INTEGER,
                verification_enabled INTEGER DEFAULT 0,
                dj_role INTEGER,
                prefix TEXT,
                chatbot_enabled INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS giveaways (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                message_id INTEGER,
                host_id INTEGER NOT NULL,
                prize TEXT NOT NULL,
                winners INTEGER DEFAULT 1,
                ends_at REAL NOT NULL,
                status TEXT DEFAULT 'active'
            );
            """)
            # Migration: add columns that may be missing in existing databases
            try:
                db.execute("ALTER TABLE infractions ADD COLUMN moderator_id INTEGER")
            except sqlite3.OperationalError:
                pass  # Column already exists
            try:
                db.execute("ALTER TABLE automod ADD COLUMN anti_nuke_enabled INTEGER DEFAULT 0")
            except sqlite3.OperationalError:
                pass
            try:
                db.execute("ALTER TABLE guild_settings ADD COLUMN chatbot_enabled INTEGER DEFAULT 0")
            except sqlite3.OperationalError:
                pass
            db.executescript("""
            CREATE TABLE IF NOT EXISTS weekly_xp (
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                xp INTEGER DEFAULT 0,
                week TEXT NOT NULL,
                PRIMARY KEY (user_id, guild_id, week)
            );

            CREATE TABLE IF NOT EXISTS auctions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                seller_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                starting_price INTEGER NOT NULL,
                current_bid INTEGER NOT NULL,
                bidder_id INTEGER,
                ends_at REAL NOT NULL,
                status TEXT DEFAULT 'active'
            );

            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                sender_id INTEGER NOT NULL,
                receiver_id INTEGER NOT NULL,
                sender_offer INTEGER NOT NULL,
                receiver_offer INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS heists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                host_id INTEGER NOT NULL,
                pot INTEGER DEFAULT 0,
                participants TEXT DEFAULT '[]',
                status TEXT DEFAULT 'recruiting',
                ends_at REAL NOT NULL
            );
            """)
            db.commit()
    
    @asynccontextmanager
    async def connection(self):
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            try:
                yield db
            finally:
                db.close()
    
    async def execute(self, query: str, params: tuple = ()) -> None:
        async with self.connection() as db:
            db.execute(query, params)
            db.commit()
    
    async def fetch_one(self, query: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        async with self.connection() as db:
            cursor = db.execute(query, params)
            return cursor.fetchone()
    
    async def fetch_all(self, query: str, params: tuple = ()) -> List[sqlite3.Row]:
        async with self.connection() as db:
            cursor = db.execute(query, params)
            return cursor.fetchall()
    
    # Warnings
    async def add_warning(self, guild_id: int, user_id: int, moderator_id: int, reason: str) -> int:
        async with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO warnings (guild_id, user_id, moderator_id, reason) VALUES (?, ?, ?, ?)",
                (guild_id, user_id, moderator_id, reason)
            )
            db.execute(
                "INSERT INTO infractions (guild_id, user_id, type, reason) VALUES (?, ?, ?, ?)",
                (guild_id, user_id, 'warn', reason)
            )
            db.commit()
            return cursor.lastrowid
    
    async def get_warnings(self, guild_id: int, user_id: int) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT * FROM warnings WHERE guild_id = ? AND user_id = ? ORDER BY created_at DESC",
            (guild_id, user_id)
        )
    
    async def get_infractions(self, guild_id: int, user_id: int) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT * FROM infractions WHERE guild_id = ? AND user_id = ? ORDER BY created_at DESC",
            (guild_id, user_id)
        )

    async def clear_warnings(self, guild_id: int, user_id: int) -> int:
        async with self.connection() as db:
            cursor = db.execute(
                "DELETE FROM warnings WHERE guild_id = ? AND user_id = ?",
                (guild_id, user_id)
            )
            db.commit()
            return cursor.rowcount
    
    # Analytics
    async def track_activity(self, guild_id: int, stat_type: str, amount: int = 1):
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        async with self.connection() as db:
            db.execute(f"""
                INSERT INTO daily_stats (guild_id, day, {stat_type}) 
                VALUES (?, ?, ?) 
                ON CONFLICT(guild_id, day) DO UPDATE SET {stat_type} = {stat_type} + ?
            """, (guild_id, day, amount, amount))
            db.commit()

    async def get_analytics(self, guild_id: int, days: int = 7) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT * FROM daily_stats WHERE guild_id = ? ORDER BY day DESC LIMIT ?",
            (guild_id, days)
        )

    # Reputation
    async def adjust_rep(self, user_id: int, guild_id: int, amount: int) -> int:
        async with self.connection() as db:
            db.execute("""
                INSERT INTO reputation (user_id, guild_id, points) VALUES (?, ?, ?)
                ON CONFLICT(user_id, guild_id) DO UPDATE SET points = points + ?
            """, (user_id, guild_id, amount, amount))
            db.commit()
            row = db.execute("SELECT points FROM reputation WHERE user_id = ? AND guild_id = ?", (user_id, guild_id)).fetchone()
            return row["points"]

    async def get_rep(self, user_id: int, guild_id: int) -> sqlite3.Row:
        row = await self.fetch_one("SELECT * FROM reputation WHERE user_id = ? AND guild_id = ?", (user_id, guild_id))
        if not row:
            await self.execute("INSERT INTO reputation (user_id, guild_id) VALUES (?, ?)", (user_id, guild_id))
            return await self.get_rep(user_id, guild_id)
        return row

    async def set_rep(self, user_id: int, guild_id: int, points: int) -> None:
        """Directly set a user's reputation points (admin command)."""
        await self.execute(
            "UPDATE reputation SET points = ? WHERE user_id = ? AND guild_id = ?",
            (points, user_id, guild_id)
        )

    # XP / Leveling
    async def add_xp(self, user_id: int, guild_id: int, amount: int) -> Tuple[int, int, bool]:
        """Add XP and return (new_xp, new_level, leveled_up)."""
        async with self.connection() as db:
            row = db.execute(
                "SELECT xp, level, multiplier FROM users WHERE user_id = ? AND guild_id = ?",
                (user_id, guild_id)
            ).fetchone()
            
            if row is None:
                db.execute(
                    "INSERT INTO users (user_id, guild_id, xp, level, messages) VALUES (?, ?, ?, 0, 1)",
                    (user_id, guild_id, amount)
                )
                db.commit()
                return amount, 0, False
            
            current_xp = row["xp"] + int(amount * row["multiplier"])
            new_level = int((current_xp / 100) ** 0.5)
            old_level = row["level"]
            
            db.execute(
                "UPDATE users SET xp = ?, level = ?, messages = messages + 1 WHERE user_id = ? AND guild_id = ?",
                (current_xp, new_level, user_id, guild_id)
            )
            db.commit()
            return current_xp, new_level, new_level > old_level
    
    async def get_user_data(self, user_id: int, guild_id: int) -> Optional[sqlite3.Row]:
        return await self.fetch_one(
            "SELECT * FROM users WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
    
    async def get_leaderboard(self, guild_id: int, limit: int = 10) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT * FROM users WHERE guild_id = ? ORDER BY xp DESC LIMIT ?",
            (guild_id, limit)
        )

    async def get_wealth_leaderboard(self, guild_id: int, limit: int = 10) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT user_id, (wallet + bank) as total FROM economy WHERE guild_id = ? ORDER BY total DESC LIMIT ?",
            (guild_id, limit)
        )

    async def set_level(self, user_id: int, guild_id: int, level: int) -> None:
        """Directly set a user's level (admin command)."""
        await self.execute(
            "UPDATE users SET level = ? WHERE user_id = ? AND guild_id = ?",
            (level, user_id, guild_id)
        )

    # Economy
    async def get_balance(self, user_id: int, guild_id: int) -> Tuple[int, int]:
        row = await self.fetch_one(
            "SELECT wallet, bank FROM economy WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
        if row is None:
            await self.execute(
                "INSERT INTO economy (user_id, guild_id) VALUES (?, ?)",
                (user_id, guild_id)
            )
            return 0, 0
        return row["wallet"], row["bank"]
    
    async def update_balance(self, user_id: int, guild_id: int, wallet_delta: int = 0, bank_delta: int = 0) -> None:
        wallet, bank = await self.get_balance(user_id, guild_id)
        await self.execute(
            "UPDATE economy SET wallet = ?, bank = ? WHERE user_id = ? AND guild_id = ?",
            (max(0, wallet + wallet_delta), max(0, bank + bank_delta), user_id, guild_id)
        )
    
    async def can_daily(self, user_id: int, guild_id: int) -> bool:
        row = await self.fetch_one(
            "SELECT last_daily FROM economy WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
        if row is None or row["last_daily"] == 0:
            return True
        return time.time() - row["last_daily"] >= 86400
    
    async def claim_daily(self, user_id: int, guild_id: int) -> int:
        amount = random.randint(500, 1500)
        await self.update_balance(user_id, guild_id, wallet_delta=amount)
        await self.execute(
            "UPDATE economy SET last_daily = ? WHERE user_id = ? AND guild_id = ?",
            (time.time(), user_id, guild_id)
        )
        return amount
    
    # Tickets
    async def create_ticket(self, guild_id: int, channel_id: int, user_id: int, category: str, priority: str) -> int:
        async with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO tickets (guild_id, channel_id, user_id, category, priority) VALUES (?, ?, ?, ?, ?)",
                (guild_id, channel_id, user_id, category, priority)
            )
            db.commit()
            return cursor.lastrowid
    
    async def get_ticket(self, channel_id: int) -> Optional[sqlite3.Row]:
        return await self.fetch_one(
            "SELECT * FROM tickets WHERE channel_id = ? AND status = 'open'",
            (channel_id,)
        )
    
    async def close_ticket(self, ticket_id: int, transcript: str) -> None:
        await self.execute(
            "UPDATE tickets SET status = 'closed', closed_at = CURRENT_TIMESTAMP, transcript = ? WHERE id = ?",
            (transcript, ticket_id)
        )
    
    async def claim_ticket(self, ticket_id: int, user_id: int) -> None:
        await self.execute(
            "UPDATE tickets SET claimed_by = ? WHERE id = ?",
            (user_id, ticket_id)
        )
    
    # Reminders
    async def add_reminder(self, user_id: int, guild_id: Optional[int], channel_id: Optional[int], 
                           message: str, trigger_at: float) -> int:
        async with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO reminders (user_id, guild_id, channel_id, message, trigger_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, guild_id, channel_id, message, trigger_at)
            )
            db.commit()
            return cursor.lastrowid
    
    async def get_due_reminders(self) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT * FROM reminders WHERE trigger_at <= ?",
            (time.time(),)
        )
    
    async def delete_reminder(self, reminder_id: int) -> None:
        await self.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
    
    # Guild Settings
    async def get_guild_settings(self, guild_id: int) -> sqlite3.Row:
        row = await self.fetch_one(
            "SELECT * FROM guild_settings WHERE guild_id = ?",
            (guild_id,)
        )
        if row is None:
            await self.execute(
                "INSERT INTO guild_settings (guild_id) VALUES (?)",
                (guild_id,)
            )
            row = await self.fetch_one(
                "SELECT * FROM guild_settings WHERE guild_id = ?",
                (guild_id,)
            )
        return row
    
    async def update_guild_settings(self, guild_id: int, **kwargs) -> None:
        settings = await self.get_guild_settings(guild_id)
        for key, value in kwargs.items():
            if key in settings.keys():
                await self.execute(
                    f"UPDATE guild_settings SET {key} = ? WHERE guild_id = ?",
                    (value, guild_id)
                )
    
    # AutoMod
    async def get_automod_config(self, guild_id: int) -> sqlite3.Row:
        row = await self.fetch_one("SELECT * FROM automod WHERE guild_id = ?", (guild_id,))
        if not row:
            await self.execute("INSERT INTO automod (guild_id) VALUES (?)", (guild_id,))
            return await self.get_automod_config(guild_id)
        return row

    async def get_ai_memory(self, user_id: int) -> List[Dict[str, str]]:
        row = await self.fetch_one("SELECT history FROM ai_memory WHERE user_id = ?", (user_id,))
        return json.loads(row["history"]) if row else []

    async def save_ai_memory(self, user_id: int, history: List[Dict[str, str]]):
        history_json = json.dumps(history[-10:]) # Keep last 10 exchanges
        await self.execute(
            "INSERT INTO ai_memory (user_id, history) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET history = ?",
            (user_id, history_json, history_json)
        )

    async def save_playlist(self, user_id: int, name: str, tracks: List[Dict]):
        await self.execute("INSERT INTO playlists (user_id, name, tracks) VALUES (?, ?, ?)", 
                          (user_id, name, json.dumps(tracks)))

    async def get_user_playlists(self, user_id: int) -> List[sqlite3.Row]:
        return await self.fetch_all("SELECT * FROM playlists WHERE user_id = ?", (user_id,))

    async def log_ghost_ping(self, guild_id: int, channel_id: int, author_id: int, content: str):
        await self.execute(
            "INSERT INTO ghost_pings (guild_id, channel_id, author_id, content) VALUES (?, ?, ?, ?)",
            (guild_id, channel_id, author_id, content)
        )
    
    async def toggle_automod(self, guild_id: int, enabled: bool) -> None:
        await self.execute(
            "UPDATE automod SET enabled = ? WHERE guild_id = ?",
            (1 if enabled else 0, guild_id)
        )

    async def update_automod_setting(self, guild_id: int, setting: str, value: Any) -> None:
        """Update an arbitrary automod column (admin command)."""
        allowed_columns = {"anti_nuke_enabled", "anti_spam", "anti_invite", "anti_scam",
                          "anti_mention", "max_mentions", "toxicity_threshold", "mod_mode", "log_channel"}
        if setting not in allowed_columns:
            return
        await self.execute(
            f"UPDATE automod SET {setting} = ? WHERE guild_id = ?",
            (value, guild_id)
        )

    # Economy inventory helpers
    async def get_inventory(self, user_id: int, guild_id: int) -> dict:
        row = await self.fetch_one(
            "SELECT inventory FROM economy WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
        return json.loads(row["inventory"]) if row and row["inventory"] else {}

    async def update_inventory(self, user_id: int, guild_id: int, inventory: dict) -> None:
        await self.execute(
            "UPDATE economy SET inventory = ? WHERE user_id = ? AND guild_id = ?",
            (json.dumps(inventory), user_id, guild_id)
        )

    # Giveaways
    async def add_giveaway(self, guild_id: int, channel_id: int, message_id: int,
                           host_id: int, prize: str, winners: int, ends_at: float) -> int:
        async with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO giveaways (guild_id, channel_id, message_id, host_id, prize, winners, ends_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (guild_id, channel_id, message_id, host_id, prize, winners, ends_at)
            )
            db.commit()
            return cursor.lastrowid

    async def get_active_giveaways(self) -> List[sqlite3.Row]:
        return await self.fetch_all(
            "SELECT * FROM giveaways WHERE status = 'active' AND ends_at <= ?",
            (time.time(),)
        )

    async def end_giveaway(self, giveaway_id: int) -> None:
        await self.execute(
            "UPDATE giveaways SET status = 'ended' WHERE id = ?",
            (giveaway_id,)
        )


db = Database()


# ════════════════════════════════════════════════════════════
#  COOLDOWNS
# ════════════════════════════════════════════════════════════

class CooldownManager:
    """Per-user command cooldowns."""
    
    def __init__(self):
        self._cooldowns: Dict[Tuple[int, int], float] = {}
    
    def is_on_cooldown(self, user_id: int, command: str, cooldown: float) -> Optional[float]:
        """Check cooldown. Returns remaining seconds if on cooldown."""
        key = (user_id, command)
        now = time.time()
        if key in self._cooldowns:
            remaining = self._cooldowns[key] - now
            if remaining > 0:
                return remaining
        self._cooldowns[key] = now + cooldown
        return None
    
    def reset(self, user_id: int, command: str) -> None:
        key = (user_id, command)
        self._cooldowns.pop(key, None)


cooldowns = CooldownManager()


def cooldown(seconds: float):
    """Decorator for command cooldowns."""
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(ctx: commands.Context, *args, **kwargs):
            cd = cooldowns.is_on_cooldown(ctx.author.id, func.__name__, seconds)
            if cd is not None:
                return await ctx.send(
                    embed=EmbedFactory.warning(
                        "Slow Down!",
                        f"Try again in **{cd:.1f}s**"
                    ),
                    ephemeral=True
                )
            return await func(ctx, *args, **kwargs)
        return wrapper
    return decorator


# ════════════════════════════════════════════════════════════
#  AI SERVICES
# ════════════════════════════════════════════════════════════

class AIService:
    """AI-powered features using Groq."""
    
    def __init__(self):
        self.client = None
        if HAS_GROQ and Config.GROQ_API_KEY:
            try:
                self.client = Groq(api_key=Config.GROQ_API_KEY)
            except Exception as e:
                log.error(f"Failed to initialize Groq: {e}")
    
    @property
    def available(self) -> bool:
        return self.client is not None
    
    async def moderate_content(self, content: str) -> Dict[str, Any]:
        """AI moderation with confidence score."""
        if not self.available:
            return {"verdict": "SAFE", "confidence": 0.0, "reason": "AI unavailable"}
        
        try:
            config = await db.get_automod_config(guild_id=0) # Generic placeholder for logic
            response = await asyncio.to_thread(
                self.client.chat.completions.create,
                model="llama-3.1-8b-instant",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a Discord moderation AI. Analyze messages for: "
                            "toxicity, harassment, hate speech, threats, NSFW, racism, scams. "
                            "Respond ONLY in JSON: {\"verdict\": \"SAFE|WARN|DELETE|TIMEOUT|BAN\", "
                            "\"confidence\": 0.0-1.0, \"reason\": \"brief explanation\"}"
                        )
                    },
                    {"role": "user", "content": content}
                ],
                temperature=0,
                max_tokens=100
            )
            text = response.choices[0].message.content.strip()
            match = re.search(r'\{[^}]+\}', text)
            if match:
                return json.loads(match.group())
            return {"verdict": "SAFE", "confidence": 0.0, "reason": "Parse error"}
        except Exception as e:
            log.error(f"AI moderation error: {e}")
            return {"verdict": "SAFE", "confidence": 0.0, "reason": str(e)}
    
    async def chat(self, prompt: str, system: str = None, user_id: int = None) -> str:
        if not self.available:
            return "❌ AI service is unavailable. Set GROQ_API_KEY in .env"
        
        try:
            messages = [{"role": "system", "content": system or "You are a helpful Discord bot."}]
            
            if user_id:
                history = await db.get_ai_memory(user_id)
                messages.extend(history)
            
            messages.append({"role": "user", "content": prompt})
            
            response = await asyncio.to_thread(
                self.client.chat.completions.create,
                model="llama-3.1-70b-versatile",
                messages=messages,
                temperature=0.7
            )
            answer = response.choices[0].message.content
            
            if user_id:
                messages.append({"role": "assistant", "content": answer})
                await db.save_ai_memory(user_id, messages[1:]) # Skip system for storage
                
            return answer
        except Exception as e:
            return f"❌ AI Error: {e}"

    async def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        prompt = f"Analyze sentiment and emotional tone of this text. Return JSON: {{'score': -1.0 to 1.0, 'label': 'string'}}. Text: {text}"
        res = await self.chat(prompt, system="You are a linguistic analyst.")
        try:
            return json.loads(re.search(r'\{.*\}', res, re.DOTALL).group())
        except:
            return {"score": 0, "label": "Neutral"}

    async def summarize_ticket(self, transcript: str) -> str:
        prompt = f"Summarize this support ticket transcript into key issues and resolutions:\n\n{transcript}"
        return await self.chat(prompt, system="You are a senior support manager.")

    async def detect_ai_content(self, text: str) -> str:
        prompt = f"Assess if this text was likely generated by an AI. Provide a confidence percentage and reasoning.\n\nText: {text}"
        return await self.chat(prompt, system="You are an AI forensics expert.")

    async def rewrite_text(self, text: str, style: str = "professional") -> str:
        prompt = f"Rewrite this text in a {style} style while preserving meaning:\n\n{text}"
        return await self.chat(prompt, system="You are a world-class editor.")

    async def generate_lore(self, guild_name: str, active_users: List[str], channels: List[str]) -> str:
        prompt = (
            f"Generate a humorous, epic, and slightly mysterious 'Server Lore' story for a Discord server named '{guild_name}'. "
            f"Mention these legendary heroes (active users): {', '.join(active_users)}. "
            f"Mention these sacred lands (channels): {', '.join(channels)}. "
            "Keep it under 1500 characters."
        )
        return await self.chat(prompt, system="You are an ancient chronicles teller.")

    async def profile_user(self, username: str, stats: dict) -> str:
        prompt = (
            f"Create a psychological profile for a user named '{username}' based on these Discord statistics: {stats}. "
            "Analyze their personality, role in the community, and helpfulness. Be witty and insightful."
        )
        return await self.chat(prompt, system="You are an expert user psychologist.")

    async def audit_guild(self, audit_data: dict) -> str:
        prompt = f"Perform a professional security and organizational audit for this Discord server data: {audit_data}. Provide grades and specific advice."
        return await self.chat(prompt, system="You are an enterprise server security auditor.")


ai = AIService()


class SpotifyService:
    """Spotify API integration."""
    
    def __init__(self):
        self._token = None
        self._expiry = 0
    
    @property
    def available(self) -> bool:
        return bool(Config.SPOTIFY_CLIENT_ID and Config.SPOTIFY_CLIENT_SECRET)
    
    async def get_token(self) -> Optional[str]:
        if self._token and time.time() < self._expiry - 60:
            return self._token
        
        if not self.available:
            return None
        
        creds = base64.b64encode(
            f"{Config.SPOTIFY_CLIENT_ID}:{Config.SPOTIFY_CLIENT_SECRET}".encode()
        ).decode()
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    "https://accounts.spotify.com/api/token",
                    headers={"Authorization": f"Basic {creds}"},
                    data={"grant_type": "client_credentials"}
                ) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()
                    self._token = data["access_token"]
                    self._expiry = time.time() + data["expires_in"]
                    return self._token
        except Exception as e:
            log.error(f"Spotify token error: {e}")
            return None
    
    async def get_track_info(self, track_id: str) -> Optional[Dict[str, str]]:
        """Get info for a single Spotify track."""
        token = await self.get_token()
        if not token:
            return None
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"https://api.spotify.com/v1/tracks/{track_id}",
                    headers={"Authorization": f"Bearer {token}"}
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        artist = data["artists"][0]["name"] if data.get("artists") else ""
                        return {"title": data["name"], "query": f"{data['name']} {artist}".strip()}
        except Exception as e:
            log.error(f"Spotify track error: {e}")
        return None

    async def get_album_info(self, album_id: str) -> Optional[Dict[str, Any]]:
        """Get info for a single Spotify album."""
        token = await self.get_token()
        if not token:
            return None
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"https://api.spotify.com/v1/albums/{album_id}",
                    headers={"Authorization": f"Bearer {token}"}
                ) as resp:
                    if resp.status == 200:
                        return await resp.json()
        except Exception as e:
            log.error(f"Spotify album error: {e}")
        return None

    async def get_album_tracks(self, album_id: str) -> List[Dict[str, str]]:
        """Get all tracks from a Spotify album."""
        token = await self.get_token()
        if not token:
            return []
        
        tracks = []
        url = f"https://api.spotify.com/v1/albums/{album_id}/tracks?limit=50"
        
        try:
            async with aiohttp.ClientSession() as session:
                while url:
                    async with session.get(url, headers={"Authorization": f"Bearer {token}"}) as resp:
                        if resp.status != 200:
                            break
                        data = await resp.json()
                    
                    for track in data.get("items", []):
                        artist = track["artists"][0]["name"] if track.get("artists") else ""
                        tracks.append({
                            "title": f"{track['name']} by {artist}" if artist else track['name'],
                            "query": f"{track['name']} {artist}".strip(),
                        })
                    url = data.get("next")
        except Exception as e:
            log.error(f"Spotify album tracks error: {e}")
        return tracks

    async def get_playlist_tracks(self, playlist_id: str) -> List[Dict[str, str]]:
        """Get all tracks from a playlist."""
        token = await self.get_token()
        if not token:
            return []
        
        tracks = []
        # Removing 'fields' filter to ensure compatibility with all playlist types (collaborative, mixed, etc.)
        url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks?limit=100"
        
        try:
            async with aiohttp.ClientSession() as session:
                while url and len(tracks) < 1000: # Safety limit for very large playlists
                    async with session.get(
                        url, 
                        headers={"Authorization": f"Bearer {token}"}
                    ) as resp:
                        if resp.status != 200:
                            break
                        data = await resp.json()
                    
                    for item in data.get("items", []):
                        track = item.get("track")
                        # Collaborative playlists can contain 'null' tracks or episodes
                        if not track or not track.get("name"):
                            continue
                            
                        if track.get("type") == "track":
                            artist = track["artists"][0]["name"] if track.get("artists") else ""
                            tracks.append(
                                {
                                    "title": f"{track['name']} by {artist}" if artist else track["name"],
                                    "query": f"{track['name']} {artist}".strip(),
                                }
                            )
                    url = data.get("next")
        except Exception as e:
            log.error(f"Spotify tracks error: {e}")
        
        return tracks


spotify = SpotifyService()


# ════════════════════════════════════════════════════════════
#  XP / LEVELING
# ════════════════════════════════════════════════════════════

def xp_for_level(level: int) -> int:
    return int(100 * (level ** 2))

def level_from_xp(xp: int) -> int:
    return int((xp / 100) ** 0.5)

def xp_progress_in_level(xp: int) -> Tuple[int, int, float]:
    level = level_from_xp(xp)
    current_level_xp = xp_for_level(level)
    next_level_xp = xp_for_level(level + 1)
    progress = xp - current_level_xp
    needed = next_level_xp - current_level_xp
    percentage = progress / needed if needed > 0 else 0
    return progress, needed, percentage


# ════════════════════════════════════════════════════════════
#  UI COMPONENTS
# ════════════════════════════════════════════════════════════

class PaginatorView(discord.ui.View):
    """Elegant pagination system."""
    
    def __init__(self, pages: List[discord.Embed], user_id: int, timeout: float = 180.0):
        super().__init__(timeout=timeout)
        self.pages = pages
        self.user_id = user_id
        self.current = 0
        self._update_buttons()
    
    def _update_buttons(self):
        self.first_page.disabled = self.current == 0
        self.prev_page.disabled = self.current == 0
        self.next_page.disabled = self.current == len(self.pages) - 1
        self.last_page.disabled = self.current == len(self.pages) - 1
        self.page_counter.label = f"Page {self.current + 1} / {len(self.pages)}"
    
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This isn't your menu!", ephemeral=True)
            return False
        return True
    
    @discord.ui.button(emoji=Icons.DOUBLE_ARROW_LEFT, style=discord.ButtonStyle.secondary)
    async def first_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current = 0
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current], view=self)
    
    @discord.ui.button(emoji=Icons.ARROW_LEFT, style=discord.ButtonStyle.primary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current = max(0, self.current - 1)
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current], view=self)
    
    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def page_counter(self, interaction: discord.Interaction, button: discord.ui.Button):
        pass
    
    @discord.ui.button(emoji=Icons.ARROW_RIGHT, style=discord.ButtonStyle.primary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current = min(len(self.pages) - 1, self.current + 1)
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current], view=self)
    
    @discord.ui.button(emoji=Icons.DOUBLE_ARROW_RIGHT, style=discord.ButtonStyle.secondary)
    async def last_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current = len(self.pages) - 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current], view=self)
    
    @discord.ui.button(emoji=Icons.TRASH, style=discord.ButtonStyle.danger)
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()
        self.stop()


# ════════════════════════════════════════════════════════════
#  MUSIC SYSTEM
# ════════════════════════════════════════════════════════════

@dataclass
class Song:
    title: str
    url: str
    webpage: str
    duration: int
    thumbnail: Optional[str]
    uploader: str
    requester: int
    query: Optional[str] = None
    source: str = "youtube"
    

FFMPEG_EFFECTS = CONFIG.get("ffmpeg_effects", {
    "bassboost": "equalizer=f=40:width_type=h:width=50:g=10",
    "nightcore": "asetrate=44100*1.25,atempo=1.06",
    "karaoke": "stereotools=mlev=0.03"
})

class MusicPlayer:
    def __init__(self, guild_id: int):
        self.guild_id = guild_id
        self.queue: List[Song] = []
        self.history: List[Song] = []
        self.current: Optional[Song] = None
        self.voice_client: Optional[discord.VoiceClient] = None
        self.loop_mode: str = "off"
        self.shuffle: bool = False
        self.volume: float = 1.0
        self.text_channel: Optional[discord.TextChannel] = None
        self.player_message: Optional[discord.Message] = None
        self.paused: bool = False
        self.filters: List[str] = []
        self.autoplay: bool = False
        self.persist_queue: bool = True
    
    def is_playing(self) -> bool:
        return self.voice_client is not None and self.voice_client.is_playing()

    def add_song(self, song: Song) -> int:
        self.queue.append(song)
        return len(self.queue)

    def get_ffmpeg_args(self) -> dict:
        options = ffmpeg_options.copy()
        if self.filters:
            filter_str = ",".join(self.filters)
            options['options'] += f' -af "{filter_str}"'
        return options


ydl_options = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'nocheckcertificate': True,
}

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}


class MusicControls(discord.ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=None)
        self.guild_id = guild_id
    
    def _get_player(self):
        return bot.players.get(self.guild_id)
    
    async def _update_panel(self, interaction: discord.Interaction):
        player = self._get_player()
        if player and player.current:
            try:
                embed = build_now_playing_embed(player)
                await interaction.message.edit(embed=embed, view=self)
            except:
                pass
    
    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary, row=0)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if not player or not player.current:
            return await interaction.response.send_message("Nothing playing!", ephemeral=True)
        if player.voice_client:
            player.voice_client.stop()
        await interaction.response.defer()
    
    @discord.ui.button(emoji="⏯️", style=discord.ButtonStyle.primary, row=0)
    async def pause_resume(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if not player or not player.voice_client:
            return await interaction.response.send_message("Not connected!", ephemeral=True)
        
        if player.voice_client.is_paused():
            player.voice_client.resume()
            player.paused = False
            button.emoji = "⏸️"
        elif player.voice_client.is_playing():
            player.voice_client.pause()
            player.paused = True
            button.emoji = "▶️"
        else:
            return await interaction.response.send_message("Nothing playing!", ephemeral=True)
        
        await interaction.response.edit_message(view=self)
    
    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary, row=0)
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if player and player.voice_client:
            player.voice_client.stop()
            await interaction.response.send_message("⏭️ Skipped!", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing to skip!", ephemeral=True)
    
    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger, row=0)
    async def stop(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if player:
            player.queue.clear()
            if player.voice_client:
                await player.voice_client.disconnect()
                player.voice_client = None
            player.current = None
        await interaction.response.send_message("⏹️ Stopped", ephemeral=True)
    
    @discord.ui.button(emoji="🔁", style=discord.ButtonStyle.secondary, row=1)
    async def loop(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if not player:
            return
        modes = ["off", "song", "queue"]
        idx = (modes.index(player.loop_mode) + 1) % 3
        player.loop_mode = modes[idx]
        emojis = {"off": "➡️", "song": "🔂", "queue": "🔁"}
        button.emoji = emojis[player.loop_mode]
        await interaction.response.edit_message(view=self)
    
    @discord.ui.button(emoji="🔀", style=discord.ButtonStyle.secondary, row=1)
    async def shuffle(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if not player:
            return
        player.shuffle = not player.shuffle
        if player.shuffle and len(player.queue) > 1:
            random.shuffle(player.queue)
        button.style = discord.ButtonStyle.success if player.shuffle else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
    
    @discord.ui.button(label="🔉", style=discord.ButtonStyle.secondary, row=1)
    async def vol_down(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if player:
            player.volume = max(0.0, player.volume - 0.1)
            if player.voice_client and player.voice_client.source:
                player.voice_client.source.volume = player.volume
        await interaction.response.defer()
        await self._update_panel(interaction)
    
    @discord.ui.button(label="🔊", style=discord.ButtonStyle.secondary, row=1)
    async def vol_up(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if player:
            player.volume = min(2.0, player.volume + 0.1)
            if player.voice_client and player.voice_client.source:
                player.voice_client.source.volume = player.volume
        await interaction.response.defer()
        await self._update_panel(interaction)
    
    @discord.ui.button(emoji="📜", style=discord.ButtonStyle.primary, row=2)
    async def queue_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if not player or not player.queue:
            return await interaction.response.send_message("Queue is empty!", ephemeral=True)
        items = "\n".join(f"`{i+1}.` {s.title}" for i, s in enumerate(player.queue[:10]))
        if len(player.queue) > 10:
            items += f"\n...and {len(player.queue) - 10} more"
        embed = EmbedFactory.music(f"Queue ({len(player.queue)} songs)", items)
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @discord.ui.button(emoji=Icons.TRASH, style=discord.ButtonStyle.danger, row=2)
    async def clear_queue(self, interaction: discord.Interaction, button: discord.ui.Button):
        player = self._get_player()
        if not player:
            return await interaction.response.send_message("No music player active.", ephemeral=True)
        if not player.queue:
            return await interaction.response.send_message("Queue is already empty!", ephemeral=True)
        if player:
            count = len(player.queue)
            player.queue.clear()
            await interaction.response.send_message(f"🗑️ Cleared {count} songs", ephemeral=True)


def build_now_playing_embed(player: MusicPlayer) -> discord.Embed:
    if not player.current:
        return EmbedFactory.music("Nothing Playing", "Use `/play` to start the party!")
    
    song = player.current
    pct = 0.3 if player.voice_client and player.voice_client.is_playing() else 0
    progress = int(song.duration * pct)

    bar = make_bar(int(pct * 100), 100, 14, "▰", "▱")
    loop_emojis = {"off": "➡️", "song": "🔂", "queue": "🔁"}
    
    description = (
        f"### [{song.title}]({song.webpage})\n"
        f"╠ {Icons.MICROPHONE} **{song.uploader}**\n"
        f"╠ {Icons.TIMER} `{fmt_duration(progress)}` {bar} `{fmt_duration(song.duration)}`\n"
        f"╚ {Icons.MUSIC} Volume: `{int(player.volume * 100)}%` | Loop: {loop_emojis[player.loop_mode]} | Shuffle: {'🟢' if player.shuffle else '🔴'}"
    )

    embed = EmbedFactory.music("Now Playing", description)
    if song.thumbnail:
        embed.set_thumbnail(url=song.thumbnail)
    
    if player.queue:
        next_songs = "\n".join(f"`{i+1}.` {s.title[:40]}" for i, s in enumerate(player.queue[:3]))
        if len(player.queue) > 3:
            next_songs += f"\n*...+{len(player.queue) - 3} more*"
        embed.add_field(name=f"📜 Up Next", value=next_songs, inline=False)
    
    return embed


# ════════════════════════════════════════════════════════════
#  TICKET SYSTEM
# ════════════════════════════════════════════════════════════

TICKET_CATEGORIES = CONFIG.get("ticket_categories", {
    "general": {"label": "General Support", "emoji": "💬", "description": "General questions and help"},
    "report": {"label": "Report User", "emoji": "🚨", "description": "Report a user or incident"},
    "partnership": {"label": "Partnership", "emoji": "🤝", "description": "Business inquiries"},
    "bug": {"label": "Bug Report", "emoji": "🐛", "description": "Report a bot bug"},
    "other": {"label": "Other", "emoji": "📋", "description": "Something else"},
})


class TicketCategoryView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.value: Optional[str] = None
    
    @discord.ui.select(
        placeholder="Select a ticket category...",
        options=[
            discord.SelectOption(
                label=data["label"],
                description=data["description"][:100],
                value=key,
                emoji=data["emoji"]
            )
            for key, data in TICKET_CATEGORIES.items()
        ]
    )
    async def category_select(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.value = select.values[0]
        self.stop()
        await interaction.response.defer()


class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="Claim", emoji="✋", style=discord.ButtonStyle.success, custom_id="ticket_claim")
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.manage_channels:
            return await interaction.response.send_message("Staff only!", ephemeral=True)
        
        ticket = await db.get_ticket(interaction.channel.id)
        if not ticket:
            return await interaction.response.send_message("Not a ticket channel.", ephemeral=True)
        
        await db.claim_ticket(ticket["id"], interaction.user.id)
        embed = EmbedFactory.success("Ticket Claimed", f"This ticket is now handled by {interaction.user.mention}")
        await interaction.response.send_message(embed=embed)
    
    @discord.ui.button(label="Add User", emoji="➕", style=discord.ButtonStyle.secondary, custom_id="ticket_add")
    async def add_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.manage_channels:
            return await interaction.response.send_message("Staff only!", ephemeral=True)
        await interaction.response.send_modal(AddUserModal())
    
    @discord.ui.button(label="Close", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="ticket_close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        ticket = await db.get_ticket(interaction.channel.id)
        if not ticket:
            return await interaction.response.send_message("Not a ticket channel.", ephemeral=True)
        
        await interaction.response.defer()
        
        messages = []
        async for msg in interaction.channel.history(limit=500, oldest_first=True):
            messages.append(f"[{msg.created_at.strftime('%Y-%m-%d %H:%M')}] {msg.author}: {msg.content}")
        
        transcript = "\n".join(messages)
        
        try:
            user = await bot.fetch_user(ticket["user_id"])
            if messages:
                file = discord.File(BytesIO(transcript.encode()), filename=f"ticket-{ticket['id']}.txt")
                await user.send(f"📋 Your ticket transcript (ID: {ticket['id']}):", file=file)
        except:
            pass
        
        await db.close_ticket(ticket["id"], transcript[:5000])
        
        embed = EmbedFactory.info("Closing Ticket", "This channel will be deleted in 5 seconds...")
        await interaction.followup.send(embed=embed)
        await asyncio.sleep(5)
        
        with suppress(discord.NotFound, discord.Forbidden):
            await interaction.channel.delete()


class AddUserModal(discord.ui.Modal, title="Add User to Ticket"):
    user_id = discord.ui.TextInput(label="User ID", placeholder="Enter the user's ID...")
    
    async def on_submit(self, interaction: discord.Interaction):
        try:
            user = await bot.fetch_user(int(self.user_id.value))
            await interaction.channel.set_permissions(
                user, view_channel=True, send_messages=True, read_message_history=True
            )
            await interaction.response.send_message(f"✅ Added {user.mention} to the ticket.")
        except ValueError:
            await interaction.response.send_message("❌ Invalid user ID.", ephemeral=True)
        except discord.NotFound:
            await interaction.response.send_message("❌ User not found.", ephemeral=True)


class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(
        label="Open Ticket",
        emoji="🎫",
        style=discord.ButtonStyle.primary,
        custom_id="create_ticket"
    )
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = TicketCategoryView()
        embed = EmbedFactory.base(
            "Select Category",
            "Choose the category that best fits your issue."
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        await view.wait()
        
        if not view.value:
            return
        
        await self._create_ticket_channel(interaction, view.value)
    
    async def _create_ticket_channel(self, interaction: discord.Interaction, category: str):
        guild = interaction.guild
        user = interaction.user
        
        existing = await db.fetch_one(
            "SELECT * FROM tickets WHERE user_id = ? AND guild_id = ? AND status = 'open'",
            (user.id, guild.id)
        )
        if existing:
            try:
                return await interaction.followup.send(
                    f"❌ You already have an open ticket: <#{existing['channel_id']}>",
                    ephemeral=True
                )
            except:
                return
        
        category_data = TICKET_CATEGORIES[category]
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }
        
        staff_role = discord.utils.get(guild.roles, name="Staff")
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        
        try:
            channel = await guild.create_text_channel(
                f"ticket-{user.name}-{category[:4]}",
                overwrites=overwrites,
                topic=f"Ticket by {user} | Category: {category_data['label']}"
            )
        except discord.Forbidden:
            return await interaction.followup.send("❌ I don't have permission to create channels.", ephemeral=True)
        
        await db.create_ticket(guild.id, channel.id, user.id, category, "normal")
        
        embed = EmbedFactory.base(
            f"{category_data['emoji']} {category_data['label']}",
            f"Welcome {user.mention}!\n\n"
            f"A staff member will assist you shortly. Please describe your issue in detail.\n\n"
            f"{Icons.INFO} **Tip:** Use the buttons below to manage this ticket."
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"Ticket ID: {channel.id}")
        
        await channel.send(embed=embed, view=TicketControlView())
        await interaction.followup.send(f"✅ Ticket created: {channel.mention}", ephemeral=True)


# ════════════════════════════════════════════════════════════
#  HELP SYSTEM
# ════════════════════════════════════════════════════════════

COMMANDS_DATA = CONFIG.get("commands", {})


class HelpCategorySelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=data["title"],
                description=data["description"][:50],
                value=key,
                emoji=data["title"].split()[0]
            )
            for key, data in COMMANDS_DATA.items()
        ]
        super().__init__(placeholder="📚 Select a category...", options=options, row=0)
    
    async def callback(self, interaction: discord.Interaction):
        await self.view.show_category(interaction, self.values[0])


class HelpView(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=180)
        self.user_id = user_id
        self.current_page = "home"
        self.add_item(HelpCategorySelect())
    
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This isn't your menu!", ephemeral=True)
            return False
        return True
    
    def build_home_embed(self) -> discord.Embed:
        embed = discord.Embed(
            title=f"{Icons.EYE} {Config.BOT_NAME} — Help Center",
            description=(
                "Welcome to the **help center**!\n\n"
                "Use the dropdown below to browse categories."
            ),
            color=Config.COLOR_PRIMARY,
            timestamp=discord.utils.utcnow()
        )
        
        categories_per_row = ""
        for key, data in COMMANDS_DATA.items():
            cmd_count = len(data["commands"])
            categories_per_row += f"{data['title']} • **{cmd_count}** commands\n"
        
        embed.add_field(
            name="📂 Categories",
            value=categories_per_row,
            inline=False
        )
        
        embed.set_footer(text=f"{Config.BOT_NAME} • {Config.PREFIX}help for this menu")
        return embed
    
    def build_category_embed(self, category: str) -> discord.Embed:
        data = COMMANDS_DATA[category]
        embed = discord.Embed(
            title=data["title"],
            description=data["description"],
            color=Config.COLOR_PRIMARY,
            timestamp=discord.utils.utcnow()
        )

        lines = [
            f"`{Config.PREFIX}{cmd['name']}` — {cmd['description']} ({Icons.LOCK} {cmd['perms']})"
            for cmd in data["commands"]
        ]

        chunks = []
        current_chunk = []
        for line in lines:
            if not current_chunk:
                current_chunk.append(line)
                continue
            joined = "\n".join(current_chunk + [line])
            if len(joined) > 950:
                chunks.append("\n".join(current_chunk))
                current_chunk = [line]
            else:
                current_chunk.append(line)
        if current_chunk:
            chunks.append("\n".join(current_chunk))

        for idx, chunk in enumerate(chunks, start=1):
            embed.add_field(
                name=f"Commands {idx}/{len(chunks)}",
                value=chunk,
                inline=False
            )

        embed.set_footer(text=f"📂 {data['title']} • {len(data['commands'])} commands")
        return embed
    
    async def show_category(self, interaction: discord.Interaction, category: str):
        self.current_page = category
        embed = self.build_category_embed(category)
        await interaction.response.edit_message(embed=embed, view=self)
    
    @discord.ui.button(emoji="🏠", style=discord.ButtonStyle.primary, row=1)
    async def home(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = "home"
        await interaction.response.edit_message(embed=self.build_home_embed(), view=self)
    
    @discord.ui.button(emoji=Icons.TRASH, style=discord.ButtonStyle.danger, row=1)
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()
        self.stop()


# ════════════════════════════════════════════════════════════
#  ANTI-RAID
# ════════════════════════════════════════════════════════════

class RaidTracker:
    def __init__(self):
        self.joins: Dict[int, List[float]] = {}
    
    def add_join(self, guild_id: int):
        now = time.time()
        self.joins.setdefault(guild_id, []).append(now)
        self.joins[guild_id] = [t for t in self.joins[guild_id] if now - t < 30]
    
    def is_raiding(self, guild_id: int) -> Tuple[bool, int]:
        joins = self.joins.get(guild_id, [])
        return len(joins) >= 5, len(joins)


raid_tracker = RaidTracker()


# ════════════════════════════════════════════════════════════
#  MAIN BOT
# ════════════════════════════════════════════════════════════

class GodsEyeBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(
            command_prefix=Config.PREFIX,
            intents=intents,
            help_command=None,
            case_insensitive=True,
            strip_after_prefix=True,
        )
        self.start_time = time.time()
        self.players: Dict[int, MusicPlayer] = {}
        self.spam_cooldowns: Dict[Tuple[int, int], List[float]] = {}
        self.xp_cooldowns: Dict[Tuple[int, int], List[float]] = {}
        self.dm_tunnels: Dict[int, int] = {} # channel_id: user_id
        self.hangman_games: Dict[int, HangmanGame] = {}
        self.fasttype_games: Dict[int, FastTypeGame] = {}
        self.user_to_channel: Dict[int, int] = {} # user_id: channel_id
        # message debounce map to avoid duplicate processing by multiple listeners
        self._processed_messages: Dict[int, float] = {}
    
    async def setup_hook(self):
        log.info("Setting up bot...")
        
        # Register persistent views
        self.add_view(TicketPanelView())
        self.add_view(TicketControlView())
        self.tree.on_error = self.on_tree_error
        
        # Sync commands
        await self.add_cog(NASACommands(self))
        try:
            synced = await self.tree.sync()
            log.info(f"Synced {len(synced)} slash commands")
        except Exception as e:
            log.error(f"Failed to sync commands: {e}")
        
        # Start background tasks
        self.reminder_task.start()
        self.status_task.start()
        self.voice_check_task.start()
        self.giveaway_task.start() #
        
        log.info("Bot setup complete")
    
    async def on_ready(self):
        log.info(f"Bot ready: {self.user} (ID: {self.user.id})")
        log.info(f"Connected to {len(self.guilds)} guilds")
        
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name=f"over {len(self.guilds)} servers"
            ),
            status=discord.Status.dnd
        )
    
    @tasks.loop(seconds=60) # Dynamic activity rotation
    async def status_task(self):
        """Rotates bot activity every minute for a dynamic presence."""
        total_users = sum(g.member_count for g in self.guilds)
        statuses = CONFIG.get("bot", {}).get("status_rotation", [
            {"type": "watching", "text": "over the server"},
            {"type": "watching", "text": f"over {len(self.guilds)} servers"},
            {"type": "listening", "text": "to music"},
            {"type": "listening", "text": "to commands"},
            {"type": "playing", "text": "with bots"},
            {"type": "playing", "text": f"with {total_users} users"},
            {"type": "watching", "text": "chat activity"},
            {"type": "listening", "text": "to reports"},
            {"type": "playing", "text": "Discord"},
            {"type": "watching", "text": "for !help"},
        ])
        choice = random.choice(statuses)
        stype = choice["type"]
        text = choice["text"].replace("{guilds}", str(len(self.guilds))).replace("{users}", str(total_users))
        try:
            if stype == "playing":
                activity = discord.Game(name=text)
            else:
                activity = discord.Activity(
                    type=getattr(discord.ActivityType, stype),
                    name=text
                )
            await self.change_presence(activity=activity)
        except:
            pass
    
    @status_task.before_loop
    async def before_status(self):
        await self.wait_until_ready()
    
    @tasks.loop(seconds=30)
    async def reminder_task(self):
        try:
            reminders = await db.get_due_reminders()
            for reminder in reminders:
                try:
                    user = await self.fetch_user(reminder["user_id"])
                    embed = EmbedFactory.base(
                        f"{Icons.TIMER} Reminder",
                        reminder["message"]
                    )
                    await user.send(embed=embed)
                except discord.Forbidden:
                    pass
                except Exception as e:
                    log.error(f"Reminder error: {e}")
                finally:
                    await db.delete_reminder(reminder["id"])
        except Exception as e:
            log.error(f"Reminder loop error: {e}")
    
    @reminder_task.before_loop
    async def before_reminder(self):
        await self.wait_until_ready()

    @tasks.loop(minutes=2)
    async def voice_check_task(self):
        """Auto-disconnect if alone."""
        for guild_id, player in list(self.players.items()):
            if player.voice_client and player.voice_client.is_connected():
                # Check if only the bot is in the channel
                if len(player.voice_client.channel.members) == 1:
                    if player.is_playing() or player.paused: continue # Don't disconnect if playing or paused
                    await player.voice_client.disconnect()
                    if player.text_channel:
                        await player.text_channel.send(embed=EmbedFactory.info("Auto-Disconnect", "Left the voice channel as I was left alone."))
                    self.players.pop(guild_id, None)

    @voice_check_task.before_loop
    async def before_voice_check(self):
        await self.wait_until_ready()

    @tasks.loop(seconds=30)
    async def giveaway_task(self):
        try:
            giveaways = await db.get_active_giveaways()
            for gw in giveaways:
                await self._end_giveaway(gw)
        except Exception as e:
            log.error(f"Giveaway loop error: {e}")

    @giveaway_task.before_loop
    async def before_giveaway(self):
        await self.wait_until_ready()

    async def _end_giveaway(self, gw: sqlite3.Row):
        if not gw: return
        await db.end_giveaway(gw["id"]) # 
        try:
            channel = self.get_channel(gw["channel_id"])
            if not channel:
                return
            msg = await channel.fetch_message(gw["message_id"])
            reaction = discord.utils.get(msg.reactions, emoji="🎉")
            users = [u async for u in reaction.users() if not u.bot] if reaction else []

            if not users:
                await channel.send(embed=EmbedFactory.warning(
                    "Giveaway Ended",
                    f"No one entered the giveaway for **{gw['prize']}**."
                ))
                return

            winners_count = min(gw["winners"], len(users))
            winners = random.sample(users, winners_count)
            winners_mention = ", ".join(w.mention for w in winners)
            await channel.send(embed=EmbedFactory.success(
                "🎉 Giveaway Winner!",
                f"Congratulations {winners_mention}! You won **{gw['prize']}**!\n"
                f"Hosted by <@{gw['host_id']}>"
            ))
        except Exception as e:
            log.error(f"Error ending giveaway {gw['id']}: {e}")

    async def on_tree_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Global error handler for slash commands."""
        if isinstance(error, app_commands.CommandOnCooldown):
            embed = EmbedFactory.warning("Slow Down!", f"Try again in **{error.retry_after:.1f}s**")
        elif isinstance(error, app_commands.MissingPermissions):
            embed = EmbedFactory.error("Permission Denied", "You don't have permission to use this command.")
        else:
            embed = EmbedFactory.error("Command Error", f"An unexpected error occurred.\n```py\n{str(error)[:500]}\n```")
            log.error(f"Slash Command Error: {error}")

        with suppress(discord.HTTPException):
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        # Debounce: avoid processing the same message multiple times
        now = time.time()
        self._processed_messages = {mid: ts for mid, ts in self._processed_messages.items() if now - ts < 60}
        if message.id in self._processed_messages:
            return
        self._processed_messages[message.id] = now

        # --- Fast Type Game Check (before command processing) ---
        if message.guild:
            ft_game = self.fasttype_games.get(message.guild.id)
            if ft_game and ft_game.author_id == message.author.id and ft_game.start_time and not ft_game.end_time:
                strip_prefix = str(self.command_prefix)
                if not message.content.startswith(strip_prefix):
                    ft_game.end(message.content)
                    embed = EmbedFactory.success("⌨️ Fast Type Results", f"{message.author.mention}, you finished!\n\n"
                                                f"**WPM:** `{ft_game.wpm:.2f}`\n"
                                                f"**Accuracy:** `{ft_game.accuracy:.2f}%`")
                    await message.channel.send(embed=embed)
                    del self.fasttype_games[message.guild.id]
                    return

        # Determine whether this is a command (prefix or mention-prefix)
        prefix = str(self.command_prefix)
        content = (message.content or "").strip()
        is_command = False
        if message.guild and content:
            if content.startswith(prefix):
                is_command = True
            elif self.user and self.user.mention in content:
                is_command = True

        # --- DM Tunnel Logic ---
        # 1. Guild Channel -> User DM
        if message.guild and message.channel.id in self.dm_tunnels:
            if not is_command:
                user_id = self.dm_tunnels[message.channel.id]
                user = self.get_user(user_id) or await self.fetch_user(user_id)
                if user:
                    try:
                        await user.send(f"**[Support]**: {message.content}")
                        await message.add_reaction(":envelope:")
                        return
                    except discord.Forbidden:
                        await message.channel.send(f"{Icons.ERROR} Unable to send DM to the user.")

        # 2. User DM -> Guild Channel
        if not message.guild and message.author.id in self.user_to_channel:
            channel_id = self.user_to_channel[message.author.id]
            channel = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
            if channel:
                await channel.send(f"**[User DM]**: {message.content}")
                return

        # Process commands (handles prefix + hybrid commands)
        await self.process_commands(message)

        # --- Word Chain Game Check (after command processing) ---
        if message.guild and not is_command and message.channel.id in _wordchain_games:
            game = _wordchain_games[message.channel.id]
            word = message.content.strip().lower()
            if word and word.isalpha():
                if game["last_player"] == message.author.id:
                    await message.add_reaction("❌")
                    await message.channel.send(f"{message.author.mention} You can't go twice in a row!", delete_after=5)
                    return
                if word in game["used_words"]:
                    await message.add_reaction("❌")
                    await message.channel.send(f"{message.author.mention} **{word}** has already been used!", delete_after=5)
                    return
                if game["last_word"] and word[0] != game["last_word"][-1]:
                    await message.add_reaction("❌")
                    await message.channel.send(f"{message.author.mention} **{word}** must start with **{game['last_word'][-1].upper()}**!", delete_after=5)
                    return
                game["used_words"].add(word)
                game["last_word"] = word
                game["last_player"] = message.author.id
                await message.add_reaction("✅")
                return

        # Analytics, XP, and AutoMod only for non-command messages
        if message.guild and not is_command:
            await db.track_activity(message.guild.id, "messages")
            if not message.author.bot:
                await self.process_xp(message)
            if not message.author.guild_permissions.administrator:
                await self.process_automod(message)
    
    async def process_xp(self, message: discord.Message):
        key = (message.author.id, message.channel.id)
        now = time.time()
        
        if key in self.xp_cooldowns:
            self.xp_cooldowns[key] = [t for t in self.xp_cooldowns[key] if now - t < 60]
            if self.xp_cooldowns[key]:
                return
        else:
            self.xp_cooldowns[key] = []
        
        self.xp_cooldowns[key].append(now)
        
        xp_gain = random.randint(15, 25)
        new_xp, new_level, leveled_up = await db.add_xp(
            message.author.id, message.guild.id, xp_gain
        )
        
        if leveled_up:
            embed = EmbedFactory.info(
                "🎉 Level Up!",
                f"Congratulations {message.author.mention}! You reached **Level {new_level}**!"
            )
            with suppress(discord.HTTPException):
                await message.channel.send(embed=embed, delete_after=10)
            
            # Track weekly XP
            week = discord.utils.utcnow().strftime("%Y-W%W")
            await db.execute(
                "INSERT INTO weekly_xp (user_id, guild_id, xp, week) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(user_id, guild_id, week) DO UPDATE SET xp = xp + ?",
                (message.author.id, message.guild.id, xp_gain, week, xp_gain)
            )
            
            reward = await db.fetch_one(
                "SELECT role_id FROM level_rewards WHERE guild_id = ? AND level = ?",
                (message.guild.id, new_level)
            )
            if reward:
                role = message.guild.get_role(reward["role_id"])
                if role and role not in message.author.roles:
                    with suppress(discord.Forbidden):
                        await message.author.add_roles(role, reason=f"Level {new_level} reward")
    
    async def process_automod(self, message: discord.Message):
        config = await db.get_automod_config(message.guild.id)
        
        if not config["enabled"]:
            return
        
        # Anti-spam
        if config["anti_spam"]:
            key = (message.guild.id, message.author.id)
            now = time.time()
            mode = config.get("mod_mode", "balanced")
            self.spam_cooldowns.setdefault(key, [])
            self.spam_cooldowns[key] = [t for t in self.spam_cooldowns[key] if now - t < 5]
            self.spam_cooldowns[key].append(now)
            
            if len(self.spam_cooldowns[key]) >= 5:
                try:
                    await message.author.timeout(
                        discord.utils.utcnow() + timedelta(minutes=5),
                        reason="Anti-spam"
                    )
                    embed = EmbedFactory.warning(
                        "AutoMod: Spam Detected",
                        f"{message.author.mention} muted for 5 minutes."
                    )
                    await message.channel.send(embed=embed, delete_after=10)
                    self.spam_cooldowns[key].clear()
                except discord.Forbidden:
                    pass
                return
        
        # Anti-mention
        if config["anti_mention"] and len(message.mentions) > config["max_mentions"]:
            try:
                await message.delete()
                await message.author.timeout(
                    discord.utils.utcnow() + timedelta(minutes=10),
                    reason="Mass mentions"
                )
                await message.channel.send(
                    embed=EmbedFactory.warning(
                        "AutoMod: Mass Mentions",
                        f"{message.author.mention} muted for mass mentioning."
                    )
                )
            except (discord.Forbidden, discord.NotFound):
                pass
            return
        
        # Anti-invite
        if config["anti_invite"]:
            invite_pattern = r'(discord\.gg|discord\.com/invite|discordapp\.com/invite)/[a-zA-Z0-9]+'
            if re.search(invite_pattern, message.content):
                with suppress(discord.Forbidden, discord.NotFound):
                    await message.delete()
                    await message.channel.send(
                        embed=EmbedFactory.warning(
                            "AutoMod: Invite Link",
                            f"{message.author.mention}, server invites are not allowed."
                        ),
                        delete_after=5
                    )
                return
        
        # Anti-scam
        if config["anti_scam"]:
            scam_patterns = [
                r'(free|nitro|steam)\s+(nitro|gift|codes)',
                r'@everyone.*nitro',
            ]
            if any(re.search(p, message.content.lower()) for p in scam_patterns):
                with suppress(discord.Forbidden, discord.NotFound):
                    await message.delete()
                return
    
    async def on_member_join(self, member: discord.Member):
        settings = await db.get_guild_settings(member.guild.id)
        if settings["welcome_channel"]:
            channel = member.guild.get_channel(settings["welcome_channel"])
            if channel:
                if HAS_PIL:
                    try:
                        img = Image.new('RGB', (800, 300), color=(40, 44, 52))
                        draw = ImageDraw.Draw(img)
                        draw.rectangle([(20, 20), (780, 280)], outline=Config.COLOR_PRIMARY, width=5)
                        font = ImageFont.load_default()
                        draw.text((400, 100), f"Welcome to {member.guild.name}", fill=(255, 255, 255), anchor="mm", font=font)
                        draw.text((400, 180), f"{member.display_name}", fill=(200, 200, 255), anchor="mm", font=font)
                        draw.text((400, 230), f"Member #{member.guild.member_count}", fill=(150, 150, 150), anchor="mm", font=font)
                        with BytesIO() as buf:
                            img.save(buf, 'PNG')
                            buf.seek(0)
                            file = discord.File(fp=buf, filename='welcome.png')
                            embed = EmbedFactory.success(
                                "Welcome!",
                                f"We hope you enjoy your stay, {member.mention}!\n"
                                f"You are member **#{member.guild.member_count}**."
                            )
                            embed.set_image(url="attachment://welcome.png")
                            with suppress(discord.HTTPException):
                                await channel.send(file=file, embed=embed)
                    except Exception as e:
                        log.error(f"Welcome card error: {e}")
                        embed = EmbedFactory.success(
                            "Welcome!",
                            f"Welcome to **{member.guild.name}**, {member.mention}!\n"
                            f"You're member **#{member.guild.member_count}**"
                        )
                        embed.set_thumbnail(url=member.display_avatar.url)
                        with suppress(discord.HTTPException):
                            await channel.send(embed=embed)
                else:
                    embed = EmbedFactory.success(
                        "Welcome!",
                        f"Welcome to **{member.guild.name}**, {member.mention}!\n"
                        f"You're member **#{member.guild.member_count}**"
                    )
                    embed.set_thumbnail(url=member.display_avatar.url)
                    with suppress(discord.HTTPException):
                        await channel.send(embed=embed)

        if settings["auto_role"]:
            role = member.guild.get_role(settings["auto_role"])
            if role:
                with suppress(discord.Forbidden):
                    await member.add_roles(role, reason="Auto-role")

        raid_tracker.add_join(member.guild.id)
    
    async def on_member_remove(self, member: discord.Member):
        settings = await db.get_guild_settings(member.guild.id)
        if settings["goodbye_channel"]:
            channel = member.guild.get_channel(settings["goodbye_channel"])
            if channel:
                embed = EmbedFactory.error(
                    "Goodbye",
                    f"**{member.name}** has left the server."
                )
                embed.set_thumbnail(url=member.display_avatar.url)
                with suppress(discord.HTTPException):
                    await channel.send(embed=embed)
    
    async def on_command_error(self, ctx: commands.Context, error: Exception):
        if isinstance(error, commands.CommandNotFound):
            return
        
        if isinstance(error, commands.MissingPermissions):
            embed = EmbedFactory.error("Permission Denied", "You don't have permission to use this command.")
        elif isinstance(error, commands.MissingRequiredArgument):
            embed = EmbedFactory.error("Missing Argument", f"Required: `{error.param.name}`")
        elif isinstance(error, commands.CommandOnCooldown):
            embed = EmbedFactory.warning("Slow Down!", f"Try again in **{error.retry_after:.1f}s**")
        elif isinstance(error, commands.BotMissingPermissions):
            embed = EmbedFactory.error("Bot Missing Permissions", f"Need: {', '.join(error.missing_permissions)}")
        else:
            embed = EmbedFactory.error("An Error Occurred", f"```py\n{str(error)[:1000]}\n```")
            log.error(f"Command error in {ctx.command}: {error}")
        
        try:
            await ctx.send(embed=embed)
        except:
            pass


# ════════════════════════════════════════════════════════════
#  CREATE BOT INSTANCE
# ════════════════════════════════════════════════════════════

bot = GodsEyeBot()


# ════════════════════════════════════════════════════════════
#  SHOP ITEMS
# ════════════════════════════════════════════════════════════

SHOP_ITEMS = CONFIG.get("shop_items", {})


# ════════════════════════════════════════════════════════════
#  SLASH COMMANDS
# ════════════════════════════════════════════════════════════

# --- UTILITY (EXTRA) ---
@bot.hybrid_command(name="ping", description="Check bot latency")
async def ping(ctx: commands.Context):
    latency = round(bot.latency * 1000)
    await ctx.send(embed=EmbedFactory.base(
        "Connection Latency",
        f"Response time: **{latency}ms**",
        Config.COLOR_INFO
    ))

@bot.hybrid_command(name="backup", description="Download the bot database (Admin only)")
@commands.has_permissions(administrator=True)
async def backup(ctx: commands.Context):
    db_path = Config.DATA_DIR / "godseye.db"
    if not db_path.exists():
        return await ctx.send("No database file found.", ephemeral=True)
    await ctx.defer(ephemeral=True)
    file = discord.File(str(db_path), filename="godseye_backup.db")
    await ctx.send(
        "📦 Here is your database backup. Keep it secure!",
        file=file,
    )


@bot.hybrid_command(name="config", description="Manage server settings (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.choices(setting=[
    app_commands.Choice(name="Welcome Channel", value="welcome_channel"),
    app_commands.Choice(name="Goodbye Channel", value="goodbye_channel"),
    app_commands.Choice(name="Log Channel", value="log_channel"),
    app_commands.Choice(name="Auto Role", value="auto_role"),
    app_commands.Choice(name="DJ Role", value="dj_role"),
])
@app_commands.describe(setting="The setting to update", value="Channel/role mention or ID")
async def config(ctx: commands.Context, setting: str, value: str):
    val_id = None
    if value.startswith("<") and value.endswith(">"):
        match = re.search(r'\d+', value)
        if match:
            val_id = int(match.group())
    else:
        try:
            val_id = int(value)
        except ValueError:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Value", "Please provide a valid channel/role mention or ID."),
                ephemeral=True
            )

    await ctx.defer()
    await db.update_guild_settings(ctx.guild.id, **{setting: val_id})
    await ctx.send(embed=EmbedFactory.success(
        "Config Updated",
        f"Set **{setting}** to `{val_id}`"
    ))


@bot.hybrid_command(name="resetuser", description="Wipe all data for a user (Admin only)")
@commands.has_permissions(administrator=True)
async def resetuser(ctx: commands.Context, user: discord.Member):
    await db.execute("DELETE FROM users WHERE user_id = ? AND guild_id = ?", (user.id, ctx.guild.id))
    await db.execute("DELETE FROM economy WHERE user_id = ? AND guild_id = ?", (user.id, ctx.guild.id))
    await db.execute("DELETE FROM reputation WHERE user_id = ? AND guild_id = ?", (user.id, ctx.guild.id))
    await ctx.send(embed=EmbedFactory.error("Admin Action", f"Wiped all profile, economy, and reputation data for {user.mention}."))

@bot.hybrid_command(name="addcoins", description="Give coins to a user (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(user="The user to receive coins", amount="Amount of coins to add")
async def addcoins(ctx: commands.Context, user: discord.Member, amount: int):
    if amount <= 0:
        return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Please provide a positive integer."), ephemeral=True)
    
    await db.update_balance(user.id, ctx.guild.id, wallet_delta=amount)
    wallet, bank = await db.get_balance(user.id, ctx.guild.id)
    
    embed = EmbedFactory.success(
        "Coins Added Successfully",
        f"Successfully transferred **{fmt_number(amount)}** coins to {user.mention}'s wallet."
    )
    embed.add_field(name="Wallet Balance", value=f"**{fmt_number(wallet)}** coins", inline=True)
    embed.add_field(name="Bank Balance", value=f"**{fmt_number(bank)}** coins", inline=True)
    embed.add_field(name="Net Worth", value=f"**{fmt_number(wallet + bank)}** coins", inline=True)
    embed.set_thumbnail(url=user.display_avatar.url)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="removecoins", description="Take coins from a user (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(user="The user to remove coins from", amount="Amount of coins to remove")
async def removecoins(ctx: commands.Context, user: discord.Member, amount: int):
    if amount <= 0:
        return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Please provide a positive integer."), ephemeral=True)
    
    await db.update_balance(user.id, ctx.guild.id, wallet_delta=-amount) # Negative delta to remove
    wallet, bank = await db.get_balance(user.id, ctx.guild.id)
    
    embed = EmbedFactory.success(
        "Coins Removed Successfully",
        f"Successfully removed **{fmt_number(amount)}** coins from {user.mention}'s wallet."
    )
    embed.add_field(name="Wallet Balance", value=f"**{fmt_number(wallet)}** coins", inline=True)
    embed.add_field(name="Bank Balance", value=f"**{fmt_number(bank)}** coins", inline=True)
    embed.add_field(name="Net Worth", value=f"**{fmt_number(wallet + bank)}** coins", inline=True)
    embed.set_thumbnail(url=user.display_avatar.url)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="setlevel", description="Set a user's level (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(user="The user to set level for", level="The new level")
async def setlevel(ctx: commands.Context, user: discord.Member, level: int):
    if level < 0:
        return await ctx.send(embed=EmbedFactory.error("Invalid Level", "Level cannot be negative."), ephemeral=True)
    
    await db.set_level(user.id, ctx.guild.id, level)
    
    embed = EmbedFactory.success(
        "Level Updated",
        f"{user.mention}'s level has been set to **{level}**."
    )
    embed.set_thumbnail(url=user.display_avatar.url)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="setrep", description="Set a user's reputation points (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(user="The user to set reputation for", points="The new reputation points")
async def setrep(ctx: commands.Context, user: discord.Member, points: int):
    await db.set_rep(user.id, ctx.guild.id, points)
    
    embed = EmbedFactory.success(
        "Reputation Updated",
        f"{user.mention}'s reputation has been set to **{points}** points."
    )
    embed.set_thumbnail(url=user.display_avatar.url)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="massrole", description="Add a role to all members (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(role="The role to add", confirm="Type 'confirm' to proceed")
async def massrole(ctx: commands.Context, role: discord.Role, confirm: str):
    if confirm.lower() != "confirm":
        return await ctx.send(embed=EmbedFactory.warning("Confirmation Required", "Please type 'confirm' to proceed with this action."), ephemeral=True)

    await ctx.defer()
    
    added_count = 0
    failed_count = 0
    
    for member in ctx.guild.members:
        if not member.bot and role not in member.roles:
            try:
                await member.add_roles(role, reason=f"Massrole by {ctx.author}")
                added_count += 1
            except discord.Forbidden:
                failed_count += 1
            except Exception as e:
                log.error(f"Failed to add role {role.name} to {member.name}: {e}")
                failed_count += 1
    
    embed = EmbedFactory.success(
        "Mass Role Operation Complete",
        f"Added {role.mention} to **{added_count}** members.\n"
        f"Failed to add to **{failed_count}** members (due to permissions or other errors)."
    )
    await ctx.send(embed=embed)

@bot.hybrid_command(name="massnick", description="Change/reset nicknames for all members (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(new_nick_format="New nickname format (use {name} for original name, leave empty to reset)", confirm="Type 'confirm' to proceed")
async def massnick(ctx: commands.Context, new_nick_format: Optional[str] = None, confirm: str = None):
    if confirm is None or confirm.lower() != "confirm":
        return await ctx.send(embed=EmbedFactory.warning("Confirmation Required", "Please type 'confirm' to proceed with this action."), ephemeral=True)

    await ctx.defer()
    
    changed_count = 0
    failed_count = 0
    
    for member in ctx.guild.members:
        if not member.bot and member != ctx.guild.owner and member.top_role < ctx.guild.me.top_role:
            try:
                if new_nick_format:
                    new_nick = new_nick_format.format(name=member.name)
                    await member.edit(nick=new_nick, reason=f"Massnick by {ctx.author}")
                else:
                    await member.edit(nick=None, reason=f"Massnick reset by {ctx.author}")
                changed_count += 1
            except discord.Forbidden:
                failed_count += 1
            except Exception as e:
                log.error(f"Failed to change nick for {member.name}: {e}")
                failed_count += 1
    
    action = "changed" if new_nick_format else "reset"
    embed = EmbedFactory.success(
        f"Mass Nickname Operation Complete",
        f"{action.capitalize()} nicknames for **{changed_count}** members.\n"
        f"Failed for **{failed_count}** members (due to permissions or other errors)."
    )
    await ctx.send(embed=embed)

@bot.hybrid_command(name="lockdown", description="Lock down the entire server (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(confirm="Type 'confirm' to proceed")
async def lockdown(ctx: commands.Context, confirm: str):
    if confirm.lower() != "confirm":
        return await ctx.send(embed=EmbedFactory.warning("Confirmation Required", "Please type 'confirm' to proceed with this action."), ephemeral=True)

    await ctx.defer()
    
    everyone_role = ctx.guild.default_role
    overwrites = everyone_role.permissions
    
    if not overwrites.send_messages: # Already locked
        return await ctx.send(embed=EmbedFactory.info("Server Already Locked", "The server is already in lockdown mode."), ephemeral=True)

    try:
        await everyone_role.edit(send_messages=False, reason=f"Server lockdown by {ctx.author}")
        embed = EmbedFactory.error("Server Lockdown Initiated", "All channels have been locked. Only staff can send messages.")
        await ctx.send(embed=embed)
    except discord.Forbidden:
        await ctx.send(embed=EmbedFactory.error("Permission Denied", "I do not have permission to manage roles."), ephemeral=True)

@bot.hybrid_command(name="unlockdown", description="Unlock the entire server (Admin only)")
@commands.has_permissions(administrator=True)
async def unlockdown(ctx: commands.Context):
    await ctx.defer()
    
    everyone_role = ctx.guild.default_role
    overwrites = everyone_role.permissions
    
    if overwrites.send_messages: # Already unlocked
        return await ctx.send(embed=EmbedFactory.info("Server Already Unlocked", "The server is not in lockdown mode."), ephemeral=True)

    try:
        await everyone_role.edit(send_messages=True, reason=f"Server unlockdown by {ctx.author}")
        embed = EmbedFactory.success("Server Lockdown Lifted", "All channels have been unlocked. Members can now send messages.")
        await ctx.send(embed=embed)
    except discord.Forbidden:
        await ctx.send(embed=EmbedFactory.error("Permission Denied", "I do not have permission to manage roles."), ephemeral=True)

@bot.hybrid_command(name="antinuke", description="Configure anti-nuke settings (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(action="Enable or disable anti-nuke protection")
async def antinuke(ctx: commands.Context, action: str):
    if action not in ("enable", "disable"):
        return await ctx.send(embed=EmbedFactory.error("Invalid Action", "Action must be 'enable' or 'disable'."), ephemeral=True)

    await ctx.defer()
    
    new_state = (action == "enable")
    await db.update_automod_setting(ctx.guild.id, "anti_nuke_enabled", new_state) # Assuming a column 'anti_nuke_enabled' in automod table
    
    state = "enabled" if new_state else "disabled"
    embed = EmbedFactory.success(
        "Anti-Nuke Configuration",
        f"Anti-nuke protection is now **{state}**."
    )
    await ctx.send(embed=embed)

@bot.hybrid_command(name="chatbot", description="Enable/Disable AI chatbot for the server (Admin only)")
@commands.has_permissions(administrator=True)
@app_commands.describe(action="Enable or disable the chatbot")
async def chatbot(ctx: commands.Context, action: str):
    if action not in ("enable", "disable"):
        return await ctx.send(embed=EmbedFactory.error("Invalid Action", "Action must be 'enable' or 'disable'."), ephemeral=True)

    await ctx.defer()
    
    new_state = (action == "enable")
    await db.update_guild_settings(ctx.guild.id, chatbot_enabled=new_state)
    
    state_str = "enabled" if new_state else "disabled"
    embed = EmbedFactory.success(
        "AI Chatbot Configuration",
        f"The AI chatbot is now **{state_str}** for this server."
    )
    await ctx.send(embed=embed)


# --- SHOP ---
@bot.hybrid_command(name="shop", description="View the item shop")
async def shop(ctx: commands.Context):
    embed = EmbedFactory.base("Resource Exchange", "Specify Item ID for acquisition.", Config.COLOR_PRIMARY)
    for item_id, item in SHOP_ITEMS.items():
        embed.add_field(
            name=f"{item['name']} (ID: {item_id})",
            value=f"Cost: **{fmt_number(item['price'])}** • {item.get('description', item.get('desc', ''))}",
            inline=False
        )
    embed.set_footer(text="Format: /buy <item_id>")
    await ctx.send(embed=embed)


@bot.hybrid_command(name="buy", description="Buy an item from the shop")
@app_commands.describe(item_id="The ID of the item (e.g., xp_boost)")
async def buy(ctx: commands.Context, item_id: str):
    if item_id not in SHOP_ITEMS:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Item", "Use `/shop` to see available items."),
            ephemeral=True
        )

    item = SHOP_ITEMS[item_id]
    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)

    if wallet < item["price"]:
        return await ctx.send(
            embed=EmbedFactory.error("Insufficient Funds", f"You need {fmt_number(item['price'])} coins."),
            ephemeral=True
        )

    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-item["price"])
    inventory = await db.get_inventory(ctx.author.id, ctx.guild.id)

    if item_id == "xp_boost":
        inventory["multiplier"] = 1.5
        await db.execute(
            "UPDATE users SET multiplier = 1.5 WHERE user_id = ? AND guild_id = ?",
            (ctx.author.id, ctx.guild.id)
        )
    elif item_id == "rob_shield":
        inventory["rob_shield"] = inventory.get("rob_shield", 0) + 1
    elif item_id == "daily_boost":
        inventory["daily_boost"] = inventory.get("daily_boost", 0) + 1

    await db.update_inventory(ctx.author.id, ctx.guild.id, inventory)

    if item_id == "xp_potion":
        # Directly add XP
        await db.add_xp(ctx.author.id, ctx.guild.id, 500)
        await ctx.send(embed=EmbedFactory.success(
            "XP Potion Used!", "You gained 500 XP!"
        ))

    await ctx.send(embed=EmbedFactory.success(
        "Purchase Successful!",
        f"You bought **{item['name']}** for {fmt_number(item['price'])} coins."
    ))


# --- GIVEAWAYS ---
@bot.command(name="giveaway", description="Manage giveaways")
@app_commands.choices(action=[
    app_commands.Choice(name="start", value="start"),
    app_commands.Choice(name="end", value="end"),
    app_commands.Choice(name="reroll", value="reroll"),
])
@app_commands.describe(
    action="What to do",
    duration="Duration e.g. 1m, 2h, 1d (required for start)",
    winners="Number of winners (for start)",
    prize="Prize description (required for start)",
    message_id="Message ID of giveaway (for end/reroll)"
)
async def giveaway(
    ctx: commands.Context,
    action: str,
    duration: str = None,
    winners: int = 1,
    prize: str = None,
    message_id: str = None
):
    if not ctx.author.guild_permissions.manage_messages:
        return await ctx.send(
            embed=EmbedFactory.error("Permission Denied", "You need Manage Messages permission."),
            ephemeral=True
        )

    if action == "start":
        if not duration or not prize:
            return await ctx.send(
                "Provide both `duration` (e.g. 1m, 1h, 1d) and `prize`.",
                ephemeral=True
            )

        await ctx.defer(ephemeral=True)

        time_units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
        match = re.match(r"(\d+)([smhd])", duration.lower())
        if not match:
            return await ctx.send("Invalid duration format.", ephemeral=True)

        seconds = int(match.group(1)) * time_units[match.group(2)]
        ends_at = time.time() + seconds

        embed = EmbedFactory.info(
            "ACTIVE GIVEAWAY",
            f"**Prize:** {prize}\n"
            f"**Ends:** <t:{int(ends_at)}:R>\n"
            f"**Winners:** {winners}\n\n"
            "React with 🎉 to enter!"
        )
        msg = await ctx.channel.send(embed=embed)
        await msg.add_reaction("🎉")
        await db.add_giveaway(
            ctx.guild.id, ctx.channel.id, msg.id,
            ctx.author.id, prize, winners, ends_at
        )
        await ctx.send("✅ Giveaway started!")

    elif action in ("end", "reroll"):
        if not message_id:
            return await ctx.send("Provide a `message_id`.", ephemeral=True)
        
        await ctx.defer(ephemeral=True)
        try:
            msg = await ctx.channel.fetch_message(int(message_id))
            reaction = discord.utils.get(msg.reactions, emoji="🎉")
            users = []
            if reaction:
                users = [u async for u in reaction.users() if not u.bot]

            if not users:
                return await ctx.send("No entries found.")

            if action == "end":
                gw = await db.fetch_one(
                    "SELECT * FROM giveaways WHERE message_id = ? AND (status = 'active' OR status = 'ended')",
                    (int(message_id),)
                )
                if gw:
                    await bot._end_giveaway(gw)
                    await ctx.send("✅ Giveaway ended!")
                else:
                    winner = random.choice(users)
                    await ctx.send(f"🎉 Winner: {winner.mention}")
            else:
                win_count = min(winners, len(users))
                picked = random.sample(users, win_count)
                await ctx.send(
                    f"🎉 Reroll Winners: {', '.join(w.mention for w in picked)}"
                )
        except discord.NotFound:
            await ctx.send("Message not found.")


# --- HELP ---
@bot.hybrid_command(name="help", description="Open the interactive help center")
async def help_cmd(ctx: commands.Context):
    view = HelpView(ctx.author.id)
    await ctx.send(embed=view.build_home_embed(), view=view)


# ════════════════════════════════════════════════════════════
#  GOD'S EYE EXCLUSIVE (IMPLEMENTED)
# ════════════════════════════════════════════════════════════

EXCLUSIVE_COMMANDS = {
    cmd["name"]: cmd for cmd in CONFIG.get("commands", {}).get("exclusive", {}).get("commands", [])
}


def _is_adminish(ctx: commands.Context) -> bool:
    if not ctx.guild:
        return False
    # Prefer admin permission check; fall back to manage_guild
    perms = getattr(ctx.author, "guild_permissions", None)
    if not perms:
        return False
    return bool(getattr(perms, "administrator", False)) or bool(getattr(perms, "manage_guild", False))


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        return int(x)
    except Exception:
        return default


@bot.command(name="investigate", description="Deep-dive user investigation")
async def investigate(ctx: commands.Context, user: discord.Member = None):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()
    user = user or ctx.author

    data = await db.get_user_data(user.id, ctx.guild.id)
    rep = await db.get_rep(user.id, ctx.guild.id)

    audit_data = {
        "user": str(user),
        "user_id": user.id,
        "bot": user.bot,
        "top_role": user.top_role.name if user.top_role else None,
        "xp": _safe_int(data["xp"] if data else 0),
        "level": _safe_int(data["level"] if data else 0),
        "messages": _safe_int(data["messages"] if data else 0),
        "reputation": _safe_int(rep["points"] if rep else 0),
    }

    report = await ai.audit_guild({"investigation_target": audit_data}) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."

    embed = EmbedFactory.info(f"Investigation: {user.display_name}", report[:1800])
    embed.add_field(name="Quick Facts", value=f"⭐ Level: **{audit_data['level']}**\n⭐ Reputation: **{audit_data['reputation']}**\n🗨️ Messages: **{audit_data['messages']}**", inline=False)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="deepinvestigate", description="Deep-dive user investigation (enhanced)")
async def deepinvestigate(ctx: commands.Context, user: discord.Member = None):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()
    user = user or ctx.author

    # Enhanced: include warning/infractions and join time.
    warnings = await db.get_warnings(ctx.guild.id, user.id)
    infractions_count = len(warnings) if warnings else 0
    data = await db.get_user_data(user.id, ctx.guild.id)
    rep = await db.get_rep(user.id, ctx.guild.id)

    audit_data = {
        "user": str(user),
        "user_id": user.id,
        "created_at": str(getattr(user, "created_at", None)),
        "joined_at": str(getattr(user, "joined_at", None)),
        "top_role": user.top_role.name if user.top_role else None,
        "xp": _safe_int(data["xp"] if data else 0),
        "level": _safe_int(data["level"] if data else 0),
        "messages": _safe_int(data["messages"] if data else 0),
        "reputation": _safe_int(rep["points"] if rep else 0),
        "warnings": infractions_count,
    }

    prompt_data = {"deep_investigation_target": audit_data}
    report = await ai.audit_guild(prompt_data) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."

    embed = EmbedFactory.info(f"Deep Investigation: {user.display_name}", report[:1800])
    embed.add_field(name="Risk Snapshot", value=f"🟠 Warnings/Infractions: **{infractions_count}**\n⭐ Level: **{audit_data['level']}**\n⭐ Reputation: **{audit_data['reputation']}**", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="trustscore", description="AI trust assessment")
async def trustscore(ctx: commands.Context, user: discord.Member = None):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()
    user = user or ctx.author

    rep = await db.get_rep(user.id, ctx.guild.id)
    data = await db.get_user_data(user.id, ctx.guild.id)

    base_points = _safe_int(rep["points"] if rep else 0)
    level = _safe_int(data["level"] if data else 0)

    # Simple deterministic trust baseline.
    trust = max(1, min(99, int(50 + (base_points * 2) + (level - 1) * 3)))

    ai_comment = ""
    if ai.available:
        ai_comment = await ai.chat(
prompt=(
            f"Create a short trust assessment and recommended moderation stance for user={user} "
            f"(level={level}, reputation={base_points}). Provide JSON with "
            "{'trust':0-100, 'stance':'SAFE|WATCH|RISK', 'reason':'...'} ."
        ),
            system="You are a security trust analyst. Output short, practical advice."
        )

    embed = EmbedFactory.info("Trust Score", f"User: {user.mention}\nAI trust output:\n{ai_comment[:1200]}")
    embed.add_field(name="Trust Score", value=f"{make_bar(trust, 100, 20, filled='█', empty='░')} **{trust}/100**", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="serverhealth", description="Overall server health check")
async def serverhealth(ctx: commands.Context):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    guild = ctx.guild

    inactive_channels = []
    for c in guild.text_channels[:15]:
        try:
            last_msg = [m async for m in c.history(limit=1)]
            if not last_msg:
                continue
            if (discord.utils.utcnow() - last_msg[0].created_at).days > 30:
                inactive_channels.append(c.name)
        except Exception:
            continue

    risk_roles = []
    danger_perms = ["administrator", "manage_guild", "manage_roles", "manage_webhooks", "ban_members"]
    for r in guild.roles:
        try:
            if getattr(r.permissions, "administrator", False) or any(getattr(r.permissions, p, False) for p in danger_perms):
                if not getattr(r, "managed", False):
                    risk_roles.append(r.name)
        except Exception:
            continue

    analysis_data = {
        "member_count": guild.member_count,
        "channel_count": len(guild.text_channels),
        "inactive_channels": len(inactive_channels),
        "risk_roles": risk_roles,
    }

    report = await ai.audit_guild(analysis_data) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."

    health = max(1, min(99, int(100 - (len(risk_roles) * 6) - (len(inactive_channels) * 2))))
    embed = EmbedFactory.info("Server Health", report[:1800])
    embed.add_field(name="Health Score", value=f"{make_bar(health, 100, 20)} **{health}/100**", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="raidscan", description="Scan for pending raids")
async def raidscan(ctx: commands.Context):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    # Uses in-memory RaidTracker joins (best-effort).
    guild = ctx.guild
    is_raiding, join_count = raid_tracker.is_raiding(guild.id)
    status = "RAID SUSPECTED" if is_raiding else "No active raid signal"

    embed = EmbedFactory.warning("Raid Scan", f"Signal: **{status}**\nJoins in last window: **{join_count}**")
    await ctx.send(embed=embed)


@bot.command(name="forensics", description="Detailed message forensics")
async def forensics(ctx: commands.Context, message_id: int = None):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    msg = None
    if message_id:
        try:
            msg = await ctx.channel.fetch_message(message_id)
        except Exception:
            msg = None

    if not msg:
        return await ctx.send(embed=EmbedFactory.error("Not Found", "Provide a valid `message_id` in this channel."), ephemeral=True)

    ai_verdict = ""
    if ai.available:
        ai_verdict = await ai.moderate_content(msg.content or "")

    embed = EmbedFactory.info("Forensics Report", f"Author: {msg.author.mention}\nChannel: {msg.channel.mention}\nSent: <t:{int(msg.created_at.timestamp())}:R>")
    embed.add_field(name="Message Content", value=(msg.content[:1024] or "(empty)"), inline=False)
    if isinstance(ai_verdict, dict):
        embed.add_field(name="AI Moderation", value=f"Verdict: **{ai_verdict.get('verdict')}**\nConfidence: **{ai_verdict.get('confidence')}**\nReason: {ai_verdict.get('reason')}", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="socialgraph", description="Visual user relationship map")
async def socialgraph(ctx: commands.Context, user: discord.Member = None):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    user = user or ctx.author

    # Best-effort: count recent mentions of the target in the last N messages.
    counts: Dict[int, int] = {}
    try:
        async for m in ctx.channel.history(limit=200):
            if user in m.mentions:
                counts[m.author.id] = counts.get(m.author.id, 0) + 1
    except Exception:
        pass

    top = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:10]
    lines = []
    for uid, c in top:
        member = ctx.guild.get_member(uid) or await bot.fetch_user(uid)
        lines.append(f"{member.mention} — **{c}** mentions")

    embed = EmbedFactory.info("Social Graph", f"Target: {user.mention}")
    embed.add_field(name="Recent Mention Cluster", value="\n".join(lines) if lines else "No mention data found in recent history.", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="ghostpingtracker", description="Track deleted pings")
async def ghostpingtracker(ctx: commands.Context, user: discord.Member = None):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    # There is a DB table ghost_pings but no collector in this file.
    # We'll provide a safe status report.
    # Best-effort: report last known records for the guild.
    try:
        rows = await db.fetch_all(
            "SELECT * FROM ghost_pings WHERE guild_id = ? ORDER BY created_at DESC LIMIT 5",
            (ctx.guild.id,)
        )
    except Exception:
        rows = []

    desc = []
    for r in rows:
        author_id = r["author_id"]
        author = ctx.guild.get_member(author_id) or await bot.fetch_user(author_id)
        desc.append(f"{author.mention}: {str(r['content'])[:120]}")

    embed = EmbedFactory.info("Ghost Ping Tracker", "This bot version does not include an automatic deleted-message ping collector.")
    embed.add_field(name="Recent Stored Records", value="\n".join(desc) if desc else "No records found (or collector not enabled).", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="messageheatmap", description="Server-wide activity map")
async def messageheatmap(ctx: commands.Context):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    # Uses daily_stats for messages.
    stats = await db.get_analytics(ctx.guild.id, days=14)
    if not stats:
        return await ctx.send(embed=EmbedFactory.info("No Data", "No analytics data yet."), ephemeral=True)

    # Render as a simple text heatmap.
    max_msgs = max(int(s["messages"]) for s in stats) if stats else 1
    buckets = "▁▂▃▄▅▆▇█"

    lines = []
    for s in reversed(stats):
        msgs = int(s["messages"])
        level = 0
        if max_msgs > 0:
            level = int((msgs / max_msgs) * (len(buckets) - 1))
        lines.append(f"{s['day'][5:]} {buckets[level]} ({msgs})")

    embed = EmbedFactory.info("Message Heatmap", f"Last {len(stats)} days (messages)")
    embed.add_field(name="Heat", value="\n".join(lines), inline=False)
    await ctx.send(embed=embed)


@bot.command(name="threatlevel", description="AI server threat assessment")
async def threatlevel(ctx: commands.Context):
    if not _is_adminish(ctx):
        return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
    await ctx.defer()

    guild = ctx.guild
    # Best-effort risk indicators.
    danger_perms = ["administrator", "manage_guild", "manage_roles", "manage_webhooks", "ban_members"]
    risk_roles = [r.name for r in guild.roles if any(getattr(r.permissions, p, False) for p in danger_perms) and not getattr(r, "managed", False)]

    # raid signal
    is_raiding, join_count = raid_tracker.is_raiding(guild.id)

    input_data = {
        "risk_roles": risk_roles,
        "raid_signal": is_raiding,
        "join_count": join_count,
        "member_count": guild.member_count,
        "inactive_channels": 0,
    }

    report = await ai.audit_guild(input_data) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."

    threat = max(1, min(99, int(10 + len(risk_roles) * 12 + (20 if is_raiding else 0) + join_count)))
    embed = EmbedFactory.info("Threat Level", report[:1800])
    embed.add_field(name="Threat Score", value=f"{make_bar(threat, 100, 20)} **{threat}/100**", inline=False)
    await ctx.send(embed=embed)



# --- MODERATION ---
@bot.hybrid_command(name="warn", description="Warn a user")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(user="The user to warn", reason="Reason for the warning")
async def warn(ctx: commands.Context, user: discord.Member, *, reason: str = "No reason provided"):
    if user.bot or user.id == ctx.author.id:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Action", "You cannot warn bots or yourself."),
            ephemeral=True
        )
    
    await db.add_warning(ctx.guild.id, user.id, ctx.author.id, reason)
    warnings = await db.get_warnings(ctx.guild.id, user.id)
    
    embed = EmbedFactory.warning(
        "User Warned",
        f"**User:** {user.mention}\n"
        f"**Reason:** {reason}\n"
        f"**Moderator:** {ctx.author.mention}\n"
        f"**Total Warnings:** {len(warnings)}"
    )
    embed.set_thumbnail(url=user.display_avatar.url)
    await ctx.send(embed=embed)
    
    try:
        dm_embed = EmbedFactory.warning(
            f"You have been warned in {ctx.guild.name}",
            f"**Reason:** {reason}\n**Total Warnings:** {len(warnings)}"
        )
        await user.send(embed=dm_embed)
    except discord.Forbidden:
        pass


@bot.hybrid_command(name="warnings", description="View a user's warnings")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(user="The user to check")
async def warnings_cmd(ctx: commands.Context, user: discord.Member):
    warnings = await db.get_warnings(ctx.guild.id, user.id)
    
    if not warnings:
        return await ctx.send(
            embed=EmbedFactory.success("No Warnings", f"{user.mention} has no warnings."),
            ephemeral=True
        )
    
    embed = EmbedFactory.warning(f"Warnings for {user.display_name}", f"Total: **{len(warnings)}**")
    embed.set_thumbnail(url=user.display_avatar.url)
    
    for i, w in enumerate(warnings[:10], 1):
        mod = ctx.guild.get_member(w["moderator_id"])
        mod_name = mod.mention if mod else "Unknown"
        embed.add_field(
            name=f"#{i} • {w['created_at'][:10]}",
            value=f"**Reason:** {w['reason']}\n**Mod:** {mod_name}",
            inline=False
        )
    
    if len(warnings) > 10:
        embed.set_footer(text=f"+{len(warnings) - 10} more warnings")
    
    await ctx.send(embed=embed)


@bot.hybrid_command(name="clearwarnings", description="Clear all warnings for a user")
@commands.has_permissions(administrator=True)
@app_commands.describe(user="The user")
async def clearwarnings(ctx: commands.Context, user: discord.Member):
    count = await db.clear_warnings(ctx.guild.id, user.id)
    
    if count == 0:
        return await ctx.send(
            embed=EmbedFactory.info("No Warnings", f"{user.mention} has no warnings to clear."),
            ephemeral=True
        )
    
    embed = EmbedFactory.success(
        "Warnings Cleared",
        f"Cleared **{count}** warning(s) for {user.mention}"
    )
    await ctx.send(embed=embed)


@bot.hybrid_command(name="dmtunnel", description="Start a DM tunnel chatting system with a user")
@commands.has_permissions(manage_messages=True)
@app_commands.describe(user="The user to tunnel with")
async def dmtunnel(ctx: commands.Context, user: discord.User):
    if user.bot:
        return await ctx.send(f"{Icons.ERROR} Cannot tunnel with bots.")
    
    bot.dm_tunnels[ctx.channel.id] = user.id
    bot.user_to_channel[user.id] = ctx.channel.id
    
    await ctx.send(embed=EmbedFactory.success("DM Tunnel Started", f"Now tunneling with **{user}** ({user.id}).\nAll messages sent in this channel will be forwarded to them unless they start with `{Config.PREFIX}`."))

@bot.hybrid_command(name="closetunnel", description="Close the active DM tunnel in this channel")
@commands.has_permissions(manage_messages=True)
async def closetunnel(ctx: commands.Context):
    user_id = bot.dm_tunnels.pop(ctx.channel.id, None)
    if user_id:
        bot.user_to_channel.pop(user_id, None)
        await ctx.send(embed=EmbedFactory.info("Tunnel Closed", "The DM tunnel has been terminated."))
    else:
        await ctx.send(f"{Icons.ERROR} No active tunnel in this channel.", ephemeral=True)


@bot.hybrid_command(name="kick", description="Kick a user")
@commands.has_permissions(kick_members=True)
@app_commands.describe(user="The user to kick", reason="Reason for kick")
async def kick(ctx: commands.Context, user: discord.Member, *, reason: str = "No reason provided"):
    if user.top_role >= ctx.author.top_role:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Kick", "You cannot kick someone with a higher role."),
            ephemeral=True
        )
    
    try:
        await user.kick(reason=f"{reason} | By: {ctx.author}")
    except discord.Forbidden:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Kick", "I don't have permission to kick this user."),
            ephemeral=True
        )
    
    embed = EmbedFactory.warning(
        "User Kicked",
        f"**User:** {user.mention}\n**Reason:** {reason}\n**Moderator:** {ctx.author.mention}"
    )
    await ctx.send(embed=embed)


# --- MODERATION ---
@bot.hybrid_command(name="history", description="View user moderation history")
@commands.has_permissions(moderate_members=True)
async def history(ctx: commands.Context, user: discord.Member):
    infractions_data = await db.get_infractions(ctx.guild.id, user.id)
    
    if not infractions_data:
        return await ctx.send(embed=EmbedFactory.info("No History", f"{user.mention} has no recorded moderation history."), ephemeral=True)
    
    description = []
    for i, infraction in enumerate(infractions_data[:10], 1): # Show up to 10 recent infractions
        moderator = ctx.guild.get_member(infraction["moderator_id"]) if infraction.get("moderator_id") else "Unknown"
        reason_text = infraction["reason"] if infraction["reason"] else "No reason"
        # created_at is a string from SQLite; parse to datetime for timestamp
        created = infraction["created_at"]
        if isinstance(created, str):
            try:
                created_ts = int(datetime.strptime(created, "%Y-%m-%d %H:%M:%S").timestamp())
            except ValueError:
                created_ts = 0
        else:
            created_ts = int(created.timestamp())
        description.append(f"`{i}.` **{infraction['type'].upper()}** - {reason_text} by {moderator} (<t:{created_ts}:R>)")
    
    embed = EmbedFactory.info(f"Moderation History for {user.display_name}", "\n".join(description))
    if len(infractions_data) > 10:
        embed.set_footer(text=f"...and {len(infractions_data) - 10} more.")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="ban", description="Ban a user")
@commands.has_permissions(ban_members=True)
@app_commands.describe(user="The user to ban", reason="Reason for ban", delete_days="Delete their recent messages (0-7)")
async def ban(ctx: commands.Context, user: discord.Member, delete_days: int = 0, *, reason: str = "No reason provided"):
    if user.top_role >= ctx.author.top_role:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Ban", "You cannot ban someone with a higher role."),
            ephemeral=True
        )
    
    delete_days = max(0, min(7, delete_days))
    
    try:
        await user.ban(reason=f"{reason} | By: {ctx.author}", delete_message_days=delete_days)
    except discord.Forbidden:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Ban", "I don't have permission to ban this user."),
            ephemeral=True
        )
    
    embed = EmbedFactory.error(
        "User Banned",
        f"**User:** {user.mention}\n**Reason:** {reason}\n**Moderator:** {ctx.author.mention}"
    )
    await ctx.send(embed=embed)


@bot.hybrid_command(name="unban", description="Unban a user by ID")
@commands.has_permissions(ban_members=True)
@app_commands.describe(user_id="The user's ID")
async def unban(ctx: commands.Context, user_id: str):
    try:
        user = await bot.fetch_user(int(user_id))
        await ctx.guild.unban(user, reason=f"By: {ctx.author}")
        embed = EmbedFactory.success("User Unbanned", f"**{user}** has been unbanned.")
        await ctx.send(embed=embed)
    except (ValueError, discord.NotFound):
        await ctx.send(
            embed=EmbedFactory.error("Not Found", "User not found or not banned."),
            ephemeral=True
        )


@bot.hybrid_command(name="mute", description="Timeout a user")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(user="The user", duration="Duration in minutes", reason="Reason")
async def mute(ctx: commands.Context, user: discord.Member, duration: int, *, reason: str = "No reason"):
    if duration < 1 or duration > 40320:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Duration", "Duration must be 1-40320 minutes (28 days)."),
            ephemeral=True
        )
    
    try:
        await user.timeout(
            discord.utils.utcnow() + timedelta(minutes=duration),
            reason=f"{reason} | By: {ctx.author}"
        )
    except discord.Forbidden:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Mute", "I don't have permission."),
            ephemeral=True
        )
    
    embed = EmbedFactory.warning(
        "User Muted",
        f"**User:** {user.mention}\n"
        f"**Duration:** {duration} minutes\n"
        f"**Reason:** {reason}"
    )
    await ctx.send(embed=embed)


@bot.hybrid_command(name="unmute", description="Remove timeout from a user")
@commands.has_permissions(moderate_members=True)
async def unmute(ctx: commands.Context, user: discord.Member):
    try:
        await user.timeout(None)
    except discord.Forbidden:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Unmute", "I don't have permission."),
            ephemeral=True
        )
    
    await ctx.send(embed=EmbedFactory.success("User Unmuted", f"{user.mention} can now speak again."))


@bot.hybrid_command(name="purge", description="Delete multiple messages")
@commands.has_permissions(manage_messages=True)
@app_commands.describe(amount="Number of messages (1-100)")
async def purge(ctx: commands.Context, amount: int):
    if amount < 1 or amount > 100:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Amount", "Must be 1-100."),
            ephemeral=True
        )
    
    await ctx.defer(ephemeral=True)
    deleted = await ctx.channel.purge(limit=amount)
    
    await ctx.send(
        embed=EmbedFactory.success("Purged", f"Deleted **{len(deleted)}** messages."),
        ephemeral=True
    )


@bot.hybrid_command(name="lock", description="Lock a channel")
@commands.has_permissions(manage_channels=True)
async def lock(ctx: commands.Context, channel: discord.TextChannel = None):
    channel = channel or ctx.channel
    await channel.set_permissions(ctx.guild.default_role, send_messages=False)
    await ctx.send(embed=EmbedFactory.success("Channel Locked", f"{channel.mention} has been locked."))


@bot.hybrid_command(name="unlock", description="Unlock a channel")
@commands.has_permissions(manage_channels=True)
async def unlock(ctx: commands.Context, channel: discord.TextChannel = None):
    channel = channel or ctx.channel
    await channel.set_permissions(ctx.guild.default_role, send_messages=None)
    await ctx.send(embed=EmbedFactory.success("Channel Unlocked", f"{channel.mention} has been unlocked."))


# --- AUTOMOD ---
@bot.hybrid_command(name="automod", description="Configure automod settings")
@commands.has_permissions(administrator=True)
@app_commands.describe(action="Enable or disable")
async def automod(ctx: commands.Context, action: str):
    if action not in ("enable", "disable", "toggle"):
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Action", "Use: `enable`, `disable`, or `toggle`"),
            ephemeral=True
        )
    
    config = await db.get_automod_config(ctx.guild.id)
    
    if action == "toggle":
        new_state = not config["enabled"]
    else:
        new_state = action == "enable"
    
    await db.toggle_automod(ctx.guild.id, new_state)
    
    state = "enabled" if new_state else "disabled"
    color = Config.COLOR_SUCCESS if new_state else Config.COLOR_DANGER
    embed = EmbedFactory.base(
        f"{Icons.SHIELD} AutoMod {state.title()}",
        f"AutoMod is now **{state}** in this server.",
        color
    )
    await ctx.send(embed=embed)


# --- ECONOMY ---
@bot.hybrid_command(name="balance", description="Check your balance")
@app_commands.describe(user="The user to check (defaults to yourself)")
async def balance(ctx: commands.Context, user: discord.Member = None):
    user = user or ctx.author
    await ctx.defer()
    wallet, bank = await db.get_balance(user.id, ctx.guild.id)
    
    embed = EmbedFactory.base(f"Financial Summary: {user.display_name}", "", Config.COLOR_PRIMARY)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="💵 Wallet", value=f"**{fmt_number(wallet)}** coins", inline=True)
    embed.add_field(name="🏦 Bank", value=f"**{fmt_number(bank)}** coins", inline=True)
    embed.add_field(name="💎 Net Worth", value=f"**{fmt_number(wallet + bank)}** coins", inline=True)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="daily", description="Claim your daily reward")
async def daily(ctx: commands.Context):
    await ctx.defer()
    if not await db.can_daily(ctx.author.id, ctx.guild.id):
        return await ctx.send(
            embed=EmbedFactory.warning("Access Denied", "Daily allocation already distributed. Retry in 24h."),
        )
    
    amount, streak = await db.claim_daily(ctx.author.id, ctx.guild.id)
    
    embed = EmbedFactory.success(
        "Allocation Distributed",
        f"Received: **{fmt_number(amount)}** credits\nSequence: **{streak} cycles**"
    )
    embed.set_thumbnail(url=ctx.author.display_avatar.url)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="work", description="Work for coins")
async def work(ctx: commands.Context):
    cd = cooldowns.is_on_cooldown(ctx.author.id, "work", 3600)
    if cd is not None:
        return await ctx.send(
            embed=EmbedFactory.warning("Cooldown", f"Work again in **{cd/3600:.1f}** hours"),
            ephemeral=True
        )
    
    await ctx.defer()
    jobs = CONFIG.get("work_jobs", [
        {"name": "💻 Programmer", "min_pay": 200, "max_pay": 500},
        {"name": "🎨 Artist", "min_pay": 150, "max_pay": 400},
        {"name": "🍔 Chef", "min_pay": 100, "max_pay": 350},
        {"name": "🚗 Driver", "min_pay": 80, "max_pay": 300},
        {"name": "📚 Teacher", "min_pay": 180, "max_pay": 450},
        {"name": "🔧 Mechanic", "min_pay": 120, "max_pay": 380},
    ])
    chosen = random.choice(jobs)
    job, min_pay, max_pay = chosen["name"], chosen["min_pay"], chosen["max_pay"]
    amount = random.randint(min_pay, max_pay)
    
    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=amount)
    
    embed = EmbedFactory.success(
        "Employment Credit",
        f"Role: {job}\nCompensation: **{fmt_number(amount)}** credits"
    )
    await ctx.send(embed=embed)


@bot.hybrid_command(name="give", description="Transfer coins to another user")
@app_commands.describe(user="The user to give coins to", amount="Amount to transfer")
async def give(ctx: commands.Context, user: discord.Member, amount: int):
    if user.bot or user.id == ctx.author.id:
        return await ctx.send(embed=EmbedFactory.error("Invalid User", "You can't give money to bots or yourself."), ephemeral=True)
    
    if amount <= 0:
        return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Transfer amount must be positive."), ephemeral=True)
    
    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    if wallet < amount:
        return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", "You don't have enough coins in your wallet."), ephemeral=True)
    
    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-amount)
    await db.update_balance(user.id, ctx.guild.id, wallet_delta=amount)
    
    await ctx.send(embed=EmbedFactory.success("Transfer Successful", f"Sent **{fmt_number(amount)}** coins to {user.mention}."))


@bot.hybrid_command(name="richest", description="Richest users leaderboard")
async def richest(ctx: commands.Context):
    top = await db.get_wealth_leaderboard(ctx.guild.id)
    if not top:
        return await ctx.send("No data found.")
    
    description = []
    for i, row in enumerate(top, 1):
        user = ctx.guild.get_member(row["user_id"]) or await bot.fetch_user(row["user_id"])
        description.append(f"`{i}.` {user.mention} — **{fmt_number(row['total'])}** coins")
    
    embed = EmbedFactory.base("Wealth Concentration", "\n".join(description), Config.COLOR_PRIMARY)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="deposit", description="Deposit coins to your bank")
@app_commands.describe(amount="Amount to deposit (or 'all')")
async def deposit(ctx: commands.Context, amount: str):
    await ctx.defer()
    wallet, bank = await db.get_balance(ctx.author.id, ctx.guild.id)
    
    if amount.lower() == "all":
        amount = wallet
    else:
        try:
            amount = int(amount.replace(",", ""))
        except ValueError:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Amount", "Enter a number or 'all'"),
            )
    
    if amount <= 0 or amount > wallet:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Amount", "Not enough coins in wallet."),
        )
    
    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-amount, bank_delta=amount)
    
    embed = EmbedFactory.success(
        "Transaction Successful",
        f"Transferred **{fmt_number(amount)}** credits to secure vault."
    )
    await ctx.send(embed=embed)


@bot.hybrid_command(name="withdraw", description="Withdraw coins from your bank")
@app_commands.describe(amount="Amount to withdraw (or 'all')")
async def withdraw(ctx: commands.Context, amount: str):
    await ctx.defer()
    wallet, bank = await db.get_balance(ctx.author.id, ctx.guild.id)
    
    if amount.lower() == "all":
        amount = bank
    else:
        try:
            amount = int(amount.replace(",", ""))
        except ValueError:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Amount", "Enter a number or 'all'"),
            )
    
    if amount <= 0 or amount > bank:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Amount", "Not enough coins in bank."),
        )
    
    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=amount, bank_delta=-amount)
    
    embed = EmbedFactory.success(
        "Vault Access Granted",
        f"Retrieved **{fmt_number(amount)}** credits from storage."
    )
    await ctx.send(embed=embed)


@bot.command(name="gamble", description="Gamble your coins")
@app_commands.describe(amount="Amount to gamble")
async def gamble(ctx: commands.Context, amount: int):
    await ctx.defer()
    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    
    if amount <= 0 or amount > wallet:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Amount", "You don't have enough coins."),
        )
    
    if random.random() < 0.45:
        # Check for lucky charm
        inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
        if inv.get("lucky_charm", 0) > 0 and random.random() < 0.05: # 5% bonus chance
            pass # Already won, lucky charm just makes it more likely
        winnings = amount
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=winnings)
        embed = EmbedFactory.success(
            "Probability Outcome: Win",
            f"Yield: **{fmt_number(winnings)}** credits\nBalance: **{fmt_number(wallet + winnings)}**"
        )
    else:
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-amount)
        embed = EmbedFactory.error(
            "Probability Outcome: Loss",
            f"Deficit: **{fmt_number(amount)}** credits\nBalance: **{fmt_number(wallet - amount)}**"
        )
    
    await ctx.send(embed=embed)


@bot.command(name="rob", description="Try to rob another user")
@app_commands.describe(user="The user to rob")
@commands.cooldown(1, 1800, commands.BucketType.user)
async def rob(ctx: commands.Context, user: discord.Member):
    if user.bot or user.id == ctx.author.id:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Target", "You can't rob bots or yourself!"),
            ephemeral=True
        )

    await ctx.defer()
    target_wallet, _ = await db.get_balance(user.id, ctx.guild.id)

    if target_wallet < 100:
        return await ctx.send(
            embed=EmbedFactory.error("Too Poor", f"{user.mention} doesn't have enough coins to rob."),
            ephemeral=True
        )

    # Check for rob shield
    target_inv = await db.get_inventory(user.id, ctx.guild.id)
    if target_inv.get("rob_shield", 0) > 0:
        target_inv["rob_shield"] -= 1
        await db.update_inventory(user.id, ctx.guild.id, target_inv)
        return await ctx.send(embed=EmbedFactory.warning(
            "Robbery Foiled!",
            f"{user.mention} used a 🛡️ **Rob Shield** and blocked your attempt!"
        ))

    if random.random() < 0.4:
        amount = random.randint(50, min(500, target_wallet // 2))
        await db.update_balance(user.id, ctx.guild.id, wallet_delta=-amount)
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=amount)
        embed = EmbedFactory.success(
            "Infiltration Successful",
            f"Extracted **{fmt_number(amount)}** credits from {user.mention}."
        )
    else:
        fine = random.randint(50, 200)
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-fine)
        embed = EmbedFactory.error(
            "Security Alert",
            f"Apprehended. Penalty: **{fmt_number(fine)}** credits."
        )

    await ctx.send(embed=embed)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  ECONOMY / MINIGAMES
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@bot.command(name="serveraudit", description="AI-powered server security & organization audit")
@commands.has_permissions(administrator=True)
async def serveraudit(ctx: commands.Context):
    await ctx.defer()
    guild = ctx.guild
    
    # Analysis
    danger_perms = ["administrator", "manage_guild", "manage_roles", "manage_webhooks", "ban_members"]
    risk_roles = [r.name for r in guild.roles if any(getattr(r.permissions, p) for p in danger_perms) and not r.managed]
    inactive_channels = []
    for c in guild.text_channels[:20]: # Sample 20
        last_msg = [m async for m in c.history(limit=1)]
        if not last_msg or (discord.utils.utcnow() - last_msg[0].created_at).days > 30:
            inactive_channels.append(c.name)

    audit_data = {
        "member_count": guild.member_count,
        "risk_roles": risk_roles,
        "inactive_count": len(inactive_channels),
        "mod_weakness": "None" if any(r.name.lower() in ["staff", "mod"] for r in guild.roles) else "No dedicated Mod role detected"
    }

    ai_report = await ai.audit_guild(audit_data)
    
    # Score calculation
    sec_score = max(0, 100 - (len(risk_roles) * 5))
    org_score = max(0, 100 - (len(inactive_channels) * 10))
    
    embed = EmbedFactory.info("Server Security Audit", ai_report)
    embed.add_field(name="🛡️ Security Grade", value=f"{make_bar(sec_score, 100)} **{sec_score}%**", inline=False)
    embed.add_field(name="📂 Organization Grade", value=f"{make_bar(org_score, 100)} **{org_score}%**", inline=False)
    embed.add_field(name="⚠️ Critical Findings", value=f"Detected {len(risk_roles)} roles with high-risk permissions.", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="serverstats", description="Premium analytics dashboard")
async def serverstats(ctx: commands.Context):
    await ctx.defer()
    stats = await db.get_analytics(ctx.guild.id)
    
    total_msgs = sum(s["messages"] for s in stats)
    avg_msgs = total_msgs // len(stats) if stats else 0
    
    embed = EmbedFactory.info(f"Server Overview: {ctx.guild.name}", "")
    embed.add_field(name="👥 Population", value=f"Total: **{ctx.guild.member_count}**\nActive: **{len([m for m in ctx.guild.members if m.status != discord.Status.offline])}**", inline=True)
    embed.add_field(name="✍️ Engagement", value=f"Today: **{stats[0]['messages'] if stats else 0}** msgs\nWeekly: **{total_msgs}** msgs", inline=True)
    embed.add_field(name="🤖 Intelligence", value=f"AI Calls: **{sum(s['ai_calls'] for s in stats)}**", inline=True)
    
    # Channel heatmap
    top_channels = sorted(ctx.guild.text_channels, key=lambda c: c.position)[:3]
    embed.add_field(name="🔥 Top Channels", value="\n".join([f"#{c.name}" for c in top_channels]), inline=False)
    
    await ctx.send(embed=embed)


@bot.hybrid_command(name="profile", description="AI Personality Profiler")
async def profile(ctx: commands.Context, user: discord.Member = None):
    await ctx.defer()
    user = user or ctx.author
    user_data = await db.get_user_data(user.id, ctx.guild.id)
    rep_data = await db.get_rep(user.id, ctx.guild.id)
    
    if not user_data:
        return await ctx.send("User has no network presence data.")

    stats = {
        "messages": user_data["messages"],
        "level": user_data["level"],
        "rep": rep_data["points"]
    }
    
    personality = await ai.profile_user(user.display_name, stats)
    
    embed = EmbedFactory.info(f"Profile: {user.display_name}", personality)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Engagement Score", value=f"{user_data['level'] * 10}", inline=True)
    embed.add_field(name="Reputation", value=f"⭐ {rep_data['points']}", inline=True)
    embed.add_field(name="Social Tier", value="Premium Node" if user_data["level"] > 10 else "Standard Node", inline=True)
    
    await ctx.send(embed=embed)


@bot.command(name="osint", description="Discover digital footprints across 35+ platforms", with_app_command=False)
async def osint(ctx: commands.Context, username: str):
    await ctx.defer()
    
    targets = {
        "GitHub": f"https://github.com/{username}",
        "Reddit": f"https://www.reddit.com/user/{username}",
        "Twitch": f"https://www.twitch.tv/{username}",
        "Roblox": f"https://www.roblox.com/user.aspx?username={username}",
        "Steam": f"https://steamcommunity.com/id/{username}",
        "Pinterest": f"https://www.pinterest.com/{username}",
        "SoundCloud": f"https://soundcloud.com/{username}",
        "HuggingFace": f"https://huggingface.com/{username}",
        "DockerHub": f"https://hub.docker.com/u/{username}",
        "Instagram": f"https://www.instagram.com/{username}/",
        "TikTok": f"https://www.tiktok.com/@{username}",
        "Medium": f"https://medium.com/@{username}",
        "Behance": f"https://www.behance.net/{username}",
        "Dribbble": f"https://dribbble.com/{username}",
        "Patreon": f"https://www.patreon.com/{username}",
        "Dev.to": f"https://dev.to/{username}",
        "Keybase": f"https://keybase.io/{username}",
        "Linktree": f"https://linktr.ee/{username}",
        "Letterboxd": f"https://letterboxd.com/{username}/",
        "Spotify": f"https://open.spotify.com/user/{username}",
        "Disqus": f"https://disqus.com/by/{username}/",
        "SlideShare": f"https://www.slideshare.net/{username}",
        "TradingView": f"https://www.tradingview.com/u/{username}/",
        "Chess.com": f"https://www.chess.com/member/{username}",
        "Duolingo": f"https://www.duolingo.com/profile/{username}",
        "DailyMotion": f"https://www.dailymotion.com/{username}",
        "Archive.org": f"https://archive.org/details/@{username}",
        "Replit": f"https://replit.com/@{username}",
        "Fiverr": f"https://www.fiverr.com/{username}",
        "Freelancer": f"https://www.freelancer.com/u/{username}",
        "Vimeo": f"https://vimeo.com/{username}",
        "Pastebin": f"https://pastebin.com/u/{username}",
        "TryHackMe": f"https://tryhackme.com/p/{username}",
        "Blogger": f"https://{username}.blogspot.com",
        "Canva": f"https://www.canva.com/{username}",
        "About.me": f"https://about.me/{username}",
        "Flipboard": f"https://flipboard.com/@{username}",
        "FortniteTracker": f"https://fortnitetracker.com/profile/all/{username}"
    }

    found = []
    async with aiohttp.ClientSession(headers={"User-Agent": Config.OSINT_USER_AGENT}) as session:
        tasks = []
        for name, url in targets.items():
            tasks.append(session.get(url))
        
        platform_names = list(targets.keys())
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        for i, resp in enumerate(responses):
            if not isinstance(resp, Exception) and resp.status == 200:
                name = platform_names[i]
                url = targets[name]
                found.append(f"[{name}]({url})")

    confidence = (len(found) / len(targets)) * 100
    risk = "High" if confidence > 60 else "Low"
    
    embed = EmbedFactory.osint(username, f"Discovery scan complete for **{username}**.")
    embed.add_field(name="Found Accounts", value="\n".join(found) if found else "None", inline=False)
    embed.add_field(name="Confidence", value=f"{confidence:.1f}%", inline=True)
    embed.add_field(name="Risk Level", value=risk, inline=True)
    
    await ctx.send(embed=embed)


@bot.command(name="scanlink", description="Security analysis for URLs", with_app_command=False)
async def scanlink(ctx: commands.Context, url: str):
    await ctx.defer()
    
    is_scam = any(domain in url.lower() for domain in ["discorcl", "free-nitro", "steam-gift", "crypt-drop"])
    score = 85 if is_scam else 12
    
    embed = EmbedFactory.info("Security Scan Report", f"Target: `{url}`")
    embed.add_field(name="Threat Score", value=f"**{score}/100**", inline=True)
    embed.add_field(name="Risk Level", value="CRITICAL" if score > 70 else "SAFE", inline=True)
    embed.add_field(name="Recommendation", value="Do not open this link." if is_scam else "Proceed with caution.", inline=False)
    
    await ctx.send(embed=embed)


@bot.hybrid_command(name="rep", description="Give reputation points to a user")
async def rep(ctx: commands.Context, user: discord.Member):
    if user == ctx.author: return await ctx.send("Self-rep is not allowed.")
    if user.bot: return await ctx.send("Bots do not have reputations.")
    
    cd = cooldowns.is_on_cooldown(ctx.author.id, "rep_give", 3600)
    if cd: return await ctx.send(f"Wait **{int(cd)}s** before repping again.")

    new_total = await db.adjust_rep(user.id, ctx.guild.id, 1)
    await ctx.send(embed=EmbedFactory.success("Reputation Increased", f"{user.mention} now has **{new_total}** reputation points!"))


@bot.command(name="lore", description="Generate server lore using AI")
async def lore(ctx: commands.Context):
    await ctx.defer()
    users = [m.display_name for m in ctx.guild.members if m.status != discord.Status.offline][:5]
    channels = [c.name for c in ctx.guild.text_channels[:5]]
    
    story = await ai.generate_lore(ctx.guild.name, users, channels)
    await ctx.send(embed=EmbedFactory.info(f"Server Lore: {ctx.guild.name}", story))


class NASACommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="apod", description="NASA Astronomy Picture of the Day")
    async def apod(self, ctx: commands.Context):
        await ctx.defer()
        async with aiohttp.ClientSession() as session:
            async with session.get(f"https://api.nasa.gov/planetary/apod?api_key={Config.NASA_API_KEY}") as resp:
                data = await resp.json()
                embed = EmbedFactory.space(data.get("title", "APOD"), data.get("explanation", "")[:1000])
                embed.set_image(url=data.get("url"))
                await ctx.send(embed=embed)

    @commands.hybrid_command(name="iss", description="Track the International Space Station")
    async def iss(self, ctx: commands.Context):
        async with aiohttp.ClientSession() as session:
            async with session.get("http://api.open-notify.org/iss-now.json") as resp:
                data = await resp.json()
                pos = data["iss_position"]
                embed = EmbedFactory.space("ISS Real-time Tracking", f"Latitude: `{pos['latitude']}`\nLongitude: `{pos['longitude']}`")
                await ctx.send(embed=embed)


# --- LEVELING ---
@bot.hybrid_command(name="rank", description="View your rank card")
@app_commands.describe(user="The user to check")
async def rank(ctx: commands.Context, user: discord.Member = None):
    await ctx.defer()
    user = user or ctx.author
    data = await db.get_user_data(user.id, ctx.guild.id)
    
    if data is None:
        return await ctx.send(
            embed=EmbedFactory.info("No Data", f"{user.mention} hasn't earned any XP yet."),
        )
    
    xp = data["xp"]
    level = data["level"]
    progress, needed, pct = xp_progress_in_level(xp)
    
    embed = EmbedFactory.base(
        f"User Diagnostics: {user.display_name}",
        f"Status: **Level {level}** • Data Points: **{fmt_number(xp)}**",
        Config.COLOR_PRIMARY
    )
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(
        name="Synchronization",
        value=f"{make_bar(int(pct * 100), 100, 15)}\n`{fmt_number(progress)} / {fmt_number(needed)} XP` ({pct*100:.1f}%)",
        inline=False
    )
    embed.add_field(name="Messages", value=fmt_number(data["messages"]), inline=True)
    embed.add_field(name="Prestige", value=str(data["prestige"]), inline=True)
    embed.add_field(name="Multiplier", value=f"{data['multiplier']}x", inline=True)
    
    await ctx.send(embed=embed)


@bot.hybrid_command(name="leaderboard", description="View the XP leaderboard")
async def leaderboard(ctx: commands.Context):
    top_users = await db.get_leaderboard(ctx.guild.id, 10)
    
    if not top_users:
        return await ctx.send(
            embed=EmbedFactory.info("No Data", "No users have earned XP yet."),
            ephemeral=True
        )
    
    embed = EmbedFactory.base("Leaderboard", "Top ranking members", Config.COLOR_PRIMARY)
    
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    description = []
    
    for i, row in enumerate(top_users, 1):
        try:
            user = ctx.guild.get_member(row["user_id"]) or await bot.fetch_user(row["user_id"])
            medal = medals.get(i, f"**{i}.**")
            description.append(f"{medal} {user.mention} — Level **{row['level']}** ({fmt_number(row['xp'])} XP)")
        except:
            pass
    
    embed.description = "\n".join(description)
    await ctx.send(embed=embed)


@bot.command(name="search", description="Search for a song on YouTube")
@app_commands.describe(query="The song to search for")
async def search_cmd(ctx: commands.Context, *, query: str):
    await ctx.defer()
    loop = asyncio.get_event_loop()
    
    def _search_yt():
        with yt_dlp.YoutubeDL(ydl_options) as ydl:
            try:
                info = ydl.extract_info(f"ytsearch5:{query}", download=False, process=False) # Get top 5 results
                if not info or 'entries' not in info:
                    return []
                
                results = []
                for entry in info['entries']:
                    if entry and entry.get('title') and entry.get('webpage_url'):
                        results.append({
                            "title": entry['title'],
                            "url": entry['webpage_url'],
                            "duration": entry.get('duration', 0),
                            "uploader": entry.get('uploader', 'Unknown')
                        })
                        if len(results) >= 5: # Limit to 5 results
                            break
                return results
            except Exception as e:
                log.error(f"YouTube search error: {e}")
                return []
    
    results = await loop.run_in_executor(None, _search_yt)
    
    if not results:
        return await ctx.send(embed=EmbedFactory.error("No Results", f"Could not find any videos for **{query}**."))
    
    description = []
    for i, res in enumerate(results, 1):
        description.append(f"`{i}.` [{res['title']}]({res['url']}) by {res['uploader']} `[{fmt_duration(res['duration'])}]`")
    
    embed = EmbedFactory.music(f"YouTube Search Results for '{query}'", "\n".join(description))
    embed.set_footer(text="Use `/play <number>` to play a song from these results.")
    await ctx.send(embed=embed)
    setattr(bot, f"last_search_results_{ctx.author.id}", results) # Store results for selection


@bot.hybrid_command(name="remove", description="Remove a song from the queue by its number")
@app_commands.describe(index="The number of the song in the queue")
async def remove(ctx: commands.Context, index: int):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.queue:
        return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is empty!"), ephemeral=True)
    
    if index < 1 or index > len(player.queue):
        return await ctx.send(embed=EmbedFactory.error("Invalid Index", "Please provide a valid song number."), ephemeral=True)
    
    removed_song = player.queue.pop(index - 1)
    await ctx.send(embed=EmbedFactory.success("Removed Song", f"Removed **{removed_song.title}** from the queue."))


@bot.hybrid_command(name="jump", description="Jump to a specific song in the queue")
@app_commands.describe(index="The number of the song in the queue")
async def jump(ctx: commands.Context, index: int):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.queue:
        return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is empty!"), ephemeral=True)
    
    if index < 1 or index > len(player.queue):
        return await ctx.send(embed=EmbedFactory.error("Invalid Index", "Please provide a valid song number."), ephemeral=True)
    
    if index == 1:
        return await ctx.send(embed=EmbedFactory.info("Already Playing", "That song is already next in queue!"), ephemeral=True)
    
    # Move songs from current position to the one being jumped to, to the end of the queue
    # This simulates skipping intermediate songs
    songs_to_move = player.queue[:index-1]
    player.queue = player.queue[index-1:] + songs_to_move
    
    # Stop current song to trigger play_next
    if player.voice_client and player.voice_client.is_playing():
        player.voice_client.stop()
    
    await ctx.send(embed=EmbedFactory.success("Jumped to Song", f"Jumping to **{player.queue[0].title}**."))


@bot.hybrid_command(name="clearqueue", description="Clear all songs from the queue")
async def clearqueue(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.queue:
        return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is already empty!"), ephemeral=True)
    
    count = len(player.queue)
    player.queue.clear()
    await ctx.send(embed=EmbedFactory.success("Queue Cleared", f"Cleared **{count}** songs from the queue."))


@bot.hybrid_command(name="pause", description="Pause the current song")
async def pause(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.voice_client or not player.voice_client.is_playing():
        return await ctx.send(embed=EmbedFactory.error("Not Playing", "No music is currently playing."), ephemeral=True)
    
    player.voice_client.pause()
    player.paused = True
    await ctx.send(embed=EmbedFactory.success("Paused", "Music paused."))


@bot.hybrid_command(name="resume", description="Resume the current song")
async def resume(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.voice_client or player.voice_client.is_playing():
        return await ctx.send(embed=EmbedFactory.error("Not Paused", "Music is not paused."), ephemeral=True)
    
    player.voice_client.resume()
    player.paused = False
    await ctx.send(embed=EmbedFactory.success("Resumed", "Music resumed."))


# --- MUSIC ---
async def search_youtube(query: str, requester_id: int) -> Optional[Song]:
    loop = asyncio.get_event_loop()
    
    def _search():
        # Use ytsearch1: to get the top search result, mimicking the first 'pop up' on YouTube.
        # This ensures that even if a full URL isn't provided, the most relevant YouTube result is chosen.
        processed_query = query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"
        with yt_dlp.YoutubeDL(ydl_options) as ydl:
            try:
                # process=True ensures we get the actual stream URL for the best format
                info = ydl.extract_info(processed_query, download=False, process=True)
                if not info:
                    return None
                
                if 'entries' in info:
                    if not info['entries']:
                        return None
                    info = info['entries'][0]

                return Song(
                    title=info.get('title', 'Unknown'), # Fallback to 'Unknown' if title is missing
                    url=info.get('url'), # Use the best direct stream URL selected by yt-dlp
                    webpage=info.get('webpage_url', info.get('url', '')),
                    duration=info.get('duration', 0),
                    thumbnail=info.get('thumbnail'),
                    uploader=info.get('uploader', 'Unknown'),
                    requester=requester_id
                )
            except Exception as e:
                log.error(f"Search error: {e}")
                return None

    try:
        return await loop.run_in_executor(None, _search)
    except Exception as e:
        log.error(f"YouTube search error: {e}")
        return None


async def play_next(player: MusicPlayer):
    # Resolve lazy songs (Spotify tracks without URLs)
    if player.queue and player.queue[0].url is None:
        song_placeholder = player.queue[0] # This is a Song object with query set
        resolved_song = await search_youtube(song_placeholder.query, song_placeholder.requester)
        if resolved_song:
            player.queue[0] = resolved_song
        else:
            # If resolution fails, skip it
            player.queue.pop(0)
            return await play_next(player)
    
    # If the player is paused, don't advance the queue
    if player.paused:
        return

    if player.loop_mode == "song" and player.current:
        song = player.current
    elif player.loop_mode == "queue" and player.current:
        player.queue.append(player.current)
        song = player.queue.pop(0)
    else:
        if not player.queue:
            player.current = None
            return
        song = player.queue.pop(0)

    if player.current:
        player.history.insert(0, player.current)
        player.history = player.history[:10]

    player.current = song
    
    try:
        source = discord.PCMVolumeTransformer(
            discord.FFmpegPCMAudio(song.url, **ffmpeg_options),
            volume=player.volume
        )
        
        def handle_next(error):
            if error:
                log.error(f"Player error: {error}")
            bot.loop.create_task(on_song_end(player))
            
        player.voice_client.play(source, after=handle_next)
    except Exception as e:
        log.error(f"Play error: {e}")
        await player.text_channel.send(embed=EmbedFactory.error("Playback Error", f"Could not play **{song.title}**. Skipping..."))
        await play_next(player)


async def on_song_end(player: MusicPlayer):
    await asyncio.sleep(0.5)
    await play_next(player)
    
    if player.text_channel and player.current:
        try:
            embed = build_now_playing_embed(player)
            if player.player_message and player.player_message.channel == player.text_channel: # Only edit if in the same channel
                await player.player_message.edit(embed=embed, view=MusicControls(player.guild_id))
        except:
            pass
            
@bot.hybrid_command(name="play", description="Play a song from YouTube or a search query")
@app_commands.describe(query="Song name or URL (YouTube or Spotify)")
async def play(ctx: commands.Context, *, query: str):
    if not ctx.author.voice:
        return await ctx.send(
            embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"),
            ephemeral=True
        )
    
    await ctx.defer()
    
    player = bot.players.get(ctx.guild.id)
    if not player:
        player = MusicPlayer(ctx.guild.id)
        bot.players[ctx.guild.id] = player
    
    if not player.voice_client:
        if not HAS_PYNACL:
            return await ctx.send(embed=EmbedFactory.error("Voice Unavailable", "PyNaCl is not installed. Install with `pip install PyNaCl` to enable voice features."), ephemeral=True)
        try:
            player.voice_client = await ctx.author.voice.channel.connect()
        except discord.Forbidden:
            return await ctx.send(
                embed=EmbedFactory.error("Cannot Join", "I don't have permission to join that channel.")
            )
    
    player.text_channel = ctx.channel
    
    # Store search results for selection by number
    # Check if the query is a number referring to a search result
    if query.isdigit():
        search_results = getattr(bot, f"last_search_results_{ctx.author.id}", None)
        if search_results and 1 <= int(query) <= len(search_results):
            query = search_results[int(query) - 1]['url']
        else:
            return await ctx.send(embed=EmbedFactory.error("Invalid Selection", "Please use `/search` first or provide a direct URL/song name."), ephemeral=True)

    # YouTube or direct URL
    song = await search_youtube(query, ctx.author.id)
    
    if not song:
        return await ctx.send(
            embed=EmbedFactory.error("Not Found", f"Could not find: **{query}**")
        )
    
    if player.is_playing() or (player.voice_client and player.voice_client.is_paused()):
        player.add_song(song)
        embed = EmbedFactory.music("Added to Queue", f"**{song.title}**\nPosition: #{len(player.queue)}")
        await ctx.send(embed=embed)
    else:
        player.add_song(song)
        await play_next(player)
        embed = build_now_playing_embed(player)
        msg = await ctx.send(embed=embed, view=MusicControls(ctx.guild.id))
        player.player_message = msg



@bot.hybrid_command(name="spotify", description="Play music from Spotify (tracks or playlists)")
@app_commands.describe(url="Spotify track or playlist URL")
async def spotify_cmd(ctx: commands.Context, url: str):
    if not ctx.author.voice:
        return await ctx.send(
            embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"),
            ephemeral=True
        )
    
    await ctx.defer()
    
    player = bot.players.get(ctx.guild.id)
    if not player:
        player = MusicPlayer(ctx.guild.id)
        bot.players[ctx.guild.id] = player
    
    if not player.voice_client:
        if not HAS_PYNACL:
            return await ctx.send(embed=EmbedFactory.error("Voice Unavailable", "PyNaCl is not installed. Install with `pip install PyNaCl` to enable voice features."), ephemeral=True)
        try:
            player.voice_client = await ctx.author.voice.channel.connect()
        except discord.Forbidden:
            return await ctx.send(
                embed=EmbedFactory.error("Cannot Join", "I don't have permission to join that channel.")
            )
    
    player.text_channel = ctx.channel
    
    if not spotify.available:
        return await ctx.send(
            embed=EmbedFactory.error("Spotify Not Configured", "Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in .env")
        )
    
    # Check for Spotify track URL
    track_match = re.search(r'track[/:]([a-zA-Z0-9]{22})', url)
    if track_match:
        track_info = await spotify.get_track_info(track_match.group(1))
        if track_info:
            # For a single track, resolve YouTube URL immediately
            song = await search_youtube(track_info["query"], ctx.author.id)
            if song:
                player.add_song(song)
                if not player.is_playing():
                    await play_next(player)
                    return await ctx.send(embed=build_now_playing_embed(player))
                return await ctx.send(embed=EmbedFactory.music("Added to Queue", f"**{song.title}**"))
        return await ctx.send(embed=EmbedFactory.error("Not Found", "Could not find that Spotify track on YouTube."))

    # Check for Spotify playlist URL
    playlist_match = re.search(r'playlist[/:]([a-zA-Z0-9]{22})', url)
    if playlist_match:
        tracks = await spotify.get_playlist_tracks(playlist_match.group(1))
        if not tracks:
            return await ctx.send(embed=EmbedFactory.error("No Tracks", "Could not load playlist. Is it public?"))
        
        for track in tracks:
            # Add as placeholder to avoid massive search delay
            player.add_song(Song(
                title=track["title"], url=None, webpage="", duration=0, 
                thumbnail=None, uploader="Spotify", requester=ctx.author.id, query=track["query"]
            ))
        if not player.is_playing():
            await play_next(player)
        return await ctx.send(embed=EmbedFactory.success("Playlist Loaded", f"Added **{len(tracks)}** tracks from Spotify."))

    return await ctx.send(embed=EmbedFactory.error("Invalid Spotify URL", "Please provide a valid Spotify track or playlist URL."))


@bot.hybrid_command(name="skip", description="Skip the current song")
async def skip(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.voice_client or not player.voice_client.is_playing():
        return await ctx.send(
            embed=EmbedFactory.error("Nothing Playing", "There's no song to skip."),
            ephemeral=True
        )
    
    player.voice_client.stop()
    await ctx.send(embed=EmbedFactory.success("Skipped", "⏭️ Skipped to the next song."))


@bot.hybrid_command(name="stop", description="Stop the music and leave")
async def stop(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.voice_client:
        return await ctx.send(
            embed=EmbedFactory.error("Not Playing", "I'm not playing anything."),
            ephemeral=True
        )
    
    player.queue.clear()
    player.current = None
    await player.voice_client.disconnect()
    bot.players.pop(ctx.guild.id, None)
    
    await ctx.send(embed=EmbedFactory.success("Stopped", "⏹️ Music stopped and disconnected."))


@bot.hybrid_command(name="queue", description="View the music queue")
async def queue_cmd(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.queue:
        return await ctx.send(
            embed=EmbedFactory.info("Empty Queue", "The queue is empty!"),
            ephemeral=True
        )
    
    items = []
    for i, song in enumerate(player.queue[:15], 1):
        items.append(f"`{i}.` **{song.title}** `[{fmt_duration(song.duration)}]`")
    
    if len(player.queue) > 15:
        items.append(f"\n*...and {len(player.queue) - 15} more*")
    
    embed = EmbedFactory.music(f"Music Queue ({len(player.queue)} songs)", "\n".join(items))
    await ctx.send(embed=embed)

@bot.hybrid_command(name="musichistory", description="View recently played songs")
async def musichistory(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.history:
        return await ctx.send(embed=EmbedFactory.info("No History", "No songs have been played yet."), ephemeral=True)
    
    items = []
    for i, song in enumerate(player.history, 1):
        items.append(f"`{i}.` **{song.title}**")
    
    embed = EmbedFactory.music("Music History (Last 10)", "\n".join(items))
    await ctx.send(embed=embed)


@bot.hybrid_command(name="nowplaying", description="Show the currently playing song")
async def nowplaying(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.current:
        return await ctx.send(
            embed=EmbedFactory.info("Nothing Playing", "Use `/play` to start music!"),
            ephemeral=True
        )
    
    embed = build_now_playing_embed(player)
    await ctx.send(embed=embed, view=MusicControls(ctx.guild.id))



@bot.hybrid_command(name="volume", description="Set the volume (0-200)")
@app_commands.describe(level="Volume level (0-200)")
async def volume(ctx: commands.Context, level: int):
    if level < 0 or level > 200:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Volume", "Volume must be 0-200"),
            ephemeral=True
        )
    
    player = bot.players.get(ctx.guild.id)
    if not player:
        return await ctx.send(
            embed=EmbedFactory.error("Not Playing", "No music is playing."),
            ephemeral=True
        )
    
    player.volume = level / 100
    if player.voice_client and player.voice_client.source:
        player.voice_client.source.volume = player.volume
    
    await ctx.send(embed=EmbedFactory.success("Volume Changed", f"Set to **{level}%**"))


@bot.hybrid_command(name="loop", description="Toggle loop mode")
async def loop(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player:
        return await ctx.send(
            embed=EmbedFactory.error("Not Playing", "No music is playing."),
            ephemeral=True
        )
    
    modes = ["off", "song", "queue"]
    current_idx = modes.index(player.loop_mode)
    player.loop_mode = modes[(current_idx + 1) % 3]
    
    labels = {"off": "➡️ Off", "song": "🔂 Song", "queue": "🔁 Queue"}
    
    await ctx.send(embed=EmbedFactory.success("Loop Mode", f"Loop: **{labels[player.loop_mode]}**"))


@bot.hybrid_command(name="shuffle", description="Toggle shuffle mode")
async def shuffle_cmd(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player:
        return await ctx.send(
            embed=EmbedFactory.error("Not Playing", "No music is playing."),
            ephemeral=True
        )
    
    player.shuffle = not player.shuffle
    if player.shuffle and len(player.queue) > 1:
        random.shuffle(player.queue)
    
    state = "enabled" if player.shuffle else "disabled"
    await ctx.send(embed=EmbedFactory.success("Shuffle", f"Shuffle mode is now **{state}**."))

@bot.hybrid_command(name="lyrics", description="Get lyrics for a song")
@app_commands.describe(query="The song to search for (defaults to current song)")
async def lyrics(ctx: commands.Context, *, query: str = None):
    if not Config.GENIUS_API_KEY:
        return await ctx.send(embed=EmbedFactory.error("Config Error", "Genius API Key is not set in .env"), ephemeral=True)

    await ctx.defer()
    
    if not query:
        player = bot.players.get(ctx.guild.id)
        if player and player.current:
            query = player.current.title
        else:
            return await ctx.send(embed=EmbedFactory.error("No Query", "Please provide a song name or play something first."), ephemeral=True)

    async with aiohttp.ClientSession() as session:
        # Search for the song on Genius
        search_url = f"https://api.genius.com/search?q={query}"
        headers = {"Authorization": f"Bearer {Config.GENIUS_API_KEY}"}
        
        async with session.get(search_url, headers=headers) as resp:
            if resp.status != 200:
                return await ctx.send(embed=EmbedFactory.error("API Error", "Failed to connect to Genius."), ephemeral=True)
            
            data = await resp.json()
            hits = data.get("response", {}).get("hits", [])
            if not hits:
                return await ctx.send(embed=EmbedFactory.error("Not Found", f"No lyrics found for **{query}**."), ephemeral=True)
            
            song_info = hits[0]["result"]
            song_url = song_info["url"]
            title = song_info["full_title"]
            thumbnail = song_info["header_image_thumbnail_url"]

        # Scrape the lyrics from the Genius page
        async with session.get(song_url) as resp:
            if resp.status != 200:
                return await ctx.send(embed=EmbedFactory.error("Scrape Error", "Failed to fetch lyrics page."), ephemeral=True)
            
            html = await resp.text()
            # Genius lyrics are often contained in a specific div pattern
            # We use a regex to extract content from the lyrics containers
            lyrics_data = re.findall(r'<div data-lyrics-container="true".*?>(.*?)</div>', html, re.DOTALL)
            if not lyrics_data:
                return await ctx.send(embed=EmbedFactory.error("Parse Error", "Could not extract lyrics from the page."), ephemeral=True)
            
            # Clean up HTML tags
            full_lyrics = "\n".join(lyrics_data)
            full_lyrics = re.sub(r'<br/?>', '\n', full_lyrics)
            full_lyrics = re.sub(r'<.*?>', '', full_lyrics)
            full_lyrics = full_lyrics.replace("&amp;", "&").replace("&quot;", '"').strip()

    # Split lyrics into pages for the Paginator
    chunks = textwrap.wrap(full_lyrics, 1024, replace_whitespace=False, drop_whitespace=False)
    pages = []
    for i, chunk in enumerate(chunks):
        embed = EmbedFactory.info(f"Lyrics: {title}", chunk)
        embed.set_thumbnail(url=thumbnail)
        embed.set_footer(text=f"Page {i+1}/{len(chunks)} • Provided by Genius")
        pages.append(embed)

    if len(pages) == 1:
        await ctx.send(embed=pages[0])
    else:
        view = PaginatorView(pages, ctx.author.id)
        await ctx.send(embed=pages[0], view=view)


# --- TICKETS ---
async def _send_ticket_panel(channel: discord.TextChannel):
    embed = EmbedFactory.info(
        "🎫 Support Tickets",
        "Need help? Click the button below to open a ticket.\n\n"
        "**Available Categories:**\n"
        + "\n".join(f"{data['emoji']} **{data['label']}** — {data['description']}" for data in TICKET_CATEGORIES.values())
    )
    await channel.send(embed=embed, view=TicketPanelView())

@bot.command(name="ticketpanel", description="Send the ticket panel")
@commands.has_permissions(administrator=True)
async def ticketpanel_prefix(ctx: commands.Context, channel: discord.TextChannel = None):
    channel = channel or ctx.channel
    await _send_ticket_panel(channel)
    await ctx.send(embed=EmbedFactory.success("Panel Sent", f"Ticket panel sent to {channel.mention}"), ephemeral=True)

@bot.tree.command(name="ticketpanel", description="Send the ticket panel")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(channel="Channel to send the panel to")
async def ticketpanel(interaction: discord.Interaction, channel: discord.TextChannel = None):
    channel = channel or interaction.channel
    await _send_ticket_panel(channel)
    await interaction.response.send_message(
        embed=EmbedFactory.success("Panel Sent", f"Ticket panel sent to {channel.mention}"),
        ephemeral=True
    )


# --- UTILITY ---
@bot.command(name="userinfo", description="Get information about a user")
@app_commands.describe(user="The user")
async def userinfo(ctx: commands.Context, user: discord.Member = None):
    user = user or ctx.author
    
    embed = EmbedFactory.info(f"{user.display_name}", "")
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Username", value=str(user), inline=True)
    embed.add_field(name="ID", value=str(user.id), inline=True)
    embed.add_field(name="Bot?", value="Yes" if user.bot else "No", inline=True)
    embed.add_field(name="Account Created", value=user.created_at.strftime("%b %d, %Y"), inline=True)
    embed.add_field(name="Joined", value=user.joined_at.strftime("%b %d, %Y") if user.joined_at else "N/A", inline=True)
    embed.add_field(name="Top Role", value=user.top_role.mention, inline=True)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="softban", description="Ban and immediately unban a user to clear messages")
@commands.has_permissions(kick_members=True)
@app_commands.describe(user="The user to softban", reason="Reason for softban")
async def softban(ctx: commands.Context, user: discord.Member, *, reason: str = "No reason provided"):
    if user.top_role >= ctx.author.top_role:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Softban", "You cannot softban someone with a higher role."),
            ephemeral=True
        )
    
    try:
        # Ban for 1 day to delete messages, then unban
        await user.ban(reason=f"Softban: {reason} | By: {ctx.author}", delete_message_seconds=86400)
        await ctx.guild.unban(user, reason=f"Softban: {reason} | By: {ctx.author}")
    except discord.Forbidden:
        return await ctx.send(
            embed=EmbedFactory.error("Cannot Softban", "I don't have permission to ban/unban this user."),
            ephemeral=True
        )
    except discord.HTTPException as e:
        return await ctx.send(
            embed=EmbedFactory.error("Softban Failed", f"An error occurred during softban: {e}"),
            ephemeral=True
        )
    
    embed = EmbedFactory.warning(
        "User Softbanned",
        f"**User:** {user.mention}\n**Reason:** {reason}\n**Moderator:** {ctx.author.mention}\n"
        f"Their recent messages have been cleared."
    )
    await ctx.send(embed=embed)


@bot.command(name="banner", description="Get a user's banner")
async def banner(ctx: commands.Context, user: discord.Member = None):
    user = user or ctx.author
    user = await bot.fetch_user(user.id) # Fetch to get banner
    
    if not user.banner:
        return await ctx.send(f"{user.display_name} has no banner.", ephemeral=True)
    
    embed = EmbedFactory.info(f"{user.display_name}'s Banner", "")
    embed.set_image(url=user.banner.url)
    await ctx.send(embed=embed)

@bot.command(name="serverassets", description="Get server icon/banner")
async def serverassets(ctx: commands.Context):
    guild = ctx.guild
    embed = EmbedFactory.info(f"{guild.name} Assets", "Links to current assets:")
    
    if guild.icon:
        embed.add_field(name="Icon", value=f"Download", inline=True)
    if guild.banner:
        embed.add_field(name="Banner", value=f"Download", inline=True)
    if guild.splash:
        embed.add_field(name="Splash", value=f"Download", inline=True)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="nuke", description="Clone and delete a channel")
@commands.has_permissions(administrator=True)
async def nuke(ctx: commands.Context):
    channel = ctx.channel
    new_channel = await channel.clone(reason="Nuke command")
    await new_channel.edit(position=channel.position)
    await channel.delete(reason="Nuke command")
    await new_channel.send(f"☢️ **Channel Nuked** by {ctx.author.mention}", delete_after=10)

@bot.command(name="slowmode", description="Set channel slowmode")
@commands.has_permissions(manage_channels=True)
async def slowmode(ctx: commands.Context, seconds: int):
    await ctx.channel.edit(slowmode_delay=seconds)
    await ctx.send(embed=EmbedFactory.success("Slowmode Set", f"Channel slowmode is now **{seconds}s**."))


@bot.command(name="serverinfo", description="Get information about this server")
async def serverinfo(ctx: commands.Context):
    guild = ctx.guild
    
    embed = EmbedFactory.info(f"{guild.name}", "")
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    if guild.banner:
        embed.set_image(url=guild.banner.url)
    
    embed.add_field(name="Owner", value=guild.owner.mention, inline=True)
    embed.add_field(name="Members", value=fmt_number(guild.member_count), inline=True)
    embed.add_field(name="Channels", value=len(guild.channels), inline=True)
    embed.add_field(name="Roles", value=len(guild.roles), inline=True)
    embed.add_field(name="Created", value=guild.created_at.strftime("%b %d, %Y"), inline=True)
    embed.add_field(name="Verification", value=str(guild.verification_level).title(), inline=True)
    await ctx.send(embed=embed)


@bot.command(name="avatar", description="Get a user's avatar")
@app_commands.describe(user="The user")
async def avatar(ctx: commands.Context, user: discord.Member = None):
    user = user or ctx.author
    
    embed = EmbedFactory.info(f"{user.display_name}'s Avatar", "")
    embed.set_image(url=user.display_avatar.url)
    
    formats = []
    if user.display_avatar.is_animated():
        formats.append(f"[GIF]({user.display_avatar.replace(format='gif', size=1024).url})")
    formats.append(f"[PNG]({user.display_avatar.replace(format='png', size=1024).url})")
    formats.append(f"[JPG]({user.display_avatar.replace(format='jpg', size=1024).url})")
    formats.append(f"[WEBP]({user.display_avatar.replace(format='webp', size=1024).url})")
    
    embed.description = " | ".join(formats)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="remind", description="Set a reminder")
@app_commands.describe(duration="Time (e.g., 10m, 2h, 1d)", message="What to remind you about")
async def remind(ctx: commands.Context, duration: str, *, message: str):
    time_units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    match = re.match(r"(\d+)([smhd])", duration.lower())
    if not match:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Time", "Use format: `30s`, `5m`, `2h`, `1d`"),
            ephemeral=True
        )

    seconds = int(match.group(1)) * time_units[match.group(2)]
    if seconds > 604800:
        return await ctx.send(
            embed=EmbedFactory.error("Too Long", "Maximum reminder time is 7 days."),
            ephemeral=True
        )

    trigger_at = time.time() + seconds
    await db.add_reminder(ctx.author.id, ctx.guild.id, ctx.channel.id, message, trigger_at)

    embed = EmbedFactory.success(
        "Reminder Set! ⏰",
        f"I'll remind you in **{duration}** about:\n> {message}"
    )
    await ctx.send(embed=embed, ephemeral=True)


@bot.hybrid_command(name="poll", description="Create a poll")
@app_commands.describe(question="The question", options="Options separated by commas (2-10)")
async def poll(ctx: commands.Context, question: str, options: str):
    opts = [o.strip() for o in options.split(",") if o.strip()]
    if len(opts) < 2 or len(opts) > 10:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Options", "Provide 2-10 options separated by commas."),
            ephemeral=True
        )
    
    embed = EmbedFactory.info(f"📊 {question}", "")
    reactions = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    
    for i, opt in enumerate(opts):
        embed.add_field(name=reactions[i], value=opt, inline=False)
    
    embed.set_footer(text=f"Poll by {ctx.author.display_name}")
    
    msg = await ctx.send(embed=embed)
    
    # Correctly resolve message object for reactions in Hybrid
    if ctx.interaction:
        message = await ctx.interaction.original_response()
    else:
        message = msg
    
    for i in range(len(opts)):
        await message.add_reaction(reactions[i])


@bot.command(name="8ball", description="Ask the magic 8-ball a question")
@app_commands.describe(question="Your question")
async def eightball(ctx: commands.Context, *, question: str):
    responses = CONFIG.get("8ball_responses", [
        "Data indicates: Yes.", "Logic dictates affirmative.", "Calculated probability: Certain.",
        "Outcome likely.", "Sources verify.", "Analysis suggests: Yes.",
        "Probability high.", "System confirms.", "Affirmative.", "Signs point to confirmation.",
        "Data inconclusive, retry.", "Request queued, ask later.", "Confidential data, cannot disclose.",
        "Unable to predict current vector.", "Concentrate and re-run query.",
        "Negative probability.", "Analysis suggests: No.", "Calculated probability: Unlikely.",
        "Outlook negative.", "Data indicates failure."
    ])
    
    embed = EmbedFactory.info("Magic 8-Ball", f"**Question:** {question}\n**Answer:** {random.choice(responses)}")
    await ctx.send(embed=embed)


@bot.command(name="roll", description="Roll dice")
@app_commands.describe(notation="Dice notation (e.g., 2d6)")
async def roll(ctx: commands.Context, notation: str = "1d6"):
    match = re.match(r"(\d+)d(\d+)", notation.lower())
    if not match:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Format", "Use format like `2d6` or `1d20`"),
            ephemeral=True
        )
    
    num_dice = int(match.group(1))
    sides = int(match.group(2))
    
    if num_dice > 20 or sides > 1000:
        return await ctx.send(
            embed=EmbedFactory.error("Too Large", "Max 20 dice, max 1000 sides."),
            ephemeral=True
        )
    
    rolls = [random.randint(1, sides) for _ in range(num_dice)]
    total = sum(rolls)
    
    embed = EmbedFactory.info(f"🎲 Rolling {notation}", "")
    embed.add_field(name="Rolls", value=", ".join(map(str, rolls)) if num_dice <= 20 else f"{num_dice} dice rolled", inline=False)
    embed.add_field(name="Total", value=f"**{total}**", inline=True)
    await ctx.send(embed=embed)


@bot.command(name="coinflip", description="Flip a coin") #
@app_commands.describe(bet="Optional amount to gamble")
async def coinflip(ctx: commands.Context, bet: int = 0):
    if bet > 0:
        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
        if wallet < bet: return await ctx.send("Not enough coins.", ephemeral=True)

    result = random.choice(["Heads", "Tails"])
    if bet > 0:
        win = random.choice([True, False]) # 50/50
        actual_result = result if win else ("Tails" if result == "Heads" else "Heads")
        delta = bet if win else -bet
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=delta)
        msg = f"The coin landed on **{actual_result}**! You {'won' if win else 'lost'} **{fmt_number(bet)}** coins."
    else:
        msg = f"The coin landed on **{result}**."
    
    await ctx.send(embed=EmbedFactory.info("Coin Flip", msg))

@bot.command(name="meme", description="Get a random meme")
async def meme(ctx: commands.Context):
    async with aiohttp.ClientSession() as session:
        async with session.get("https://meme-api.com/gimme") as resp:
            data = await resp.json()
            embed = EmbedFactory.base(data['title'], "")
            embed.set_image(url=data['url'])
            embed.set_footer(text=f"r/{data['subreddit']}")
            await ctx.send(embed=embed)

@bot.command(name="fact", description="Get a random interesting fact")
async def fact(ctx: commands.Context):
    async with aiohttp.ClientSession() as session:
        async with session.get("https://uselessfacts.jsph.pl/random.json?language=en") as resp:
            data = await resp.json()
            await ctx.send(embed=EmbedFactory.info("Did you know?", data['text']))

@bot.command(name="membercount", description="Show member statistics")
async def membercount(ctx: commands.Context):
    guild = ctx.guild
    total = guild.member_count
    bots = sum(1 for m in guild.members if m.bot)
    humans = total - bots
    
    embed = EmbedFactory.info(f"Members in {guild.name}", "")
    embed.add_field(name="Total", value=fmt_number(total))
    embed.add_field(name="Humans", value=fmt_number(humans))
    embed.add_field(name="Bots", value=fmt_number(bots))
    await ctx.send(embed=embed)

@bot.command(name="slots", description="Play the slot machine")
@app_commands.describe(bet="Amount to bet")
async def slots(ctx: commands.Context, bet: int):
    await ctx.defer()
    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    
    if bet <= 0 or bet > wallet:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Bet", "Not enough coins."),
        )
    
    symbols = ["🍒", "🍋", "🍊", "🍇", "⭐", "💎", "7️⃣"]
    weights = [30, 25, 20, 15, 5, 3, 2]
    
    reels = random.choices(symbols, weights=weights, k=3)
    
    if reels[0] == reels[1] == reels[2]:
        if reels[0] == "💎":
            multiplier = 10
        elif reels[0] == "7️⃣":
            multiplier = 7
        else:
            multiplier = 5
        winnings = bet * multiplier
        result_text = f"🎉 **JACKPOT!** You won {fmt_number(winnings)} coins! ({multiplier}x)"
        color = Config.COLOR_SUCCESS
    elif reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
        winnings = bet * 2
        result_text = f"✨ Two match! You won {fmt_number(winnings)} coins!"
        color = Config.COLOR_WARNING
    else:
        winnings = -bet
        result_text = f"💸 No match. You lost {fmt_number(bet)} coins."
        color = Config.COLOR_DANGER
    
    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=winnings)
    
    display = " | ".join(reels)
    embed = EmbedFactory.base("🎰 Slot Machine", f"**[ {display} ]**\n\n{result_text}", color)
    await ctx.send(embed=embed)


@bot.command(name="blackjack", description="Play blackjack")
@app_commands.describe(bet="Amount to bet")
async def blackjack(ctx: commands.Context, bet: int):
    await ctx.defer()
    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    
    if bet <= 0 or bet > wallet:
        return await ctx.send(
            embed=EmbedFactory.error("Invalid Bet", "Not enough coins."),
        )
    
    deck = []
    for suit in ["♠", "♥", "♦", "♣"]:
        for value in ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]:
            deck.append(f"{suit}{value}")
    random.shuffle(deck)
    
    def hand_value(hand):
        value = 0
        aces = 0
        for card in hand:
            if card[1:] in ("J", "Q", "K"):
                value += 10
            elif card[1:] == "A":
                aces += 1
                value += 11
            else:
                value += int(card[1:])
        while value > 21 and aces:
            value -= 10
            aces -= 1
        return value
    
    player_hand = [deck.pop(), deck.pop()]
    dealer_hand = [deck.pop(), deck.pop()]
    
    player_value = hand_value(player_hand)
    while player_value < 17:
        player_hand.append(deck.pop())
        player_value = hand_value(player_hand)
    
    dealer_value = hand_value(dealer_hand)
    while dealer_value < 17:
        dealer_hand.append(deck.pop())
        dealer_value = hand_value(dealer_hand)
    
    if player_value > 21:
        result = f"💥 Bust! You lost {fmt_number(bet)} coins."
        winnings = -bet
        color = Config.COLOR_DANGER
    elif dealer_value > 21 or player_value > dealer_value:
        result = f"🎉 You win! +{fmt_number(bet)} coins."
        winnings = bet
        color = Config.COLOR_SUCCESS
    elif player_value == dealer_value:
        result = "🤝 Push! Bet returned."
        winnings = 0
        color = Config.COLOR_WARNING
    else:
        result = f"💔 Dealer wins. You lost {fmt_number(bet)} coins."
        winnings = -bet
        color = Config.COLOR_DANGER
    
    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=winnings)
    
    embed = EmbedFactory.base(
        "🃏 Blackjack — Result",
        f"**Your hand:** {' '.join(player_hand)} ({player_value})\n"
        f"**Dealer:** {' '.join(dealer_hand)} ({dealer_value})\n\n{result}",
        color
    )
    await ctx.send(embed=embed)


@bot.command(name="time", description="Get the current time for a specified city")
@app_commands.describe(city="The city to get the time for")
async def time_cmd(ctx: commands.Context, *, city: str):
    await ctx.defer()
    try:
        # Use a timezone API or a simple lookup for common cities
        # For a more robust solution, integrate with a dedicated timezone API
        # For now, a simple approach using a public API that provides timezone info
        async with aiohttp.ClientSession() as session:
            # Using WorldTimeAPI for simplicity, but it's not exhaustive
            response = await session.get(f"http://worldtimeapi.org/api/timezone/America/New_York") # Placeholder
            # A better approach would be to search for the city's timezone
            # For example, using a geocoding API to get lat/lon, then a timezone API
            
            # Fallback for now:
            if city.lower() == "london":
                tz = timezone(timedelta(hours=1)) # BST
            elif city.lower() == "tokyo":
                tz = timezone(timedelta(hours=9))
            elif city.lower() == "new york":
                tz = timezone(timedelta(hours=-4)) # EDT
            else:
                tz = timezone(timedelta(hours=0)) # UTC as default fallback

            current_time = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S %Z%z")
            await ctx.send(embed=EmbedFactory.info(f"Current Time in {city.title()}", f"**{current_time}**"))
    except Exception as e:
        await ctx.send(embed=EmbedFactory.error("Error", f"Could not get time for {city}. Error: {e}"))

# --- UTILITY ---
@bot.command(name="weather", description="Get current weather for a city")
@app_commands.describe(city="City name")
async def weather(ctx: commands.Context, *, city: str):
    if not Config.OPENWEATHER_API_KEY:
        return await ctx.send(embed=EmbedFactory.error("API Key Missing", "OpenWeatherMap API key not set in .env"), ephemeral=True)
    
    await ctx.defer()
    
    base_url = "http://api.openweathermap.org/data/2.5/weather?"
    complete_url = f"{base_url}appid={Config.OPENWEATHER_API_KEY}&q={city}&units=metric"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(complete_url) as resp:
            if resp.status != 200:
                return await ctx.send(embed=EmbedFactory.error("Error", "Could not find weather for that city."), ephemeral=True)
            
            data = await resp.json()
            
            main = data["main"]
            weather_desc = data["weather"][0]["description"]
            temp = main["temp"]
            feels_like = main["feels_like"]
            humidity = main["humidity"]
            wind_speed = data["wind"]["speed"]
            
            embed = EmbedFactory.info(f"Weather in {city.title()}", f"**Description:** {weather_desc.title()}\n"
                                                                    f"**Temperature:** {temp}°C (Feels like: {feels_like}°C)\n"
                                                                    f"**Humidity:** {humidity}%\n"
                                                                    f"**Wind Speed:** {wind_speed} m/s")
            await ctx.send(embed=embed)


@bot.command(name="translate", description="Translate text to another language")
@app_commands.describe(text="Text to translate", to_lang="Target language code (e.g., es, fr, de)", from_lang="Source language code (default: auto)")
async def translate(ctx: commands.Context, *, text: str, to_lang: str = "en", from_lang: str = "auto"):
    if not Config.TRANSLATE_API_KEY:
        return await ctx.send(embed=EmbedFactory.error("API Key Missing", "Translation API key not set in .env"), ephemeral=True)
    
    await ctx.defer()
    
    # Using Google Cloud Translation API (requires setup and billing)
    # For a free alternative, you might need to find a public API or self-host LibreTranslate
    # This example assumes Google Cloud Translation API
    
    url = "https://translation.googleapis.com/language/translate/v2"
    params = {
        "key": Config.TRANSLATE_API_KEY,
        "q": text,
        "target": to_lang,
        "source": from_lang if from_lang != "auto" else None
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=params) as resp:
            if resp.status != 200:
                error_data = await resp.json()
                log.error(f"Translation API error: {error_data}")
                return await ctx.send(embed=EmbedFactory.error("Translation Error", "Could not translate text. Check API key and language codes."), ephemeral=True)
            
            data = await resp.json()
            translated_text = data["data"]["translations"][0]["translatedText"]
            
            embed = EmbedFactory.info("🌐 Translation", f"**Original ({from_lang}):** {text}\n**Translated ({to_lang}):** {translated_text}")
            await ctx.send(embed=embed)


@bot.command(name="define", description="Get the definition of a word")
@app_commands.describe(word="The word to define")
async def define(ctx: commands.Context, *, word: str):
    await ctx.defer()
    
    url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                return await ctx.send(embed=EmbedFactory.error("Not Found", f"Could not find a definition for **{word}**."), ephemeral=True)
            
            data = await resp.json()
            
            if not isinstance(data, list) or not data:
                return await ctx.send(embed=EmbedFactory.error("Not Found", f"Could not find a definition for **{word}**."), ephemeral=True)
            
            entry = data[0]
            
            title = entry.get("word", word).capitalize()
            phonetic = entry.get("phonetic", "")
            
            description = f"*{phonetic}*\n\n" if phonetic else ""
            
            for meaning in entry.get("meanings", []):
                part_of_speech = meaning.get("partOfSpeech", "")
                definitions = meaning.get("definitions", [])
                
                if definitions:
                    description += f"**{part_of_speech.capitalize()}**\n"
                    for i, definition in enumerate(definitions[:3]): # Limit to 3 definitions
                        description += f"{i+1}. {definition.get('definition')}\n"
                    description += "\n"
            
            embed = EmbedFactory.info(f"📖 Definition: {title}", description.strip())
            await ctx.send(embed=embed)


@bot.command(name="calculate", description="Evaluate a mathematical expression")
@app_commands.describe(expression="The mathematical expression to evaluate")
async def calculate(ctx: commands.Context, *, expression: str):
    await ctx.defer()
    
    # Basic sanitization to prevent arbitrary code execution
    allowed_chars = "0123456789+-*/(). "
    if not all(c in allowed_chars for c in expression):
        return await ctx.send(embed=EmbedFactory.error("Invalid Expression", "Only numbers and basic operators (+-*/()) are allowed."), ephemeral=True)
    
    try:
        # Using eval() with extreme caution and sanitization
        result = eval(expression)
        embed = EmbedFactory.info("🧮 Calculator", f"**Expression:** `{expression}`\n**Result:** `{result}`")
        await ctx.send(embed=embed)
    except (SyntaxError, TypeError, NameError, ZeroDivisionError) as e:
        embed = EmbedFactory.error("Calculation Error", f"Invalid expression or calculation error: `{e}`")
        await ctx.send(embed=embed, ephemeral=True)


# --- FUN & GAMES ---
class HangmanGame:
    def __init__(self, word: str):
        self.word = word.lower()
        self.guessed_letters = set()
        self.display_guesses = set() # To display only unique, valid letter guesses
        self.incorrect_guesses = 0
        self.max_incorrect_guesses = 6
    
    def display_word(self) -> str:
        return " ".join([c if c in self.guessed_letters else "_" for c in self.word])
    
    def guess(self, letter: str) -> bool:
        letter = letter.lower()
        if letter in self.guessed_letters:
            return False # Already guessed
        
        self.display_guesses.add(letter)
        self.guessed_letters.add(letter)
        if letter in self.word:
            return True
        else:
            self.incorrect_guesses += 1
            return False
            
    def is_won(self) -> bool:
        return all(c in self.guessed_letters for c in self.word)
    
    def is_lost(self) -> bool:
        return self.incorrect_guesses >= self.max_incorrect_guesses


@bot.command(name="hangman", description="Play a game of Hangman")
async def hangman(ctx: commands.Context):
    if ctx.guild.id in bot.hangman_games:
        return await ctx.send(embed=EmbedFactory.warning("Game in Progress", "A Hangman game is already active in this server."), ephemeral=True)
    
    await ctx.defer()
    
    words = ["python", "discord", "programming", "developer", "challenge", "gemini", "claude"]
    word_to_guess = random.choice(words)
    
    game = HangmanGame(word_to_guess)
    bot.hangman_games[ctx.guild.id] = game
    
    embed = EmbedFactory.info("🎮 Hangman", f"**Word:** `{game.display_word()}`\n"
                                            f"**Incorrect Guesses:** {game.incorrect_guesses}/{game.max_incorrect_guesses}\n"
                                            f"**Guessed Letters:** {', '.join(sorted(game.display_guesses)) or 'None'}\n\n"
                                            f"Guess a letter using `/guess_letter <letter>`!")
    await ctx.send(embed=embed)


@bot.command(name="guess_letter", description="Guess a letter in the Hangman game")
@app_commands.describe(letter="The letter to guess")
async def guess_letter(ctx: commands.Context, letter: str):
    game = bot.hangman_games.get(ctx.guild.id)
    if not game:
        return await ctx.send(embed=EmbedFactory.error("No Game", "No Hangman game is active. Start one with `/hangman`."), ephemeral=True)
    
    if not letter.isalpha() or len(letter) != 1:
        return await ctx.send(embed=EmbedFactory.error("Invalid Guess", "Please guess a single letter."), ephemeral=True)
    
    await ctx.defer()
    
    if game.guess(letter):
        if game.is_won():
            embed = EmbedFactory.success("🎉 You Won!", f"The word was **{game.word.upper()}**! You guessed it!")
            await ctx.send(embed=embed)
            del bot.hangman_games[ctx.guild.id]
        else:
            embed = EmbedFactory.info("🎮 Hangman", f"**Good guess!**\n**Word:** `{game.display_word()}`\n"
                                                    f"**Incorrect Guesses:** {game.incorrect_guesses}/{game.max_incorrect_guesses}\n"
                                                    f"**Guessed Letters:** {', '.join(sorted(game.display_guesses))}")
            await ctx.send(embed=embed)
    else:
        if game.is_lost():
            embed = EmbedFactory.error("Game Over", f"You ran out of guesses! The word was **{game.word.upper()}**.")
            await ctx.send(embed=embed)
            del bot.hangman_games[ctx.guild.id]
        else:
            embed = EmbedFactory.warning("🎮 Hangman", f"**Incorrect guess!**\n**Word:** `{game.display_word()}`\n"
                                                      f"**Incorrect Guesses:** {game.incorrect_guesses}/{game.max_incorrect_guesses}\n"
                                                      f"**Guessed Letters:** {', '.join(sorted(game.display_guesses))}")
            await ctx.send(embed=embed)


class TicTacToeButton(discord.ui.Button['TicTacToeView']): #
    def __init__(self, x: int, y: int): #
        super().__init__(style=discord.ButtonStyle.secondary, label='\u200b', row=y) #
        self.x = x #
        self.y = y #

    async def callback(self, interaction: discord.Interaction): #
        view = self.view #
        if interaction.user.id != view.current_player.id: #
            return await interaction.response.send_message("It's not your turn!", ephemeral=True) #

        content = "❌" if view.turn == 'X' else "⭕" #
        self.label = content #
        self.style = discord.ButtonStyle.danger if view.turn == 'X' else discord.ButtonStyle.success #
        self.disabled = True #
        
        view.board[self.y][self.x] = view.turn #
        
        if view.check_win(): #
            for child in view.children: child.disabled = True #
            await interaction.response.edit_message(content=f"🎉 {view.current_player.mention} Wins!", view=view) #
            view.stop() #
            return #

        if view.check_tie(): #
            await interaction.response.edit_message(content="🤝 It's a tie!", view=view) #
            view.stop() #
            return #

        view.turn = 'O' if view.turn == 'X' else 'X' #
        view.current_player = view.p2 if view.turn == 'O' else view.p1 #
        await interaction.response.edit_message(content=f"It's {view.current_player.mention}'s turn!", view=view) #

class TicTacToeView(discord.ui.View): #
    def __init__(self, p1, p2): #
        super().__init__(timeout=60) #
        self.p1 = p1 #
        self.p2 = p2 #
        self.turn = 'X' #
        self.current_player = p1 #
        self.board = [['' for _ in range(3)] for _ in range(3)] #
        for y in range(3): #
            for x in range(3): #
                self.add_item(TicTacToeButton(x, y)) #

    def check_win(self): #
        # Rows/Cols
        for i in range(3): #
            if self.board[i][0] == self.board[i][1] == self.board[i][2] != '': return True #
            if self.board[0][i] == self.board[1][i] == self.board[2][i] != '': return True #
        # Diagonals
        if self.board[0][0] == self.board[1][1] == self.board[2][2] != '': return True #
        if self.board[0][2] == self.board[1][1] == self.board[2][0] != '': return True #
        return False #

    def check_tie(self): #
        return all(cell != '' for row in self.board for cell in row) #

@bot.command(name="tictactoe", description="Start a game of Tic-Tac-Toe")
@app_commands.describe(opponent="The user to play against")
async def tictactoe(ctx: commands.Context, opponent: discord.Member):
    if opponent.bot or opponent.id == ctx.author.id:
        return await ctx.send(embed=EmbedFactory.error("Invalid Opponent", "You cannot play against bots or yourself."), ephemeral=True)

    view = TicTacToeView(ctx.author, opponent)
    await ctx.send(f"❌ {ctx.author.mention} vs ⭕ {opponent.mention}\nIt's {ctx.author.mention}'s turn!", view=view)

class RPSView(discord.ui.View):
    def __init__(self, author):
        super().__init__(timeout=30)
        self.author = author

    @discord.ui.button(label="Rock", emoji="🪨", style=discord.ButtonStyle.primary)
    async def rock(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "rock")

    @discord.ui.button(label="Paper", emoji="📄", style=discord.ButtonStyle.primary)
    async def paper(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "paper")

    @discord.ui.button(label="Scissors", emoji="✂️", style=discord.ButtonStyle.primary)
    async def scissors(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "scissors")

    async def play(self, interaction: discord.Interaction, user_choice):
        if interaction.user.id != self.author.id:
            return await interaction.response.send_message("Not your game!", ephemeral=True)
        
        bot_choice = random.choice(["rock", "paper", "scissors"])
        if user_choice == bot_choice: result = "tie"
        elif (user_choice == "rock" and bot_choice == "scissors") or \
             (user_choice == "paper" and bot_choice == "rock") or \
             (user_choice == "scissors" and bot_choice == "paper"): result = "win"
        else: result = "loss"

        msg = f"You chose **{user_choice}**, I chose **{bot_choice}**.\n"
        if result == "win": msg += "🎉 **You win!**"
        elif result == "loss": msg += "🤖 **I win!**"
        else: msg += "🤝 **Tie!**"

        for child in self.children: child.disabled = True
        await interaction.response.edit_message(content=msg, view=self)
        self.stop()

@bot.command(name="rps", description="Play Rock Paper Scissors with buttons")
async def rps(ctx: commands.Context):
    view = RPSView(ctx.author)
    await ctx.send("Choose your weapon:", view=view)


@bot.command(name="trivia", description="Answer a trivia question")
async def trivia(ctx: commands.Context):
    await ctx.defer()
    questions = [
        ("Which planet is known as the 'Red Planet'?", ["Venus", "Mars", "Jupiter", "Saturn"], 1),
        ("What is the chemical symbol for Gold?", ["Ag", "Fe", "Au", "Pb"], 2),
        ("Who wrote the play 'Hamlet'?", ["Marlowe", "Shakespeare", "Jonson", "Webster"], 1),
        ("What is the capital of Japan?", ["Seoul", "Beijing", "Tokyo", "Bangkok"], 2),
        ("How many continents are on Earth?", ["5", "6", "7", "8"], 2),
        ("What is the largest ocean on Earth?", ["Atlantic", "Indian", "Arctic", "Pacific"], 3),
        ("What is the square root of 64?", ["6", "7", "8", "9"], 2),
        ("Who painted the Mona Lisa?", ["Van Gogh", "Picasso", "Da Vinci", "Rembrandt"], 2),
        ("What is the most spoken language in the world?", ["English", "Spanish", "Mandarin", "Hindi"], 2),
        ("Which element has the atomic number 1?", ["Helium", "Hydrogen", "Oxygen", "Carbon"], 1),
        ("In which year did the Titanic sink?", ["1910", "1912", "1914", "1916"], 1),
        ("What is the currency of the United Kingdom?", ["Euro", "Dollar", "Pound", "Yen"], 2),
        ("Who developed the theory of relativity?", ["Newton", "Einstein", "Hawking", "Galileo"], 1),
        ("What is the capital of Australia?", ["Sydney", "Melbourne", "Canberra", "Perth"], 2),
        ("Which is the longest river in the world?", ["Amazon", "Nile", "Yangtze", "Mississippi"], 1),
        ("What is the hardest natural substance on Earth?", ["Gold", "Iron", "Diamond", "Quartz"], 2),
        ("Which country is known as the Land of the Rising Sun?", ["China", "Korea", "Japan", "Thailand"], 2),
        ("How many bits are in a byte?", ["4", "8", "16", "32"], 1),
        ("What is the largest organ in the human body?", ["Heart", "Lungs", "Liver", "Skin"], 3),
        ("Which gas do plants absorb from the atmosphere?", ["Oxygen", "Carbon Dioxide", "Nitrogen", "Hydrogen"], 1),
        ("What is the capital of Italy?", ["Venice", "Florence", "Rome", "Milan"], 2),
        ("Who was the first person to walk on the Moon?", ["Buzz Aldrin", "Neil Armstrong", "Yuri Gagarin", "John Glenn"], 1),
        ("What is the freezing point of water in Celsius?", ["-32", "0", "32", "100"], 1),
        ("Which animal is known as the 'Ship of the Desert'?", ["Horse", "Elephant", "Camel", "Llama"], 2),
        ("What is the largest desert in the world?", ["Sahara", "Gobi", "Antarctic", "Arabian"], 2),
        ("In what year did World War II end?", ["1943", "1944", "1945", "1946"], 2),
        ("What is the smallest prime number?", ["0", "1", "2", "3"], 2),
        ("Which planet has the most moons?", ["Mars", "Jupiter", "Saturn", "Neptune"], 2),
        ("What is the capital of Canada?", ["Toronto", "Vancouver", "Montreal", "Ottawa"], 3),
        ("Who discovered penicillin?", ["Fleming", "Pasteur", "Curie", "Lister"], 0),
        ("What is the chemical formula for water?", ["CO2", "H2O", "O2", "NaCl"], 1),
        ("Which country is the largest by land area?", ["USA", "China", "Russia", "Canada"], 2),
        ("What is the capital of Egypt?", ["Cairo", "Alexandria", "Luxor", "Giza"], 0),
        ("Which bird is often associated with peace?", ["Eagle", "Hawk", "Dove", "Raven"], 2),
        ("What is the process by which plants make food?", ["Respiration", "Digestion", "Photosynthesis", "Osmosis"], 2),
        ("How many strings does a standard guitar have?", ["4", "5", "6", "7"], 2),
        ("What is the capital of Brazil?", ["Rio", "Sao Paulo", "Brasilia", "Salvador"], 2),
        ("Which continent is the Sahara Desert located on?", ["Asia", "Africa", "South America", "Australia"], 1),
        ("Who wrote the Harry Potter series?", ["Tolkien", "Lewis", "Rowling", "Dahl"], 2),
        ("What is the primary gas in the Sun?", ["Oxygen", "Nitrogen", "Hydrogen", "Helium"], 2),
        ("What is the capital of Russia?", ["St Petersburg", "Moscow", "Kiev", "Minsk"], 1),
    ]
    
    question, options, correct = random.choice(questions)
    
    embed = EmbedFactory.info("🧠 Trivia", question)
    for i, opt in enumerate(options):
        embed.add_field(name=f"{chr(65+i)})", value=opt, inline=True)
    
    embed.set_footer(text="Awaiting technical input: A, B, C, or D")
    
    msg = await ctx.send(embed=embed)
    if ctx.interaction:
        message = await ctx.interaction.original_response()
    else:
        message = msg
    
    for emoji in ["🇦", "🇧", "🇨", "🇩"]:
        await message.add_reaction(emoji)

    def check(reaction, user):
        return user.id == ctx.author.id and str(reaction.emoji) in ["🇦", "🇧", "🇨", "🇩"] and reaction.message.id == message.id

    try:
        reaction, user = await bot.wait_for("reaction_add", timeout=30.0, check=check)
        index = ["🇦", "🇧", "🇨", "🇩"].index(str(reaction.emoji))
        
        if index == correct:
            await ctx.send(embed=EmbedFactory.success("Correct!", f"Well done {user.mention}! **{options[correct]}** was the right answer."))
            await db.update_balance(user.id, ctx.guild.id, wallet_delta=100)
        else:
            await ctx.send(embed=EmbedFactory.error("Wrong Answer", f"Sorry {user.mention}, the correct answer was **{options[correct]}**."))
    except asyncio.TimeoutError:
        await ctx.send(embed=EmbedFactory.warning("Time's Up!", f"Nobody answered in time. The correct answer was **{options[correct]}**."))
    finally:
        with suppress(discord.Forbidden):
            await message.clear_reactions()


@bot.command(name="guess", description="Guess the number (1-100)")
async def guess(ctx: commands.Context):
    number = random.randint(1, 100)
    embed = EmbedFactory.info("🔢 Number Guess", f"I'm thinking of a number between 1 and 100!\nType your guess in chat.")
    await ctx.send(embed=embed)
    
    def check(m):
        return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id and m.content.isdigit()
    
    attempts = 0
    while attempts < 7:
        try:
            msg = await bot.wait_for("message", check=check, timeout=60.0)
            attempts += 1
            guess_num = int(msg.content)
            
            if guess_num == number:
                await ctx.send(
                    embed=EmbedFactory.success("🎉 Correct!", f"The number was **{number}**! You got it in {attempts} attempts.")
                )
                return
            elif guess_num < number:
                await ctx.send(f"Vector: Higher (Iteration: {attempts}/7)")
            else:
                await ctx.send(f"Vector: Lower (Iteration: {attempts}/7)")
        except asyncio.TimeoutError:
            await ctx.send(
                embed=EmbedFactory.error("⏰ Timeout", f"The number was **{number}**")
            )
            return
    
    await ctx.send(
        embed=EmbedFactory.error("Game Over", f"The number was **{number}**")
    )


class FastTypeGame:
    def __init__(self, sentence: str, author_id: int):
        self.sentence = sentence
        self.author_id = author_id
        self.start_time = None
        self.end_time = None
        self.accuracy = 0.0
        self.wpm = 0.0

    def start(self):
        self.start_time = time.time()

    def end(self, user_input: str):
        self.end_time = time.time()
        duration = self.end_time - self.start_time
        
        original_words = self.sentence.split()
        input_words = user_input.split()
        
        correct_chars = 0
        total_chars = len(self.sentence)
        
        for i, word in enumerate(original_words):
            if i < len(input_words) and input_words[i] == word:
                correct_chars += len(word) + 1 # +1 for space
        
        self.accuracy = (correct_chars / total_chars) * 100 if total_chars > 0 else 0
        
        # WPM calculation: (characters / 5) / minutes
        self.wpm = (len(user_input) / 5) / (duration / 60) if duration > 0 else 0


@bot.command(name="fasttype", description="Test your typing speed")
async def fasttype(ctx: commands.Context):
    if ctx.guild.id in bot.fasttype_games:
        return await ctx.send(embed=EmbedFactory.warning("Game in Progress", "A Fast Type game is already active in this server."), ephemeral=True)
    
    await ctx.defer()
    
    sentences = [
        "The quick brown fox jumps over the lazy dog.",
        "Asynchronous programming requires complex thread management.",
        "Cryptographic protocols ensure data integrity across the network.",
        "Heuristics can improve search efficiency in large state spaces.",
        "Quantum computing leverages superposition and entanglement.",
        "Machine learning models are trained on massive datasets.",
        "Distributed systems provide high availability and fault tolerance.",
        "Full-stack development involves both front-end and back-end logic.",
        "Virtual reality creates immersive simulated environments.",
        "Cloud computing enables scalable on-demand resource provisioning."
    ]
    sentence = random.choice(sentences)
    
    game = FastTypeGame(sentence, ctx.author.id)
    bot.fasttype_games[ctx.guild.id] = game
    game.start()
    
    embed = EmbedFactory.info("⌨️ Fast Type Challenge", f"Type the following sentence as fast and accurately as you can:\n\n"
                                                        f"```\n{sentence}\n```\n"
                                                        f"Reply with your typed sentence to finish the challenge.")
    await ctx.send(embed=embed)





# --- AI ---
@bot.hybrid_command(name="ask", description="Ask the AI a question")
@app_commands.describe(question="Your question")
async def ask(ctx: commands.Context, *, question: str):
    if not ai.available:
        return await ctx.send(
            embed=EmbedFactory.error("AI Unavailable", "Set GROQ_API_KEY in .env to enable AI features."),
            ephemeral=True
        )
    
    await ctx.defer()
    
    response = await ai.chat(
        question,
        system="You are a helpful Discord bot assistant. Be concise, friendly, and use formatting where appropriate."
    )
    
    if len(response) > 2000:
        chunks = [response[i:i+1990] for i in range(0, len(response), 1990)]
        await ctx.send(embed=EmbedFactory.info("AI Response", chunks[0][:2000]))
        for chunk in chunks[1:]:
            await ctx.send(chunk)
    else:
        embed = EmbedFactory.info("AI Response", response)
        if len(embed.description) < 2000:
            await ctx.send(embed=embed)
        else:
            await ctx.send(response)

@bot.command(name="bassboost", description="Toggle bass boost filter")
async def bassboost(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player: return
    effect = FFMPEG_EFFECTS["bassboost"]
    if effect in player.filters:
        player.filters.remove(effect)
        await ctx.send("🔊 Bass boost disabled.")
    else:
        player.filters.append(effect)
        await ctx.send("🔥 Bass boost enabled.")
    if player.voice_client and player.current:
        player.voice_client.stop() # Force re-read with filter

@bot.command(name="nightcore", description="Toggle nightcore effect")
async def nightcore(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player: return
    effect = FFMPEG_EFFECTS["nightcore"]
    if effect in player.filters:
        player.filters.remove(effect)
        await ctx.send("💨 Nightcore disabled.")
    else:
        player.filters.append(effect)
        await ctx.send("⚡ Nightcore enabled.")
    if player.voice_client and player.current:
        player.voice_client.stop()

@bot.hybrid_command(name="seek", description="Seek to a specific time (e.g. 1:30)")
async def seek(ctx: commands.Context, timestamp: str):
    player = bot.players.get(ctx.guild.id)
    if not player or not player.current: return
    
    # Convert timestamp to seconds
    try:
        parts = list(map(int, timestamp.split(':')))
        seconds = parts[-1] + (parts[-2] * 60 if len(parts) > 1 else 0) + (parts[-3] * 3600 if len(parts) > 2 else 0)
    except:
        return await ctx.send("Invalid format. Use MM:SS")

    if seconds > player.current.duration:
        return await ctx.send("Timestamp exceeds song duration.")

    # Seek requires restarting the stream with -ss
    options = player.get_ffmpeg_args()
    options['before_options'] += f' -ss {seconds}'
    
    player.voice_client.stop()
    source = discord.PCMVolumeTransformer(
        discord.FFmpegPCMAudio(player.current.url, **options),
        volume=player.volume
    )
    player.voice_client.play(source, after=lambda e: bot.loop.create_task(on_song_end(player)))
    await ctx.send(f"⏩ Seeked to `{timestamp}`")

@bot.hybrid_command(name="unjail", description="Release a user from jail and restore roles")
@commands.has_permissions(administrator=True)
async def unjail(ctx: commands.Context, user: discord.Member):
    row = await db.fetch_one(
        "SELECT reason FROM infractions WHERE user_id = ? AND type = 'jail' ORDER BY created_at DESC", 
        (user.id,)
    )
    if not row:
        return await ctx.send("User is not recorded in the jail database.", ephemeral=True)
    
    role_ids = json.loads(row["reason"])
    roles = [ctx.guild.get_role(rid) for rid in role_ids if ctx.guild.get_role(rid)]
    
    await user.edit(roles=roles, reason=f"Unjailed by {ctx.author}")
    await ctx.send(embed=EmbedFactory.success("User Unjailed", f"{user.mention}'s roles have been restored."))

@bot.hybrid_command(name="jail", description="Jail a user (removes all roles)")
@commands.has_permissions(administrator=True)
async def jail(ctx: commands.Context, user: discord.Member, *, reason: str = "No reason"):
    jail_role = discord.utils.get(ctx.guild.roles, name="Jailed")
    if not jail_role:
        jail_role = await ctx.guild.create_role(name="Jailed", color=0x34495e, reason="Auto-created for Jail system")
        for channel in ctx.guild.channels:
            await channel.set_permissions(jail_role, send_messages=False, speak=False)

    # Store original roles in database as JSON before removing
    role_ids = [r.id for r in user.roles if r != ctx.guild.default_role]
    await db.execute(
        "INSERT INTO infractions (guild_id, user_id, type, reason, duration) VALUES (?, ?, ?, ?, ?)",
        (ctx.guild.id, user.id, "jail", json.dumps(role_ids), 0)
    )
    
    await user.edit(roles=[jail_role], reason=f"Jail: {reason}")
    await ctx.send(embed=EmbedFactory.error("User Jailed", f"{user.mention} has been moved to isolation."))

@bot.hybrid_command(name="playnext", description="Play a song next in the queue")
async def playnext(ctx: commands.Context, *, query: str):
    if not ctx.author.voice:
        return await ctx.send(embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"), ephemeral=True)
    
    await ctx.defer()
    player = bot.players.get(ctx.guild.id)
    if not player:
        player = MusicPlayer(ctx.guild.id)
        bot.players[ctx.guild.id] = player
    
    if not player.voice_client:
        if not HAS_PYNACL:
            return await ctx.send(embed=EmbedFactory.error("Voice Unavailable", "PyNaCl is not installed. Install with `pip install PyNaCl` to enable voice features."), ephemeral=True)
        player.voice_client = await ctx.author.voice.channel.connect()

    song = await search_youtube(query, ctx.author.id)
    if not song:
        return await ctx.send(embed=EmbedFactory.error("Not Found", f"Could not find: **{query}**"))

    player.queue.insert(0, song)
    await ctx.send(embed=EmbedFactory.music("Play Next", f"**{song.title}** will play after the current song."))

@bot.hybrid_command(name="autoplay", description="Toggle related song autoplay")
async def autoplay_toggle(ctx: commands.Context):
    player = bot.players.get(ctx.guild.id)
    if not player: return
    player.autoplay = not player.autoplay
    state = "Enabled" if player.autoplay else "Disabled"
    await ctx.send(embed=EmbedFactory.music("Autoplay", f"Autoplay is now **{state}**."))

async def unimplemented_command(ctx: commands.Context):
    """Universal placeholder for commands currently under development."""
    await ctx.send(embed=EmbedFactory.warning("Under Development", "This command is currently under development and not yet available."), ephemeral=True)

@bot.command(name="summarize", description="AI summary of recent messages")
async def summarize(ctx: commands.Context, limit: int = 50):
    await ctx.defer()
    messages = []
    async for msg in ctx.channel.history(limit=limit):
        if not msg.author.bot:
            messages.append(f"{msg.author.name}: {msg.content}")
    
    transcript = "\n".join(reversed(messages))
    summary = await ai.chat(f"Summarize the main topics of this chat history:\n\n{transcript}", 
                           system="You are a chat analysis expert.")
    await ctx.send(embed=EmbedFactory.info("Channel Summary", summary))

@bot.command(name="analyze", description="Deep-dive AI user analysis")
@commands.has_permissions(administrator=True)
async def analyze(ctx: commands.Context, user: discord.Member):
    await ctx.defer()
    user_data = await db.get_user_data(user.id, ctx.guild.id)
    infractions = await db.get_infractions(ctx.guild.id, user.id)
    
    stats = {
        "messages": user_data["messages"] if user_data else 0,
        "infractions_count": len(infractions),
        "account_age_days": (discord.utils.utcnow() - user.created_at).days,
        "server_join_days": (discord.utils.utcnow() - user.joined_at).days if user.joined_at else 0
    }
    
    analysis = await ai.profile_user(user.display_name, stats)
    embed = EmbedFactory.info(f"Investigation: {user}", analysis)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Risk Level", value="🔴 High" if len(infractions) > 3 else "🟢 Low", inline=True)
    await ctx.send(embed=embed)

@bot.command(name="messages", description="View server message volume stats")
async def messages_stats(ctx: commands.Context):
    stats = await db.get_analytics(ctx.guild.id, days=7)
    total = sum(s["messages"] for s in stats)
    await ctx.send(embed=EmbedFactory.info("Message Stats", f"Total messages sent in the last 7 days: **{fmt_number(total)}**"))

@bot.command(name="joins", description="Recent join stats")
async def joins_stats(ctx: commands.Context):
    # This assumes joins are logged in daily_stats. 
    # For now, let's show server member count as a proxy for growth.
    await ctx.send(embed=EmbedFactory.info("Population", f"Current Node Count: **{ctx.guild.member_count}**"))

@bot.command(name="sentiment", description="AI Sentiment analysis of a user")
async def sentiment(ctx: commands.Context, user: discord.Member = None):
    await ctx.defer()
    user = user or ctx.author
    messages = []
    async for msg in ctx.channel.history(limit=30):
        if msg.author == user:
            messages.append(msg.content)
    
    if not messages: return await ctx.send("No recent data to analyze.")
    
    analysis = await ai.analyze_sentiment(" ".join(messages))
    score = analysis["score"]
    meter = make_bar(int((score + 1) * 50), 100, 15)
    await ctx.send(embed=EmbedFactory.info(f"Sentiment: {user.display_name}", 
                  f"**Tone:** {analysis['label']}\n**Scale:** [L] {meter} [H]\nScore: `{score}`"))

@bot.command(name="crime", description="Commit a crime for high rewards/risk")
@cooldown(3600)
async def crime(ctx: commands.Context):
    await ctx.defer()
    success = random.random() > 0.65
    if success:
        gain = random.randint(1000, 5000)
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=gain)
        await ctx.send(embed=EmbedFactory.success("Crime Successful", f"You pulled off a heist and got **{fmt_number(gain)}** coins!"))
    else:
        fine = random.randint(500, 2000)
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-fine)
        await ctx.send(embed=EmbedFactory.error("Caught!", f"The authorities caught you. You were fined **{fmt_number(fine)}** coins."))

@bot.listen("on_message_delete")
async def ghost_ping_detector(message: discord.Message):
    if not message.guild or message.author.bot: return
    if message.mentions and (discord.utils.utcnow() - message.created_at).total_seconds() < 60:
        await db.log_ghost_ping(message.guild.id, message.channel.id, message.author.id, message.content)

@bot.listen("on_guild_channel_delete")
async def anti_nuke_monitor(channel: discord.abc.GuildChannel):
    async for entry in channel.guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_delete):
        if entry.target.id == channel.id:
            user = entry.user
            log.warning(f"Anti-Nuke: Channel {channel.name} deleted by {user}")

WYR_QUESTIONS = CONFIG.get("wyr_questions", [["Fight 100 duck-sized horses", "Fight 1 horse-sized duck"]])
TRUTH_QUESTIONS = CONFIG.get("truth_questions", ["What's the most embarrassing thing you've done in public?"])
DARE_CHALLENGES = CONFIG.get("dare_challenges", ["Type your next 5 messages using only your nose."])
NHIE_STATEMENTS = CONFIG.get("nhie_statements", ["Never have I ever lied about my age online."])
POKEMON_LIST = CONFIG.get("games", {}).get("pokemon", [{"name": "Charmander", "hp": 39, "atk": 52, "emoji": "🔥"}])

# In-memory state for active sessions
_active_heists: Dict[int, dict] = {}      # guild_id -> heist data
_active_coinrains: Dict[int, dict] = {}   # guild_id -> coinrain data
_connect4_games: Dict[int, dict] = {}     # channel_id -> game
_wordchain_games: Dict[int, dict] = {}    # channel_id -> game
_mafia_games: Dict[int, dict] = {}        # guild_id -> game
_uno_games: Dict[int, dict] = {}          # channel_id -> game
_active_trades: Dict[str, dict] = {}      # trade_key -> trade

# ══════════════════════════════════════════════════════════════
#  MODERATION / ANALYTICS COMMANDS
# ══════════════════════════════════════════════════════════════

@bot.command(name="risk", description="Risk assessment for a user")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(user="The user to assess")
async def risk(ctx: commands.Context, user: discord.Member):
    await ctx.defer()
    guild = ctx.guild

    # Gather data
    warnings = await db.get_warnings(guild.id, user.id)
    wallet, bank = await db.get_balance(user.id, guild.id)
    user_data = await db.get_user_data(user.id, guild.id)
    rep_row = await db.get_rep(user.id, guild.id)
    rep = rep_row["points"] if rep_row else 0

    # Account age risk scoring
    account_age_days = (discord.utils.utcnow() - user.created_at).days
    join_age_days = (discord.utils.utcnow() - user.joined_at).days if user.joined_at else 0

    risk_flags = []
    risk_score = 0
    if account_age_days < 7:
        risk_flags.append("⚠️ Account < 7 days old")
        risk_score += 30
    if account_age_days < 30:
        risk_flags.append("🟡 Account < 30 days old")
        risk_score += 15
    if join_age_days < 3:
        risk_flags.append("⚠️ Joined server < 3 days ago")
        risk_score += 20
    if len(warnings) > 0:
        risk_flags.append(f"🔴 {len(warnings)} active warning(s)")
        risk_score += len(warnings) * 15
    if not user.avatar:
        risk_flags.append("🟡 No profile picture (default avatar)")
        risk_score += 10
    if len(user.roles) <= 1:
        risk_flags.append("🟡 No roles assigned")
        risk_score += 5

    risk_score = min(risk_score, 100)
    if risk_score >= 70:
        risk_label = "🔴 HIGH RISK"
        risk_color = Config.COLOR_DANGER
    elif risk_score >= 35:
        risk_label = "🟡 MODERATE"
        risk_color = Config.COLOR_WARNING
    else:
        risk_label = "🟢 LOW RISK"
        risk_color = Config.COLOR_SUCCESS

    embed = discord.Embed(title=f"🔍 Investigation Report — {user}", color=risk_color)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Risk Assessment", value=f"**{risk_label}** (Score: {risk_score}/100)", inline=False)
    embed.add_field(name="Account Info",
        value=f"ID: `{user.id}`\nCreated: <t:{int(user.created_at.timestamp())}:R>\nJoined: <t:{int(user.joined_at.timestamp())}:R>" if user.joined_at else "N/A",
        inline=True)
    embed.add_field(name="Server Stats",
        value=f"Messages: **{user_data['messages'] if user_data else 0:,}**\nLevel: **{user_data['level'] if user_data else 0}**\nRep: **{rep}**",
        inline=True)
    embed.add_field(name="Economy",
        value=f"Wallet: **{fmt_number(wallet)}**\nBank: **{fmt_number(bank)}**",
        inline=True)
    embed.add_field(name="Warnings", value=f"**{len(warnings)}** recorded warning(s)", inline=True)
    embed.add_field(name="Roles", value=f"**{len(user.roles) - 1}** roles", inline=True)
    if risk_flags:
        embed.add_field(name="Risk Flags", value="\n".join(risk_flags), inline=False)
    embed.set_footer(text=f"Requested by {ctx.author}")
    await ctx.send(embed=embed)


@bot.command(name="trust", description="AI trust assessment for a user")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(user="User to assess")
async def usertrust(ctx: commands.Context, user: discord.Member):
    await ctx.defer()

    account_age_days = (discord.utils.utcnow() - user.created_at).days
    join_age_days = (discord.utils.utcnow() - user.joined_at).days if user.joined_at else 0
    warnings = await db.get_warnings(ctx.guild.id, user.id)
    user_data = await db.get_user_data(user.id, ctx.guild.id)
    messages = user_data["messages"] if user_data else 0

    # Trust scoring algorithm
    score = 50  # baseline
    score += min(account_age_days // 30, 20)        # up to +20 for account age
    score += min(join_age_days // 7, 15)             # up to +15 for server tenure
    score += min(messages // 100, 20)                # up to +20 for activity
    score += min(max(0, len(user.roles) - 1) * 2, 10) # up to +10 for roles
    score -= len(warnings) * 10                      # -10 per warning
    if not user.avatar: score -= 5
    score = max(0, min(100, score))

    if score >= 80:   tier, color, icon = "Trusted",      Config.COLOR_SUCCESS, "✅"
    elif score >= 55: tier, color, icon = "Neutral",       Config.COLOR_INFO,    "🟡"
    elif score >= 30: tier, color, icon = "Suspicious",    Config.COLOR_WARNING, "⚠️"
    else:             tier, color, icon = "High Risk",     Config.COLOR_DANGER,  "🔴"

    bar = make_bar(score, 100, 15)
    embed = discord.Embed(title=f"{icon} Trust Score — {user.display_name}", color=color)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Score", value=f"`{bar}` **{score}/100**", inline=False)
    embed.add_field(name="Tier", value=f"**{tier}**", inline=True)
    embed.add_field(name="Warnings", value=str(len(warnings)), inline=True)
    embed.add_field(name="Messages", value=f"{messages:,}", inline=True)
    embed.add_field(name="Account Age", value=f"{account_age_days} days", inline=True)
    embed.add_field(name="Server Tenure", value=f"{join_age_days} days", inline=True)
    embed.set_footer(text="Trust score is calculated algorithmically and is advisory only.")
    await ctx.send(embed=embed)


@bot.command(name="health", description="Overall server health check")
@commands.has_permissions(administrator=True)
async def health(ctx: commands.Context):
    await ctx.defer()
    guild = ctx.guild
    now = discord.utils.utcnow()

    # Gather metrics
    total = guild.member_count
    bots = sum(1 for m in guild.members if m.bot)
    humans = total - bots
    online = sum(1 for m in guild.members if m.status != discord.Status.offline and not m.bot)
    new_members_7d = sum(1 for m in guild.members if m.joined_at and (now - m.joined_at).days <= 7)
    text_channels = len(guild.text_channels)
    voice_channels = len(guild.voice_channels)
    roles = len(guild.roles) - 1
    emoji_count = len(guild.emojis)
    boost_level = guild.premium_tier
    boosters = guild.premium_subscription_count

    # Health score
    health = 100
    bot_ratio = bots / total if total > 0 else 0
    if bot_ratio > 0.3: health -= 20
    if online / humans < 0.05 if humans > 0 else True: health -= 15
    if roles > 50: health -= 10
    if guild.verification_level == discord.VerificationLevel.none: health -= 10

    health = max(0, health)
    if health >= 80:   h_label, h_color = "Excellent 💚", Config.COLOR_SUCCESS
    elif health >= 60: h_label, h_color = "Good 🟡",      Config.COLOR_INFO
    elif health >= 40: h_label, h_color = "Fair 🟠",      Config.COLOR_WARNING
    else:              h_label, h_color = "Poor 🔴",      Config.COLOR_DANGER

    embed = discord.Embed(title=f"🏥 Server Health — {guild.name}", color=h_color)
    embed.set_thumbnail(url=guild.icon.url if guild.icon else discord.Embed.Empty)
    embed.add_field(name="Health Score", value=f"**{health}/100** — {h_label}", inline=False)
    embed.add_field(name="Members", value=f"Total: **{total:,}**\nHumans: **{humans:,}** | Bots: **{bots}**\nOnline: **{online:,}**", inline=True)
    embed.add_field(name="Growth", value=f"New (7d): **{new_members_7d}**\nVerification: **{guild.verification_level.name.title()}**", inline=True)
    embed.add_field(name="Structure", value=f"Text: **{text_channels}** | Voice: **{voice_channels}**\nRoles: **{roles}** | Emojis: **{emoji_count}**", inline=True)
    embed.add_field(name="Boost Status", value=f"Level **{boost_level}** — {boosters} booster(s)", inline=True)
    embed.add_field(name="Created", value=f"<t:{int(guild.created_at.timestamp())}:D>", inline=True)
    embed.set_footer(text="Server Health Monitor")
    await ctx.send(embed=embed)


@bot.command(name="raidcheck", description="Scan for raid activity in the server")
@commands.has_permissions(moderate_members=True)
async def raidcheck(ctx: commands.Context):
    await ctx.defer()
    guild = ctx.guild
    now = discord.utils.utcnow()

    # Check recent joins (last 30 minutes)
    recent_joins = [m for m in guild.members if m.joined_at and (now - m.joined_at).total_seconds() < 1800]
    new_accounts = [m for m in recent_joins if (now - m.created_at).days < 7]
    no_avatar = [m for m in recent_joins if not m.avatar]
    no_roles = [m for m in guild.members if len(m.roles) == 1 and not m.bot and m.joined_at and (now - m.joined_at).days < 1]

    # Raid tracker data
    is_raiding, join_count = raid_tracker.is_raiding(guild.id)

    threat = 0
    flags = []
    if is_raiding:
        threat += 40
        flags.append(f"🔴 Rapid join spike detected ({join_count} joins in 30s window)")
    if len(new_accounts) >= 5:
        threat += 30
        flags.append(f"🔴 {len(new_accounts)} recently-created accounts joined in the last 30 min")
    if len(no_avatar) >= 5:
        threat += 20
        flags.append(f"🟡 {len(no_avatar)} default-avatar accounts among recent joins")
    if len(no_roles) >= 10:
        threat += 10
        flags.append(f"🟡 {len(no_roles)} role-less accounts (possible lurk/raid staging)")
    if not flags:
        flags.append("✅ No suspicious patterns detected")

    threat = min(threat, 100)
    if threat >= 60:   t_label, t_color = "🔴 RAID LIKELY",    Config.COLOR_DANGER
    elif threat >= 30: t_label, t_color = "🟡 ELEVATED",        Config.COLOR_WARNING
    else:              t_label, t_color = "🟢 CLEAR",           Config.COLOR_SUCCESS

    embed = discord.Embed(title="🚨 Raid Scan Report", color=t_color)
    embed.add_field(name="Threat Level", value=f"**{t_label}** ({threat}/100)", inline=False)
    embed.add_field(name="Recent Joins (30m)", value=str(len(recent_joins)), inline=True)
    embed.add_field(name="New Accounts (<7d)", value=str(len(new_accounts)), inline=True)
    embed.add_field(name="No Avatar", value=str(len(no_avatar)), inline=True)
    embed.add_field(name="Findings", value="\n".join(flags), inline=False)
    if threat >= 60:
        embed.add_field(name="Recommended Actions",
            value="• Enable slow mode on key channels\n• Raise verification level\n• Consider temporary lockdown (`/lockdown confirm`)",
            inline=False)
    embed.set_footer(text=f"Scan by {ctx.author}")
    await ctx.send(embed=embed)


@bot.command(name="msgforensics", description="Detailed message forensics for a channel")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(limit="Number of messages to analyze (default 50)", channel="Channel to scan (default: current)")
async def msgforensics(ctx: commands.Context, limit: int = 50, channel: discord.TextChannel = None):
    await ctx.defer()
    channel = channel or ctx.channel
    limit = max(10, min(limit, 200))

    msgs = []
    async for msg in channel.history(limit=limit):
        msgs.append(msg)

    if not msgs:
        return await ctx.send(embed=EmbedFactory.error("No Data", "No messages found in that channel."))

    # Analysis
    authors = {}
    bots = 0
    links = 0
    mentions = 0
    embeds = 0
    attachments = 0
    deleted_estimate = 0
    avg_len = 0

    for msg in msgs:
        if msg.author.bot:
            bots += 1
            continue
        authors[msg.author.id] = authors.get(msg.author.id, 0) + 1
        if "http" in msg.content: links += 1
        mentions += len(msg.mentions)
        embeds += len(msg.embeds)
        attachments += len(msg.attachments)
        avg_len += len(msg.content)

    human_msgs = len(msgs) - bots
    avg_len = avg_len // human_msgs if human_msgs else 0
    top_authors = sorted(authors.items(), key=lambda x: x[1], reverse=True)[:3]
    top_str = "\n".join([f"<@{uid}>: **{cnt}** msgs" for uid, cnt in top_authors]) or "N/A"

    embed = discord.Embed(title=f"🔬 Forensics — #{channel.name}", color=Config.COLOR_INFO)
    embed.add_field(name="Sample Size", value=f"**{len(msgs)}** messages analysed", inline=True)
    embed.add_field(name="Human / Bot", value=f"**{human_msgs}** / **{bots}**", inline=True)
    embed.add_field(name="Unique Authors", value=str(len(authors)), inline=True)
    embed.add_field(name="Links Shared", value=str(links), inline=True)
    embed.add_field(name="Total @Mentions", value=str(mentions), inline=True)
    embed.add_field(name="Attachments", value=str(attachments), inline=True)
    embed.add_field(name="Avg Message Length", value=f"{avg_len} chars", inline=True)
    embed.add_field(name="Top Contributors", value=top_str, inline=False)
    embed.set_footer(text=f"Requested by {ctx.author}")
    await ctx.send(embed=embed)


@bot.command(name="interactions", description="Show user interaction stats across the server")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(user="User to map (default: yourself)")
async def interactions(ctx: commands.Context, user: discord.Member = None):
    await ctx.defer()
    user = user or ctx.author

    # Scan recent messages mentioning this user, or by this user
    mention_by = {}   # who user mentions most
    mentioned_by = {} # who mentions user most

    checked = 0
    for ch in ctx.guild.text_channels:
        if checked >= 300:
            break
        try:
            async for msg in ch.history(limit=50):
                checked += 1
                if msg.author.bot:
                    continue
                if msg.author.id == user.id:
                    for m in msg.mentions:
                        if not m.bot:
                            mention_by[m.id] = mention_by.get(m.id, 0) + 1
                elif user in msg.mentions:
                    mentioned_by[msg.author.id] = mentioned_by.get(msg.author.id, 0) + 1
        except (discord.Forbidden, discord.HTTPException):
            continue

    top_mentions = sorted(mention_by.items(), key=lambda x: x[1], reverse=True)[:5]
    top_mentioners = sorted(mentioned_by.items(), key=lambda x: x[1], reverse=True)[:5]

    embed = discord.Embed(title=f"🕸️ Social Graph — {user.display_name}", color=Config.COLOR_PRIMARY)
    embed.set_thumbnail(url=user.display_avatar.url)

    if top_mentions:
        embed.add_field(
            name=f"{user.display_name} interacts with",
            value="\n".join([f"<@{uid}>: **{c}** interaction(s)" for uid, c in top_mentions]),
            inline=False
        )
    else:
        embed.add_field(name=f"{user.display_name} interacts with", value="No data found.", inline=False)

    if top_mentioners:
        embed.add_field(
            name="Most mentioned by",
            value="\n".join([f"<@{uid}>: **{c}** time(s)" for uid, c in top_mentioners]),
            inline=False
        )
    else:
        embed.add_field(name="Most mentioned by", value="No data found.", inline=False)

    embed.set_footer(text=f"Based on recent message scan ({checked} messages)")
    await ctx.send(embed=embed)


@bot.command(name="ghostpings", description="View recent ghost pings in this server")
@commands.has_permissions(moderate_members=True)
async def ghostpings(ctx: commands.Context):
    await ctx.defer()
    rows = await db.fetch_all(
        "SELECT * FROM ghost_pings WHERE guild_id = ? ORDER BY created_at DESC LIMIT 10",
        (ctx.guild.id,)
    )
    if not rows:
        return await ctx.send(embed=EmbedFactory.success("Ghost Ping Tracker", "No ghost pings recorded recently. Clean server! 👻"))

    embed = discord.Embed(title="👻 Ghost Ping Log", color=Config.COLOR_WARNING)
    for row in rows:
        preview = row["content"][:60] + "..." if len(row["content"]) > 60 else row["content"]
        embed.add_field(
            name=f"<@{row['author_id']}> in <#{row['channel_id']}>",
            value=f"_{preview}_\n<t:{int(discord.utils.utcnow().timestamp())}:R>",
            inline=False
        )
    embed.set_footer(text="Ghost pings are tracked automatically on message delete")
    await ctx.send(embed=embed)


@bot.command(name="heatmap", description="Server-wide message activity by hour (today)")
@commands.has_permissions(moderate_members=True)
async def heatmap(ctx: commands.Context):
    await ctx.defer()

    hour_counts = [0] * 24
    checked = 0
    today = discord.utils.utcnow().date()

    for ch in ctx.guild.text_channels:
        if checked >= 500:
            break
        try:
            async for msg in ch.history(limit=100, after=discord.utils.utcnow() - timedelta(hours=24)):
                if not msg.author.bot:
                    hour_counts[msg.created_at.hour] += 1
                    checked += 1
        except (discord.Forbidden, discord.HTTPException):
            continue

    total = sum(hour_counts)
    if total == 0:
        return await ctx.send(embed=EmbedFactory.warning("No Data", "No messages found in the last 24 hours."))

    peak_hour = hour_counts.index(max(hour_counts))
    heatmap_lines = []
    for h in range(24):
        count = hour_counts[h]
        bar_len = int((count / max(hour_counts)) * 15) if max(hour_counts) > 0 else 0
        bar = "█" * bar_len + "░" * (15 - bar_len)
        marker = " ← peak" if h == peak_hour else ""
        heatmap_lines.append(f"`{h:02d}:00` [{bar}] {count}{marker}")

    embed = discord.Embed(title="📊 Message Heatmap (Last 24h)", color=Config.COLOR_INFO)
    # Split into 2 columns to avoid embed limits
    half = len(heatmap_lines) // 2
    embed.add_field(name="00:00 – 11:00", value="\n".join(heatmap_lines[:half]), inline=True)
    embed.add_field(name="12:00 – 23:00", value="\n".join(heatmap_lines[half:]), inline=True)
    embed.set_footer(text=f"Total messages scanned: {total} • Peak activity: {peak_hour:02d}:00 UTC")
    await ctx.send(embed=embed)


@bot.command(name="serverthreat", description="Overall AI threat assessment of the server")
@commands.has_permissions(administrator=True)
async def serverthreat(ctx: commands.Context):
    await ctx.defer()
    guild = ctx.guild
    now = discord.utils.utcnow()

    # Gather signals
    total = guild.member_count
    bots = sum(1 for m in guild.members if m.bot)
    new_accounts = sum(1 for m in guild.members if (now - m.created_at).days < 7)
    unverified = sum(1 for m in guild.members if len(m.roles) == 1 and not m.bot)
    recent_joins = sum(1 for m in guild.members if m.joined_at and (now - m.joined_at).total_seconds() < 3600)
    dangerous_roles = [r for r in guild.roles if r.permissions.administrator and not r.is_default()]
    webhooks = len(await guild.webhooks())

    threat = 0
    flags = []

    bot_pct = bots / total * 100 if total else 0
    if bot_pct > 25:
        threat += 15; flags.append(f"🟡 High bot ratio ({bot_pct:.0f}%)")
    if new_accounts > total * 0.1:
        threat += 20; flags.append(f"🔴 {new_accounts} very new accounts ({new_accounts/total*100:.0f}% of server)")
    if unverified > total * 0.3:
        threat += 10; flags.append(f"🟡 {unverified} members with no roles")
    if recent_joins > 15:
        threat += 25; flags.append(f"🔴 {recent_joins} joins in the last hour (potential raid)")
    if len(dangerous_roles) > 5:
        threat += 15; flags.append(f"🟡 {len(dangerous_roles)} roles with admin/dangerous perms")
    if webhooks > 10:
        threat += 10; flags.append(f"🟡 {webhooks} webhooks configured")
    if guild.verification_level.value < 2:
        threat += 10; flags.append("🟡 Low server verification level")
    if not flags:
        flags.append("✅ No significant threat indicators")

    threat = min(threat, 100)
    if threat >= 60:   t_label, color = "🔴 CRITICAL",   Config.COLOR_DANGER
    elif threat >= 35: t_label, color = "🟠 ELEVATED",   Config.COLOR_WARNING
    elif threat >= 15: t_label, color = "🟡 GUARDED",    Config.COLOR_INFO
    else:              t_label, color = "🟢 SECURE",     Config.COLOR_SUCCESS

    bar = make_bar(threat, 100, 15)
    embed = discord.Embed(title="🛡️ Server Threat Level", color=color)
    embed.add_field(name="Overall Threat", value=f"`{bar}` **{threat}/100** — {t_label}", inline=False)
    embed.add_field(name="Members", value=f"{total:,} total / {bots} bots", inline=True)
    embed.add_field(name="Webhooks", value=str(webhooks), inline=True)
    embed.add_field(name="Admin Roles", value=str(len(dangerous_roles)), inline=True)
    embed.add_field(name="Threat Indicators", value="\n".join(flags), inline=False)
    embed.set_footer(text=f"Assessment by {ctx.author}")
    await ctx.send(embed=embed)


# ══════════════════════════════════════════════════════════════
#  ECONOMY COMMANDS
# ══════════════════════════════════════════════════════════════

class HeistJoinView(discord.ui.View):
    def __init__(self, heist_data: dict):
        super().__init__(timeout=60)
        self.heist_data = heist_data

    @discord.ui.button(label="Join Heist", style=discord.ButtonStyle.danger, emoji="🔫")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = interaction.user.id
        if uid in self.heist_data["participants"]:
            return await interaction.response.send_message("You're already in!", ephemeral=True)
        wallet, _ = await db.get_balance(uid, interaction.guild_id)
        entry = self.heist_data["entry"]
        if wallet < entry:
            return await interaction.response.send_message(
                f"You need at least **{fmt_number(entry)}** coins to join.", ephemeral=True)
        await db.update_balance(uid, interaction.guild_id, wallet_delta=-entry)
        self.heist_data["participants"].append(uid)
        self.heist_data["pot"] += entry
        await interaction.response.send_message(
            f"✅ You joined the heist! Pot is now **{fmt_number(self.heist_data['pot'])}** coins.", ephemeral=True)


@bot.command(name="heist", description="Start a server-wide heist event")
@cooldown(300)
@app_commands.describe(entry="Entry fee per participant (default 500)")
async def heist(ctx: commands.Context, entry: int = 500):
    await ctx.defer()
    if entry < 100:
        return await ctx.send(embed=EmbedFactory.error("Invalid Entry", "Minimum entry is 100 coins."), ephemeral=True)

    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    if wallet < entry:
        return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You need {fmt_number(entry)} coins to start a heist."), ephemeral=True)

    await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-entry)
    heist_data = {
        "host": ctx.author.id,
        "participants": [ctx.author.id],
        "entry": entry,
        "pot": entry,
        "guild_id": ctx.guild.id,
    }

    view = HeistJoinView(heist_data)
    embed = discord.Embed(
        title="💰 SERVER HEIST — RECRUITING",
        description=f"**{ctx.author.mention}** is planning a heist!\n\nEntry fee: **{fmt_number(entry)}** coins\nHeist launches in **60 seconds** — click to join!",
        color=Config.COLOR_DANGER
    )
    embed.set_footer(text="All participants split the pot if successful!")
    msg = await ctx.send(embed=embed, view=view)
    await asyncio.sleep(60)
    view.stop()

    participants = heist_data["participants"]
    pot = heist_data["pot"]

    if len(participants) < 2:
        # Refund host
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=entry)
        return await ctx.channel.send(embed=EmbedFactory.warning("Heist Cancelled", "Not enough crew members. Entry fee refunded."))

    # Success scales with crew size
    success_chance = min(0.3 + len(participants) * 0.1, 0.8)
    if random.random() < success_chance:
        cut = pot // len(participants)
        for uid in participants:
            await db.update_balance(uid, ctx.guild.id, wallet_delta=cut)
        mentions = " ".join([f"<@{uid}>" for uid in participants])
        await ctx.channel.send(embed=discord.Embed(
            title="💰 HEIST SUCCESSFUL!",
            description=f"The crew pulled it off!\n\n{mentions}\n\nEach member receives **{fmt_number(cut)}** coins!",
            color=Config.COLOR_SUCCESS
        ))
    else:
        await ctx.channel.send(embed=discord.Embed(
            title="🚨 HEIST FAILED!",
            description=f"The crew was caught by authorities! All **{fmt_number(pot)}** coins seized.\n\nBetter luck next time.",
            color=Config.COLOR_DANGER
        ))


class TradeView(discord.ui.View):
    def __init__(self, sender: discord.Member, receiver: discord.Member, sender_offer: int, receiver_offer: int):
        super().__init__(timeout=60)
        self.sender = sender
        self.receiver = receiver
        self.sender_offer = sender_offer
        self.receiver_offer = receiver_offer
        self.resolved = False

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.receiver.id:
            return await interaction.response.send_message("This trade isn't for you.", ephemeral=True)
        if self.resolved:
            return
        self.resolved = True
        self.stop()

        r_wallet, _ = await db.get_balance(self.receiver.id, interaction.guild_id)
        s_wallet, _ = await db.get_balance(self.sender.id, interaction.guild_id)

        if r_wallet < self.receiver_offer:
            return await interaction.response.send_message(
                embed=EmbedFactory.error("Trade Failed", f"{self.receiver.mention} doesn't have enough coins."))
        if s_wallet < self.sender_offer:
            return await interaction.response.send_message(
                embed=EmbedFactory.error("Trade Failed", f"{self.sender.mention} no longer has enough coins."))

        await db.update_balance(self.sender.id, interaction.guild_id,
                                wallet_delta=-self.sender_offer + self.receiver_offer)
        await db.update_balance(self.receiver.id, interaction.guild_id,
                                wallet_delta=-self.receiver_offer + self.sender_offer)

        await interaction.response.edit_message(
            embed=discord.Embed(
                title="🤝 Trade Completed!",
                description=(
                    f"{self.sender.mention} gave **{fmt_number(self.sender_offer)}** coins\n"
                    f"{self.receiver.mention} gave **{fmt_number(self.receiver_offer)}** coins"
                ),
                color=Config.COLOR_SUCCESS
            ),
            view=None
        )

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.danger, emoji="❌")
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (self.receiver.id, self.sender.id):
            return await interaction.response.send_message("This isn't your trade.", ephemeral=True)
        self.resolved = True
        self.stop()
        await interaction.response.edit_message(
            embed=EmbedFactory.error("Trade Declined", "The trade was declined."), view=None)


@bot.command(name="trade", description="Offer a coin trade with another user")
@app_commands.describe(user="Who to trade with", your_offer="Coins you offer", their_offer="Coins you want from them")
async def trade(ctx: commands.Context, user: discord.Member, your_offer: int, their_offer: int):
    if user.bot or user.id == ctx.author.id:
        return await ctx.send(embed=EmbedFactory.error("Invalid Target", "You can't trade with bots or yourself."), ephemeral=True)
    if your_offer < 0 or their_offer < 0:
        return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Amounts must be positive."), ephemeral=True)

    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    if wallet < your_offer:
        return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You only have {fmt_number(wallet)} coins."), ephemeral=True)

    view = TradeView(ctx.author, user, your_offer, their_offer)
    embed = discord.Embed(title="🤝 Trade Offer", color=Config.COLOR_INFO)
    embed.add_field(name=f"{ctx.author.display_name} offers", value=f"**{fmt_number(your_offer)}** coins", inline=True)
    embed.add_field(name=f"{user.display_name} must give", value=f"**{fmt_number(their_offer)}** coins", inline=True)
    embed.set_footer(text=f"{user.display_name}, accept or decline within 60 seconds.")
    await ctx.send(content=user.mention, embed=embed, view=view)


@bot.command(name="market", description="Browse or list items on the global market")
@app_commands.describe(action="list/browse/buy", item_name="Item name (for listing)", price="Price (for listing)", listing_id="ID to buy (for buying)")
async def market(ctx: commands.Context, action: str = "browse", item_name: str = None, price: int = None, listing_id: int = None):
    await ctx.defer()
    action = action.lower()

    if action == "browse":
        rows = await db.fetch_all(
            "SELECT * FROM market WHERE 1=1 ORDER BY created_at DESC LIMIT 15"
        )
        if not rows:
            return await ctx.send(embed=EmbedFactory.info("Market", "The market is empty. List items with `/market list <item> <price>`."))
        embed = discord.Embed(title="🏪 Global Market", color=Config.COLOR_PRIMARY)
        for row in rows:
            embed.add_field(
                name=f"[#{row['id']}] {row['item_id']}",
                value=f"Seller: <@{row['seller_id']}>\nPrice: **{fmt_number(row['price'])}** coins",
                inline=True
            )
        embed.set_footer(text="Buy with: /market buy <listing_id>")
        await ctx.send(embed=embed)

    elif action == "list":
        if not item_name or not price:
            return await ctx.send(embed=EmbedFactory.error("Usage", "`/market list <item_name> <price>`"), ephemeral=True)
        if price < 1:
            return await ctx.send(embed=EmbedFactory.error("Invalid Price", "Price must be at least 1."), ephemeral=True)

        # Check they own the item in inventory
        inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
        item_key = item_name.lower().replace(" ", "_")
        if inv.get(item_key, 0) < 1:
            return await ctx.send(embed=EmbedFactory.error("Not in Inventory", f"You don't own `{item_name}`."), ephemeral=True)

        # Remove from inventory and list
        inv[item_key] -= 1
        if inv[item_key] == 0: del inv[item_key]
        await db.update_inventory(ctx.author.id, ctx.guild.id, inv)
        await db.execute(
            "INSERT INTO market (seller_id, item_id, price) VALUES (?, ?, ?)",
            (ctx.author.id, item_name, price)
        )
        await ctx.send(embed=EmbedFactory.success("Listed!", f"**{item_name}** listed for **{fmt_number(price)}** coins."))

    elif action == "buy":
        if not listing_id:
            return await ctx.send(embed=EmbedFactory.error("Usage", "`/market buy <listing_id>`"), ephemeral=True)
        row = await db.fetch_one("SELECT * FROM market WHERE id = ?", (listing_id,))
        if not row:
            return await ctx.send(embed=EmbedFactory.error("Not Found", "That listing doesn't exist."), ephemeral=True)
        if row["seller_id"] == ctx.author.id:
            return await ctx.send(embed=EmbedFactory.error("Can't Buy", "You can't buy your own listing."), ephemeral=True)

        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
        if wallet < row["price"]:
            return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You need {fmt_number(row['price'])} coins."), ephemeral=True)

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-row["price"])
        await db.update_balance(row["seller_id"], ctx.guild.id, wallet_delta=row["price"])
        inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
        item_key = row["item_id"].lower().replace(" ", "_")
        inv[item_key] = inv.get(item_key, 0) + 1
        await db.update_inventory(ctx.author.id, ctx.guild.id, inv)
        await db.execute("DELETE FROM market WHERE id = ?", (listing_id,))
        await ctx.send(embed=EmbedFactory.success("Purchased!", f"You bought **{row['item_id']}** for **{fmt_number(row['price'])}** coins!"))
    else:
        await ctx.send(embed=EmbedFactory.error("Invalid Action", "Use `browse`, `list`, or `buy`."), ephemeral=True)


class AuctionBidModal(discord.ui.Modal, title="Place a Bid"):
    amount = discord.ui.TextInput(label="Your Bid Amount", placeholder="Enter coins", min_length=1, max_length=12)

    def __init__(self, auction_row):
        super().__init__()
        self.auction_row = auction_row

    async def on_submit(self, interaction: discord.Interaction):
        try:
            bid = int(self.amount.value)
        except ValueError:
            return await interaction.response.send_message("Invalid amount.", ephemeral=True)

        if bid <= self.auction_row["current_bid"]:
            return await interaction.response.send_message(
                f"Your bid must be higher than the current bid of **{fmt_number(self.auction_row['current_bid'])}**.", ephemeral=True)

        wallet, _ = await db.get_balance(interaction.user.id, interaction.guild_id)
        if wallet < bid:
            return await interaction.response.send_message(f"You only have {fmt_number(wallet)} coins.", ephemeral=True)

        # Refund previous bidder
        if self.auction_row["bidder_id"]:
            await db.update_balance(self.auction_row["bidder_id"], interaction.guild_id, wallet_delta=self.auction_row["current_bid"])

        await db.update_balance(interaction.user.id, interaction.guild_id, wallet_delta=-bid)
        await db.execute(
            "UPDATE auctions SET current_bid = ?, bidder_id = ? WHERE id = ?",
            (bid, interaction.user.id, self.auction_row["id"])
        )
        await interaction.response.send_message(
            embed=EmbedFactory.success("Bid Placed!", f"You bid **{fmt_number(bid)}** coins on **{self.auction_row['item_name']}**!"),
            ephemeral=True
        )


class AuctionView(discord.ui.View):
    def __init__(self, auction_row):
        super().__init__(timeout=None)
        self.auction_row = auction_row

    @discord.ui.button(label="Place Bid", style=discord.ButtonStyle.primary, emoji="💰")
    async def bid(self, interaction: discord.Interaction, button: discord.ui.Button):
        row = await db.fetch_one("SELECT * FROM auctions WHERE id = ?", (self.auction_row["id"],))
        if not row or row["status"] != "active":
            return await interaction.response.send_message("This auction has ended.", ephemeral=True)
        if time.time() > row["ends_at"]:
            return await interaction.response.send_message("This auction has already ended.", ephemeral=True)
        self.auction_row = row
        await interaction.response.send_modal(AuctionBidModal(row))


@bot.command(name="auction", description="Start an auction or view active ones")
@app_commands.describe(action="start/list", item_name="Item to auction (for start)", starting_price="Starting bid (for start)", duration="Duration in minutes (default 10)")
async def auction(ctx: commands.Context, action: str = "list", item_name: str = None, starting_price: int = None, duration: int = 10):
    await ctx.defer()
    action = action.lower()

    if action == "list":
        rows = await db.fetch_all(
            "SELECT * FROM auctions WHERE guild_id = ? AND status = 'active' ORDER BY ends_at ASC LIMIT 5",
            (ctx.guild.id,)
        )
        if not rows:
            return await ctx.send(embed=EmbedFactory.info("Auctions", "No active auctions. Start one with `/auction start <item> <price>`."))
        embed = discord.Embed(title="🏷️ Active Auctions", color=Config.COLOR_PRIMARY)
        for row in rows:
            ends_ts = int(row["ends_at"])
            bidder_str = f"<@{row['bidder_id']}>" if row["bidder_id"] else "No bids yet"
            embed.add_field(
                name=f"[#{row['id']}] {row['item_name']}",
                value=f"Current Bid: **{fmt_number(row['current_bid'])}**\nTop Bidder: {bidder_str}\nEnds: <t:{ends_ts}:R>",
                inline=True
            )
        await ctx.send(embed=embed)

    elif action == "start":
        if not item_name or not starting_price:
            return await ctx.send(embed=EmbedFactory.error("Usage", "`/auction start <item_name> <starting_price>`"), ephemeral=True)
        if starting_price < 1:
            return await ctx.send(embed=EmbedFactory.error("Invalid Price", "Starting price must be at least 1."), ephemeral=True)
        if duration < 1 or duration > 1440:
            return await ctx.send(embed=EmbedFactory.error("Invalid Duration", "Duration must be 1-1440 minutes."), ephemeral=True)

        # Verify item in inventory
        inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
        item_key = item_name.lower().replace(" ", "_")
        if inv.get(item_key, 0) < 1:
            return await ctx.send(embed=EmbedFactory.error("Not in Inventory", f"You don't own `{item_name}`."), ephemeral=True)

        inv[item_key] -= 1
        if inv[item_key] == 0: del inv[item_key]
        await db.update_inventory(ctx.author.id, ctx.guild.id, inv)

        ends_at = time.time() + duration * 60
        await db.execute(
            "INSERT INTO auctions (guild_id, seller_id, item_name, starting_price, current_bid, ends_at) VALUES (?, ?, ?, ?, ?, ?)",
            (ctx.guild.id, ctx.author.id, item_name, starting_price, starting_price, ends_at)
        )
        row = await db.fetch_one(
            "SELECT * FROM auctions WHERE guild_id = ? AND seller_id = ? ORDER BY id DESC LIMIT 1",
            (ctx.guild.id, ctx.author.id)
        )
        view = AuctionView(row)
        embed = discord.Embed(
            title=f"🏷️ Auction Started — {item_name}",
            description=f"Seller: {ctx.author.mention}\nStarting Bid: **{fmt_number(starting_price)}**\nEnds: <t:{int(ends_at)}:R>",
            color=Config.COLOR_PRIMARY
        )
        await ctx.send(embed=embed, view=view)

        # Wait then resolve
        await asyncio.sleep(duration * 60)
        final = await db.fetch_one("SELECT * FROM auctions WHERE id = ?", (row["id"],))
        if not final or final["status"] != "active":
            return
        await db.execute("UPDATE auctions SET status = 'ended' WHERE id = ?", (row["id"],))
        if final["bidder_id"]:
            inv2 = await db.get_inventory(final["bidder_id"], ctx.guild.id)
            inv2[item_key] = inv2.get(item_key, 0) + 1
            await db.update_inventory(final["bidder_id"], ctx.guild.id, inv2)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=final["current_bid"])
            await ctx.channel.send(embed=discord.Embed(
                title="🏷️ Auction Ended!",
                description=f"**{item_name}** sold to <@{final['bidder_id']}> for **{fmt_number(final['current_bid'])}** coins!",
                color=Config.COLOR_SUCCESS
            ))
        else:
            # Return item to seller
            inv2 = await db.get_inventory(ctx.author.id, ctx.guild.id)
            inv2[item_key] = inv2.get(item_key, 0) + 1
            await db.update_inventory(ctx.author.id, ctx.guild.id, inv2)
            await ctx.channel.send(embed=EmbedFactory.warning("Auction Ended", f"**{item_name}** received no bids and was returned to {ctx.author.mention}."))
    else:
        await ctx.send(embed=EmbedFactory.error("Invalid Action", "Use `list` or `start`."), ephemeral=True)


# ══════════════════════════════════════════════════════════════
#  LEVELING COMMANDS
# ══════════════════════════════════════════════════════════════

@bot.command(name="weeklyxp", description="Weekly XP leaderboard")
async def weeklyxp(ctx: commands.Context):
    await ctx.defer()
    week = discord.utils.utcnow().strftime("%Y-W%W")
    rows = await db.fetch_all(
        "SELECT user_id, xp FROM weekly_xp WHERE guild_id = ? AND week = ? ORDER BY xp DESC LIMIT 10",
        (ctx.guild.id, week)
    )
    if not rows:
        return await ctx.send(embed=EmbedFactory.info("Weekly XP", "No XP data for this week yet. Get chatting!"))

    medals = ["🥇", "🥈", "🥉"]
    lines = []
    for i, row in enumerate(rows):
        medal = medals[i] if i < 3 else f"**{i+1}.**"
        lines.append(f"{medal} <@{row['user_id']}> — **{row['xp']:,}** XP")

    embed = discord.Embed(title=f"⭐ Weekly XP Leaderboard — Week {week.split('-W')[1]}", color=Config.COLOR_PRIMARY)
    embed.description = "\n".join(lines)
    embed.set_footer(text="Resets every Monday • Keep chatting to earn XP!")
    await ctx.send(embed=embed)


@bot.command(name="activityrank", description="View your activity-based rank")
@app_commands.describe(user="User to check (default: yourself)")
async def activityrank(ctx: commands.Context, user: discord.Member = None):
    await ctx.defer()
    user = user or ctx.author
    user_data = await db.get_user_data(user.id, ctx.guild.id)
    if not user_data:
        return await ctx.send(embed=EmbedFactory.info("No Data", f"{user.mention} has no activity data yet."))

    messages = user_data["messages"]
    voice_mins = user_data.get("voice_time", 0) // 60

    # Rank tiers by message count
    tiers = [
        (5000, "👑 Legend",    Config.COLOR_PRIMARY),
        (2000, "💎 Diamond",   0x00BFFF),
        (1000, "🏆 Platinum",  0xE5E4E2),
        (500,  "🥇 Gold",      0xFFD700),
        (200,  "🥈 Silver",    0xC0C0C0),
        (50,   "🥉 Bronze",    0xCD7F32),
        (0,    "📝 Newcomer",  Config.COLOR_INFO),
    ]
    rank_name, rank_color = "📝 Newcomer", Config.COLOR_INFO
    for threshold, name, color in tiers:
        if messages >= threshold:
            rank_name, rank_color = name, color
            break

    # Find next tier
    next_tier = None
    for threshold, name, _ in reversed(tiers):
        if threshold > messages:
            next_tier = (threshold, name)
            break

    embed = discord.Embed(title=f"📊 Activity Rank — {user.display_name}", color=rank_color)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Rank", value=f"**{rank_name}**", inline=True)
    embed.add_field(name="Messages", value=f"**{messages:,}**", inline=True)
    embed.add_field(name="Voice Time", value=f"**{voice_mins:,}** minutes", inline=True)
    embed.add_field(name="Level", value=f"**{user_data['level']}** (XP: {user_data['xp']:,})", inline=True)
    if next_tier:
        needed = next_tier[0] - messages
        embed.add_field(name="Next Rank", value=f"{next_tier[1]} — **{needed:,}** more messages", inline=True)
    embed.set_footer(text="Activity rank is based on total server messages")
    await ctx.send(embed=embed)


# ══════════════════════════════════════════════════════════════
#  SOCIAL / PARTY GAME COMMANDS
# ══════════════════════════════════════════════════════════════

@bot.command(name="wouldyourather", description="Play Would You Rather")
@cooldown(10)
async def wouldyourather(ctx: commands.Context):
    opt_a, opt_b = random.choice(WYR_QUESTIONS)
    embed = discord.Embed(title="🤔 Would You Rather...", color=Config.COLOR_PRIMARY)
    embed.add_field(name="🅰️ Option A", value=opt_a, inline=True)
    embed.add_field(name="🅱️ Option B", value=opt_b, inline=True)
    embed.set_footer(text="React with 🅰️ or 🅱️ to vote!")
    msg = await ctx.send(embed=embed)
    await msg.add_reaction("🅰️")
    await msg.add_reaction("🅱️")


@bot.command(name="truth", description="Get a truth question to answer")
@cooldown(10)
async def truth(ctx: commands.Context):
    question = random.choice(TRUTH_QUESTIONS)
    embed = discord.Embed(title="😳 Truth!", description=question, color=0xFF6B9D)
    embed.set_footer(text=f"Question for {ctx.author.display_name} — be honest!")
    await ctx.send(embed=embed)


@bot.command(name="dare", description="Get a dare challenge")
@cooldown(10)
async def dare(ctx: commands.Context):
    challenge = random.choice(DARE_CHALLENGES)
    embed = discord.Embed(title="😈 Dare!", description=challenge, color=0xFF4500)
    embed.set_footer(text=f"Dare for {ctx.author.display_name} — no backing out!")
    await ctx.send(embed=embed)


@bot.command(name="neverhaveiever", description="Play Never Have I Ever")
@cooldown(10)
async def neverhaveiever(ctx: commands.Context):
    statement = random.choice(NHIE_STATEMENTS)
    embed = discord.Embed(title="🤚 Never Have I Ever...", description=f"**{statement}**", color=0x9B59B6)
    embed.set_footer(text="React with ✅ if you HAVE, ❌ if you haven't!")
    msg = await ctx.send(embed=embed)
    await msg.add_reaction("✅")
    await msg.add_reaction("❌")


class BattleView(discord.ui.View):
    def __init__(self, challenger: discord.Member, opponent: discord.Member, bet: int):
        super().__init__(timeout=30)
        self.challenger = challenger
        self.opponent = opponent
        self.bet = bet
        self.accepted = False

    @discord.ui.button(label="Accept Battle", style=discord.ButtonStyle.danger, emoji="⚔️")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            return await interaction.response.send_message("This challenge isn't for you!", ephemeral=True)
        self.accepted = True
        self.stop()

        # Check balances
        c_wallet, _ = await db.get_balance(self.challenger.id, interaction.guild_id)
        o_wallet, _ = await db.get_balance(self.opponent.id, interaction.guild_id)

        if c_wallet < self.bet or o_wallet < self.bet:
            return await interaction.response.edit_message(
                embed=EmbedFactory.error("Battle Cancelled", "One of you doesn't have enough coins!"), view=None)

        await db.update_balance(self.challenger.id, interaction.guild_id, wallet_delta=-self.bet)
        await db.update_balance(self.opponent.id, interaction.guild_id, wallet_delta=-self.bet)

        # Simulate battle (3 rounds)
        c_hp = 100; o_hp = 100
        log_lines = []
        for rd in range(1, 4):
            c_dmg = random.randint(15, 40)
            o_dmg = random.randint(15, 40)
            o_hp -= c_dmg; c_hp -= o_dmg
            log_lines.append(f"**Round {rd}:** {self.challenger.display_name} hits for `{c_dmg}` | {self.opponent.display_name} hits for `{o_dmg}`")
            if o_hp <= 0 or c_hp <= 0: break

        if c_hp > o_hp:
            winner, loser = self.challenger, self.opponent
        elif o_hp > c_hp:
            winner, loser = self.opponent, self.challenger
        else:
            # Tie — refund
            await db.update_balance(self.challenger.id, interaction.guild_id, wallet_delta=self.bet)
            await db.update_balance(self.opponent.id, interaction.guild_id, wallet_delta=self.bet)
            return await interaction.response.edit_message(
                embed=discord.Embed(title="⚔️ Battle — TIE!", description="\n".join(log_lines) + "\n\n**It's a draw! Bets refunded.**", color=Config.COLOR_WARNING),
                view=None
            )

        await db.update_balance(winner.id, interaction.guild_id, wallet_delta=self.bet * 2)
        embed = discord.Embed(
            title=f"⚔️ Battle Result — {winner.display_name} wins!",
            description="\n".join(log_lines) + f"\n\n🏆 **{winner.mention}** wins **{fmt_number(self.bet * 2)}** coins!",
            color=Config.COLOR_SUCCESS
        )
        embed.add_field(name=f"{self.challenger.display_name} HP", value=f"`{max(0, c_hp)}`", inline=True)
        embed.add_field(name=f"{self.opponent.display_name} HP", value=f"`{max(0, o_hp)}`", inline=True)
        await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            return await interaction.response.send_message("This isn't your challenge.", ephemeral=True)
        self.stop()
        await interaction.response.edit_message(embed=EmbedFactory.error("Battle Declined", f"{self.opponent.display_name} ran away!"), view=None)


@bot.command(name="battle", description="Challenge another user to a coin battle")
@app_commands.describe(opponent="Who to challenge", bet="Coins to bet (default 100)")
async def battle(ctx: commands.Context, opponent: discord.Member, bet: int = 100):
    if opponent.bot or opponent.id == ctx.author.id:
        return await ctx.send(embed=EmbedFactory.error("Invalid Target", "You can't battle bots or yourself."), ephemeral=True)
    if bet < 1:
        return await ctx.send(embed=EmbedFactory.error("Invalid Bet", "Minimum bet is 1 coin."), ephemeral=True)

    wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
    if wallet < bet:
        return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You only have {fmt_number(wallet)} coins."), ephemeral=True)

    view = BattleView(ctx.author, opponent, bet)
    embed = discord.Embed(
        title="⚔️ Battle Challenge!",
        description=f"{ctx.author.mention} challenges {opponent.mention} to battle!\n\nBet: **{fmt_number(bet)}** coins each\nLoser loses their coins!",
        color=Config.COLOR_DANGER
    )
    embed.set_footer(text=f"{opponent.display_name}, you have 30 seconds to respond.")
    await ctx.send(content=opponent.mention, embed=embed, view=view)


# ══════════════════════════════════════════════════════════════
#  ECONOMY EVENT
# ══════════════════════════════════════════════════════════════

class CoinRainButton(discord.ui.View):
    def __init__(self, amount_per_grab: int, total_grabs: int, claimed: set):
        super().__init__(timeout=30)
        self.amount = amount_per_grab
        self.total = total_grabs
        self.claimed: set = claimed

    @discord.ui.button(label="Grab Coins! 💰", style=discord.ButtonStyle.success, emoji="🪙")
    async def grab(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id in self.claimed:
            return await interaction.response.send_message("You already grabbed coins!", ephemeral=True)
        if len(self.claimed) >= self.total:
            button.disabled = True
            return await interaction.response.send_message("All coins have been claimed!", ephemeral=True)
        self.claimed.add(interaction.user.id)
        await db.update_balance(interaction.user.id, interaction.guild_id, wallet_delta=self.amount)
        await interaction.response.send_message(
            f"🪙 You grabbed **{fmt_number(self.amount)}** coins! ({len(self.claimed)}/{self.total} claimed)", ephemeral=True)
        if len(self.claimed) >= self.total:
            button.disabled = True
            await interaction.message.edit(view=self)
            self.stop()


@bot.command(name="coinrain", description="Start a coin drop event for the server")
@commands.has_permissions(manage_guild=True)
@app_commands.describe(total_coins="Total coins to drop (default 5000)", max_claimers="Max number of people who can claim (default 10)")
async def coinrain(ctx: commands.Context, total_coins: int = 5000, max_claimers: int = 10):
    if total_coins < 100:
        return await ctx.send(embed=EmbedFactory.error("Too Low", "Minimum coin rain is 100 coins."), ephemeral=True)
    if max_claimers < 1:
        return await ctx.send(embed=EmbedFactory.error("Invalid", "Need at least 1 claimer slot."), ephemeral=True)

    per_person = total_coins // max_claimers
    claimed: set = set()
    view = CoinRainButton(per_person, max_claimers, claimed)

    embed = discord.Embed(
        title="🌧️ COIN RAIN!",
        description=f"**{ctx.author.mention}** started a coin rain!\n\n💰 **{fmt_number(per_person)}** coins per grab\n👥 First **{max_claimers}** people to click win!\n\n⏰ Lasts **30 seconds**!",
        color=0xFFD700
    )
    embed.set_footer(text="Click the button to grab your coins!")
    await ctx.send(embed=embed, view=view)


# ══════════════════════════════════════════════════════════════
#  GAME COMMANDS
# ══════════════════════════════════════════════════════════════

# ─── CONNECT 4 ─────────────────────────────────────────────

EMPTY = "⬛"
RED   = "🔴"
BLUE  = "🔵"
C4_COLS = 7
C4_ROWS = 6

def c4_check_win(board, piece):
    for r in range(C4_ROWS):
        for c in range(C4_COLS - 3):
            if all(board[r][c+i] == piece for i in range(4)): return True
    for r in range(C4_ROWS - 3):
        for c in range(C4_COLS):
            if all(board[r+i][c] == piece for i in range(4)): return True
    for r in range(C4_ROWS - 3):
        for c in range(C4_COLS - 3):
            if all(board[r+i][c+i] == piece for i in range(4)): return True
    for r in range(3, C4_ROWS):
        for c in range(C4_COLS - 3):
            if all(board[r-i][c+i] == piece for i in range(4)): return True
    return False

def c4_render(board):
    header = "1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣7️⃣"
    return header + "\n" + "\n".join("".join(row) for row in board)


class Connect4ColView(discord.ui.View):
    def __init__(self, game: dict):
        super().__init__(timeout=120)
        self.game = game
        for col in range(1, 8):
            btn = discord.ui.Button(label=str(col), style=discord.ButtonStyle.secondary, row=col // 4)
            btn.callback = self._make_callback(col - 1)
            self.add_item(btn)

    def _make_callback(self, col: int):
        async def callback(interaction: discord.Interaction):
            game = self.game
            if interaction.user.id != game["players"][game["turn"]].id:
                return await interaction.response.send_message("It's not your turn!", ephemeral=True)
            board = game["board"]
            # Drop piece
            placed = False
            for r in range(C4_ROWS - 1, -1, -1):
                if board[r][col] == EMPTY:
                    piece = RED if game["turn"] == 0 else BLUE
                    board[r][col] = piece
                    placed = True
                    break
            if not placed:
                return await interaction.response.send_message("That column is full!", ephemeral=True)

            piece = RED if game["turn"] == 0 else BLUE
            current_player = game["players"][game["turn"]]
            if c4_check_win(board, piece):
                self.stop()
                del _connect4_games[interaction.channel_id]
                return await interaction.response.edit_message(
                    content=c4_render(board) + f"\n\n🏆 **{current_player.display_name}** wins!",
                    view=None
                )
            if all(board[0][c] != EMPTY for c in range(C4_COLS)):
                self.stop()
                del _connect4_games[interaction.channel_id]
                return await interaction.response.edit_message(content=c4_render(board) + "\n\n🤝 **It's a tie!**", view=None)

            game["turn"] = 1 - game["turn"]
            next_player = game["players"][game["turn"]]
            turn_emoji = RED if game["turn"] == 0 else BLUE
            await interaction.response.edit_message(
                content=c4_render(board) + f"\n\n{turn_emoji} **{next_player.display_name}'s turn**",
                view=self
            )
        return callback


@bot.command(name="connect4", description="Play Connect 4 against another user")
@app_commands.describe(opponent="Who to play against")
async def connect4(ctx: commands.Context, opponent: discord.Member):
    if opponent.bot or opponent.id == ctx.author.id:
        return await ctx.send(embed=EmbedFactory.error("Invalid Opponent", "You can't play against bots or yourself."), ephemeral=True)
    if ctx.channel.id in _connect4_games:
        return await ctx.send(embed=EmbedFactory.warning("Game Active", "There's already a Connect 4 game in this channel."), ephemeral=True)

    board = [[EMPTY] * C4_COLS for _ in range(C4_ROWS)]
    game = {"board": board, "players": [ctx.author, opponent], "turn": 0}
    _connect4_games[ctx.channel.id] = game
    view = Connect4ColView(game)
    await ctx.send(
        content=c4_render(board) + f"\n\n🔴 **{ctx.author.display_name}** vs 🔵 **{opponent.display_name}**\n🔴 **{ctx.author.display_name}'s turn**",
        view=view
    )


# ─── WORD CHAIN ─────────────────────────────────────────────

@bot.command(name="wordchain", description="Start a Word Chain game in this channel")
async def wordchain(ctx: commands.Context):
    if ctx.channel.id in _wordchain_games:
        return await ctx.send(embed=EmbedFactory.warning("Already Running", "There's already a Word Chain game here. End it first."))

    _wordchain_games[ctx.channel.id] = {
        "last_word": None,
        "used_words": set(),
        "last_player": None,
        "started_by": ctx.author.id,
    }
    await ctx.send(embed=discord.Embed(
        title="🔤 Word Chain Started!",
        description=(
            "**Rules:**\n"
            "• Each word must start with the last letter of the previous word\n"
            "• No repeating words\n"
            "• Same player can't go twice in a row\n\n"
            "Type any word to start the chain!"
        ),
        color=Config.COLOR_PRIMARY
    ))


@bot.command(name="wordchainend", description="End the Word Chain game in this channel")
async def wordchainend(ctx: commands.Context):
    if ctx.channel.id not in _wordchain_games:
        return await ctx.send(embed=EmbedFactory.error("No Game", "No Word Chain game is running here."))
    game = _wordchain_games.pop(ctx.channel.id)
    await ctx.send(embed=discord.Embed(
        title="🔤 Word Chain Ended",
        description=f"Chain length: **{len(game['used_words'])}** words\nLast word: **{game['last_word'] or 'None'}**",
        color=Config.COLOR_INFO
    ))


# ─── MAFIA ──────────────────────────────────────────────────

class MafiaJoinView(discord.ui.View):
    def __init__(self, game_data: dict):
        super().__init__(timeout=60)
        self.game_data = game_data

    @discord.ui.button(label="Join Mafia", style=discord.ButtonStyle.success, emoji="🎭")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = interaction.user.id
        if uid in [p["id"] for p in self.game_data["players"]]:
            return await interaction.response.send_message("You're already in the game!", ephemeral=True)
        self.game_data["players"].append({"id": uid, "name": interaction.user.display_name, "alive": True})
        await interaction.response.send_message(
            f"✅ You joined Mafia! ({len(self.game_data['players'])} players)", ephemeral=True)


@bot.command(name="mafia", description="Start a text-based Mafia game")
async def mafia(ctx: commands.Context):
    if ctx.guild.id in _mafia_games:
        return await ctx.send(embed=EmbedFactory.warning("Game Active", "A Mafia game is already running in this server."))

    game_data = {"players": [{"id": ctx.author.id, "name": ctx.author.display_name, "alive": True}], "host": ctx.author.id}
    _mafia_games[ctx.guild.id] = game_data

    view = MafiaJoinView(game_data)
    embed = discord.Embed(
        title="🎭 Mafia — Recruiting!",
        description=f"**{ctx.author.mention}** is hosting a game of Mafia!\n\nNeed at least **4 players**. Joining closes in **60 seconds**.\n\nClick below to join!",
        color=0x2C2F33
    )
    await ctx.send(embed=embed, view=view)
    await asyncio.sleep(60)
    view.stop()

    players = game_data["players"]
    if len(players) < 4:
        _mafia_games.pop(ctx.guild.id, None)
        return await ctx.channel.send(embed=EmbedFactory.warning("Mafia Cancelled", f"Not enough players ({len(players)}/4 minimum)."))

    # Assign roles
    mafia_count = max(1, len(players) // 4)
    roles = ["Mafia"] * mafia_count + ["Villager"] * (len(players) - mafia_count - 1) + ["Detective"]
    random.shuffle(roles)

    role_map = {}
    for player, role in zip(players, roles):
        player["role"] = role
        role_map[player["id"]] = role

    # DM roles
    failed_dms = []
    for player in players:
        try:
            member = ctx.guild.get_member(player["id"])
            if member:
                role_emoji = "🔪" if player["role"] == "Mafia" else ("🕵️" if player["role"] == "Detective" else "👨‍🌾")
                await member.send(embed=discord.Embed(
                    title=f"🎭 Your Mafia Role: {role_emoji} {player['role']}",
                    description=(
                        "**Mafia:** Eliminate villagers each night. Don't get caught!\n" if player["role"] == "Mafia"
                        else "**Detective:** Each day you can investigate one player. Find the Mafia!\n" if player["role"] == "Detective"
                        else "**Villager:** Vote to eliminate suspicious players each round!\n"
                    ),
                    color=Config.COLOR_DANGER if player["role"] == "Mafia" else Config.COLOR_INFO
                ))
        except discord.Forbidden:
            failed_dms.append(player["name"])

    player_list = "\n".join([f"• {p['name']}" for p in players])
    embed = discord.Embed(
        title="🎭 Mafia — Game Starting!",
        description=f"**Players ({len(players)}):**\n{player_list}\n\n**Roles have been DMed!**\n\n**Day 1 begins — discuss and vote using `/mafiaelim @user`.**",
        color=0x2C2F33
    )
    if failed_dms:
        embed.add_field(name="⚠️ DM Failed", value=", ".join(failed_dms) + " couldn't receive their roles (DMs closed).")
    await ctx.channel.send(embed=embed)


@bot.command(name="mafiaelim", description="Vote to eliminate a Mafia player")
@app_commands.describe(suspect="The player to vote against")
async def mafiaelim(ctx: commands.Context, suspect: discord.Member):
    if ctx.guild.id not in _mafia_games:
        return await ctx.send(embed=EmbedFactory.error("No Game", "No Mafia game is running."))
    game = _mafia_games[ctx.guild.id]
    players = game["players"]
    alive = [p for p in players if p["alive"]]
    target = next((p for p in alive if p["id"] == suspect.id), None)
    if not target:
        return await ctx.send(embed=EmbedFactory.error("Invalid Target", "That player isn't in the game or is already eliminated."))

    target["alive"] = False
    role = target.get("role", "Unknown")
    await ctx.send(embed=discord.Embed(
        title="⚔️ Player Eliminated!",
        description=f"**{suspect.display_name}** has been eliminated!\nThey were a **{role}**.",
        color=Config.COLOR_DANGER
    ))

    alive_after = [p for p in players if p["alive"]]
    mafia_alive = [p for p in alive_after if p.get("role") == "Mafia"]
    village_alive = [p for p in alive_after if p.get("role") != "Mafia"]

    if not mafia_alive:
        _mafia_games.pop(ctx.guild.id, None)
        await ctx.channel.send(embed=discord.Embed(
            title="🎉 Village Wins!", description="All Mafia members have been eliminated! The village is safe.", color=Config.COLOR_SUCCESS))
    elif len(mafia_alive) >= len(village_alive):
        _mafia_games.pop(ctx.guild.id, None)
        await ctx.channel.send(embed=discord.Embed(
            title="🔪 Mafia Wins!", description="The Mafia now controls the village. Everyone else is eliminated.", color=Config.COLOR_DANGER))


# ─── UNO ────────────────────────────────────────────────────

UNO_COLORS = ["🔴", "🔵", "🟡", "🟢"]
UNO_VALUES = ["0","1","2","3","4","5","6","7","8","9","Skip","Reverse","+2"]
UNO_WILDS  = ["Wild", "Wild +4"]

def build_uno_deck():
    deck = []
    for color in UNO_COLORS:
        for val in UNO_VALUES:
            deck.append(f"{color} {val}")
            if val != "0":
                deck.append(f"{color} {val}")
    for _ in range(4):
        deck.append("🌈 Wild")
        deck.append("🌈 Wild +4")
    random.shuffle(deck)
    return deck

def uno_card_playable(card: str, top: str) -> bool:
    if card.startswith("🌈"): return True
    c_color, c_val = card.split(" ", 1)
    t_color, t_val = top.split(" ", 1)
    return c_color == t_color or c_val == t_val or t_color == "🌈"


class UnoPlayView(discord.ui.View):
    def __init__(self, game: dict):
        super().__init__(timeout=60)
        self.game = game

    @discord.ui.button(label="View My Hand", style=discord.ButtonStyle.primary, emoji="🃏")
    async def view_hand(self, interaction: discord.Interaction, button: discord.ui.Button):
        game = self.game
        uid = interaction.user.id
        if uid not in game["hands"]:
            return await interaction.response.send_message("You're not in this game!", ephemeral=True)
        hand = game["hands"][uid]
        hand_str = "\n".join([f"`{i+1}.` {card}" for i, card in enumerate(hand)])
        await interaction.response.send_message(
            f"**Your hand ({len(hand)} cards):**\n{hand_str}\n\nTop card: **{game['top']}**\nPlay with `/unoplay <card_number>`",
            ephemeral=True
        )

    @discord.ui.button(label="Draw Card", style=discord.ButtonStyle.secondary, emoji="🎴")
    async def draw_card(self, interaction: discord.Interaction, button: discord.ui.Button):
        game = self.game
        uid = interaction.user.id
        if uid != game["players"][game["turn"]]:
            return await interaction.response.send_message("It's not your turn!", ephemeral=True)
        if not game["deck"]:
            game["deck"] = build_uno_deck()
        card = game["deck"].pop()
        game["hands"][uid].append(card)
        current_idx = game["turn"]
        game["turn"] = (game["turn"] + 1) % len(game["players"])
        next_uid = game["players"][game["turn"]]
        next_member = interaction.guild.get_member(next_uid)
        await interaction.response.send_message(f"You drew **{card}** and passed your turn.", ephemeral=True)
        await interaction.message.edit(
            content=f"🎴 **UNO** | Top card: **{game['top']}**\n<@{next_uid}>'s turn ({len(game['hands'].get(next_uid, []))} cards)",
            view=self
        )


@bot.command(name="uno", description="Start an UNO game")
async def uno(ctx: commands.Context):
    if ctx.channel.id in _uno_games:
        return await ctx.send(embed=EmbedFactory.warning("Already Running", "An UNO game is already in this channel."))

    deck = build_uno_deck()
    # Deal 7 cards to starter
    hand = [deck.pop() for _ in range(7)]
    top = deck.pop()
    # Ensure top is not a wild
    while top.startswith("🌈"):
        deck.insert(0, top)
        random.shuffle(deck)
        top = deck.pop()

    game = {
        "deck": deck,
        "hands": {ctx.author.id: hand},
        "players": [ctx.author.id],
        "turn": 0,
        "top": top,
        "direction": 1,
    }
    _uno_games[ctx.channel.id] = game

    view = UnoPlayView(game)
    embed = discord.Embed(
        title="🎴 UNO Game Started!",
        description=(
            f"**{ctx.author.mention}** started UNO!\n\n"
            f"Top card: **{top}**\n\n"
            "Use **View My Hand** to see your cards, then `/unoplay <number>` to play.\n"
            "Use **Draw Card** to draw and pass."
        ),
        color=0xE74C3C
    )
    embed.set_footer(text="Other players: use /unojoin to join!")
    await ctx.send(embed=embed, view=view)


@bot.command(name="unojoin", description="Join the current UNO game in this channel")
async def unojoin(ctx: commands.Context):
    if ctx.channel.id not in _uno_games:
        return await ctx.send(embed=EmbedFactory.error("No Game", "No UNO game is running here. Start one with `/uno`."))
    game = _uno_games[ctx.channel.id]
    if ctx.author.id in game["players"]:
        return await ctx.send(embed=EmbedFactory.warning("Already In", "You're already in this UNO game."), ephemeral=True)
    hand = [game["deck"].pop() for _ in range(7)]
    game["hands"][ctx.author.id] = hand
    game["players"].append(ctx.author.id)
    await ctx.send(embed=EmbedFactory.success("Joined!", f"{ctx.author.mention} joined the UNO game! ({len(game['players'])} players)"))


@bot.command(name="unoplay", description="Play a card in UNO")
@app_commands.describe(card_number="The number of the card in your hand (use 'View My Hand' to see)")
async def unoplay(ctx: commands.Context, card_number: int):
    if ctx.channel.id not in _uno_games:
        return await ctx.send(embed=EmbedFactory.error("No Game", "No UNO game here."), ephemeral=True)
    game = _uno_games[ctx.channel.id]
    uid = ctx.author.id
    if uid not in game["players"]:
        return await ctx.send(embed=EmbedFactory.error("Not In Game", "You're not in this UNO game."), ephemeral=True)
    if game["players"][game["turn"]] != uid:
        return await ctx.send(embed=EmbedFactory.error("Not Your Turn", "Wait for your turn!"), ephemeral=True)

    hand = game["hands"].get(uid, [])
    idx = card_number - 1
    if idx < 0 or idx >= len(hand):
        return await ctx.send(embed=EmbedFactory.error("Invalid Card", f"Pick a number between 1 and {len(hand)}."), ephemeral=True)

    card = hand[idx]
    if not uno_card_playable(card, game["top"]):
        return await ctx.send(embed=EmbedFactory.error("Can't Play", f"**{card}** can't be played on **{game['top']}**."), ephemeral=True)

    hand.pop(idx)
    game["top"] = card

    # Check win
    if len(hand) == 0:
        _uno_games.pop(ctx.channel.id, None)
        return await ctx.send(embed=discord.Embed(
            title="🎉 UNO — Winner!",
            description=f"**{ctx.author.mention}** played their last card and wins! 🏆",
            color=Config.COLOR_SUCCESS
        ))

    # Handle special cards
    next_turn = (game["turn"] + game["direction"]) % len(game["players"])
    extra_msg = ""

    if "Skip" in card:
        next_turn = (next_turn + game["direction"]) % len(game["players"])
        extra_msg = " — Next player **skipped**!"
    elif "Reverse" in card:
        game["direction"] *= -1
        next_turn = (game["turn"] + game["direction"]) % len(game["players"])
        extra_msg = " — Direction **reversed**!"
    elif "+2" in card:
        draw_uid = game["players"][next_turn]
        drawn = [game["deck"].pop() for _ in range(min(2, len(game["deck"])))]
        game["hands"].setdefault(draw_uid, []).extend(drawn)
        extra_msg = f" — <@{draw_uid}> draws **2 cards**!"
        next_turn = (next_turn + game["direction"]) % len(game["players"])
    elif "+4" in card:
        draw_uid = game["players"][next_turn]
        drawn = [game["deck"].pop() for _ in range(min(4, len(game["deck"])))]
        game["hands"].setdefault(draw_uid, []).extend(drawn)
        extra_msg = f" — <@{draw_uid}> draws **4 cards**!"
        next_turn = (next_turn + game["direction"]) % len(game["players"])

    if len(hand) == 1:
        extra_msg += f" — ⚠️ **{ctx.author.display_name}: UNO!**"

    game["turn"] = next_turn
    next_uid = game["players"][game["turn"]]
    view = UnoPlayView(game)
    await ctx.send(
        content=f"🎴 **{ctx.author.display_name}** played **{card}**{extra_msg}\n\nTop card: **{game['top']}**\n<@{next_uid}>'s turn ({len(game['hands'].get(next_uid, []))} cards)",
        view=view
    )


# ─── POKÉMON ────────────────────────────────────────────────

@bot.command(name="pokemon", description="Catch a wild Pokémon and battle it!")
@cooldown(30)
async def pokemon(ctx: commands.Context):
    await ctx.defer()
    wild = random.choice(POKEMON_LIST).copy()
    wild["current_hp"] = wild["hp"]

    # Player gets a random Pokemon too
    player_mon = random.choice(POKEMON_LIST).copy()
    player_mon["current_hp"] = player_mon["hp"]

    battle_log = [f"A wild **{wild['emoji']} {wild['name']}** appeared! (HP: {wild['hp']})"]
    battle_log.append(f"You send out **{player_mon['emoji']} {player_mon['name']}**! (HP: {player_mon['hp']})")

    # Auto-battle (3 rounds)
    for rd in range(1, 6):
        if wild["current_hp"] <= 0 or player_mon["current_hp"] <= 0:
            break
        p_dmg = max(1, random.randint(player_mon["atk"] // 2, player_mon["atk"]))
        w_dmg = max(1, random.randint(wild["atk"] // 2, wild["atk"]))
        wild["current_hp"] = max(0, wild["current_hp"] - p_dmg)
        player_mon["current_hp"] = max(0, player_mon["current_hp"] - w_dmg)
        battle_log.append(
            f"**Round {rd}:** {player_mon['name']} hits `{p_dmg}` dmg | {wild['name']} hits `{w_dmg}` dmg"
        )

    player_won = player_mon["current_hp"] > wild["current_hp"]
    hp_bar_wild   = make_bar(max(0, wild["current_hp"]),   wild["hp"],       10)
    hp_bar_player = make_bar(max(0, player_mon["current_hp"]), player_mon["hp"], 10)

    if player_won:
        reward = random.randint(50, 300)
        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=reward)
        result_text = f"🏆 **You won!** Earned **{fmt_number(reward)}** coins!"
        color = Config.COLOR_SUCCESS
    else:
        result_text = f"💀 **{wild['name']} won!** Better luck next time."
        color = Config.COLOR_DANGER

    embed = discord.Embed(title=f"⚡ Pokémon Battle!", color=color)
    embed.add_field(
        name="Battle Log",
        value="\n".join(battle_log[-5:]),  # last 5 lines to stay within limits
        inline=False
    )
    embed.add_field(
        name=f"{player_mon['emoji']} {player_mon['name']}",
        value=f"HP: `{hp_bar_player}` {max(0, player_mon['current_hp'])}/{player_mon['hp']}",
        inline=True
    )
    embed.add_field(
        name=f"{wild['emoji']} {wild['name']}",
        value=f"HP: `{hp_bar_wild}` {max(0, wild['current_hp'])}/{wild['hp']}",
        inline=True
    )
    embed.add_field(name="Result", value=result_text, inline=False)
    await ctx.send(embed=embed)


# ══════════════════════════════════════════════════════════════
#  TICKET MANAGEMENT COMMANDS
# ══════════════════════════════════════════════════════════════

@bot.hybrid_command(name="ticketrename", description="Rename a ticket channel")
@commands.has_permissions(manage_channels=True)
@app_commands.describe(new_name="New name for this ticket channel")
async def ticketrename(ctx: commands.Context, *, new_name: str):
    ticket = await db.get_ticket(ctx.channel.id)
    if not ticket:
        return await ctx.send(embed=EmbedFactory.error("Not a Ticket", "This command can only be used inside a ticket channel."), ephemeral=True)

    # Sanitize name
    new_name = new_name.lower().replace(" ", "-")[:50]
    old_name = ctx.channel.name
    await ctx.channel.edit(name=f"ticket-{new_name}")
    await ctx.send(embed=EmbedFactory.success("Ticket Renamed", f"Channel renamed from `{old_name}` to `ticket-{new_name}`."))


@bot.hybrid_command(name="ticketpriority", description="Set the priority of this ticket")
@commands.has_permissions(manage_channels=True)
@app_commands.describe(priority="Priority level: low, normal, high, urgent")
@app_commands.choices(priority=[
    app_commands.Choice(name="Low",    value="low"),
    app_commands.Choice(name="Normal", value="normal"),
    app_commands.Choice(name="High",   value="high"),
    app_commands.Choice(name="Urgent", value="urgent"),
])
async def ticketpriority(ctx: commands.Context, priority: str):
    ticket = await db.get_ticket(ctx.channel.id)
    if not ticket:
        return await ctx.send(embed=EmbedFactory.error("Not a Ticket", "This command can only be used inside a ticket channel."), ephemeral=True)

    priority_config = {
        "low":    ("🟢", Config.COLOR_SUCCESS),
        "normal": ("🔵", Config.COLOR_INFO),
        "high":   ("🟠", Config.COLOR_WARNING),
        "urgent": ("🔴", Config.COLOR_DANGER),
    }
    emoji, color = priority_config.get(priority, ("🔵", Config.COLOR_INFO))

    await db.execute(
        "UPDATE tickets SET priority = ? WHERE channel_id = ?",
        (priority, ctx.channel.id)
    )

    # Add priority tag to channel name if not already there
    name = ctx.channel.name
    for p in ("low", "normal", "high", "urgent"):
        name = name.replace(f"-{p}", "")
    await ctx.channel.edit(name=f"{name}-{priority}")

    embed = discord.Embed(
        title=f"{emoji} Ticket Priority Updated",
        description=f"Priority set to **{priority.upper()}**",
        color=color
    )
    embed.set_footer(text=f"Updated by {ctx.author}")
    await ctx.send(embed=embed)


@bot.hybrid_command(name="tickettransfer", description="Transfer this ticket to another staff member")
@commands.has_permissions(manage_channels=True)
@app_commands.describe(staff="The staff member to transfer this ticket to")
async def tickettransfer(ctx: commands.Context, staff: discord.Member):
    ticket = await db.get_ticket(ctx.channel.id)
    if not ticket:
        return await ctx.send(embed=EmbedFactory.error("Not a Ticket", "This command can only be used inside a ticket channel."), ephemeral=True)
    if staff.bot:
        return await ctx.send(embed=EmbedFactory.error("Invalid Target", "You can't transfer a ticket to a bot."), ephemeral=True)

    # Grant the new staff member access and update claim
    await ctx.channel.set_permissions(staff, read_messages=True, send_messages=True)
    await db.claim_ticket(ticket["id"], staff.id)

    embed = discord.Embed(
        title="🎫 Ticket Transferred",
        description=f"This ticket has been transferred to {staff.mention}.",
        color=Config.COLOR_INFO
    )
    embed.add_field(name="Transferred by", value=ctx.author.mention, inline=True)
    embed.add_field(name="New Handler", value=staff.mention, inline=True)
    embed.set_footer(text="The new handler has been given channel access.")
    await ctx.send(embed=embed)

    # Try to notify the new handler via DM
    try:
        await staff.send(embed=discord.Embed(
            title="🎫 Ticket Transferred to You",
            description=f"You've been assigned ticket **#{ticket['id']}** in **{ctx.guild.name}**.\n[Jump to ticket]({ctx.channel.jump_url})",
            color=Config.COLOR_INFO
        ))
    except discord.Forbidden:
        pass





@bot.hybrid_command(name="moderate", description="AI-moderate a message")
@commands.has_permissions(moderate_members=True)
@app_commands.describe(message_id="Message ID to analyze")
async def moderate_cmd(ctx: commands.Context, message_id: str):
    if not ai.available:
        return await ctx.send(
            embed=EmbedFactory.error("AI Unavailable", "Set GROQ_API_KEY in .env"),
            ephemeral=True
        )
    
    try:
        msg = await ctx.channel.fetch_message(int(message_id))
    except (ValueError, discord.NotFound):
        return await ctx.send(
            embed=EmbedFactory.error("Not Found", "Message not found."),
            ephemeral=True
        )
    
    await ctx.defer()
    result = await ai.moderate_content(msg.content)
    
    verdict = result["verdict"]
    confidence = result["confidence"]
    reason = result["reason"]
    
    color_map = {
        "SAFE": Config.COLOR_SUCCESS,
        "WARN": Config.COLOR_WARNING,
        "DELETE": Config.COLOR_WARNING,
        "TIMEOUT": Config.COLOR_DANGER,
        "BAN": Config.COLOR_DARK_RED
    }
    
    embed = EmbedFactory.base(
        f"🛡️ AI Moderation — {verdict}",
        f"**Verdict:** `{verdict}`\n"
        f"**Confidence:** `{confidence*100:.1f}%`\n"
        f"**Reason:** {reason}\n\n"
        f"**Message:** {msg.content[:500]}"
    )
    await ctx.send(embed=embed)


# ════════════════════════════════════════════════════════════
#  RUN
# ════════════════════════════════════════════════════════════

def main():
    """Main entry point."""
    errors = Config.validate()
    if errors:
        log.error("Configuration errors:")
        for err in errors:
            log.error(f"  - {err}")
        log.error("Please check your .env file")
        sys.exit(1)

    lock_file = Path(".bot.lock")
    if lock_file.exists():
        existing_pid = None
        try:
            existing_pid = int(lock_file.read_text().strip())
        except Exception:
            pass
        if existing_pid and existing_pid != os.getpid() and is_process_alive(existing_pid):
            log.error(f"Another bot instance is already running (pid={existing_pid}). Exiting.")
            sys.exit(1)
        lock_file.unlink(missing_ok=True)

    lock_file.write_text(str(os.getpid()), encoding="utf-8")

    log.info(f"Starting {Config.BOT_NAME}...")
    log.info(f"Python: {sys.version}")
    log.info(f"discord.py: {discord.__version__}")
    
    try:
        bot.run(Config.DISCORD_TOKEN, log_handler=None)
    except discord.LoginFailure:
        log.error("Invalid Discord token. Check your .env file.")
    except KeyboardInterrupt:
        log.info("Shutting down...")
    except Exception as e:
        log.exception(f"Fatal error: {e}")
    finally:
        try:
            lock_file.unlink(missing_ok=True)
        except Exception:
            pass


if __name__ == "__main__":
    main()
