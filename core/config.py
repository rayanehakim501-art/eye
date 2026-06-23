from __future__ import annotations

import os
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import discord
from dotenv import load_dotenv


# ════════════════════════════════════════════════════════════
#  ENVIRONMENT & JSON CONFIG LOADER
# ════════════════════════════════════════════════════════════

# Load .env from the project root (parent of core/)
_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_env_path)

_CONFIG_PATH = Path(__file__).resolve().parent.parent / "godseye_merged.json"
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
    TRANSLATE_API_KEY: str = os.getenv("TRANSLATE_API_KEY", "")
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


# ════════════════════════════════════════════════════════════
#  LOGGING
# ════════════════════════════════════════════════════════════

def setup_logging() -> logging.Logger:
    """Configure production logging."""
    logger = logging.getLogger("godseye")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    file_handler = logging.FileHandler(Config.LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))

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


# ── Shared Utilities ────────────────────────────────────────

def is_adminish(ctx) -> bool:
    """Check if user has admin or manage_guild permission."""
    if not getattr(ctx, "guild", None):
        return False
    perms = getattr(ctx.author, "guild_permissions", None)
    if not perms:
        return False
    return bool(getattr(perms, "administrator", False)) or bool(getattr(perms, "manage_guild", False))


def safe_int(x, default: int = 0) -> int:
    try:
        return int(x)
    except Exception:
        return default


class RaidTracker:
    """Tracks member joins to detect raids."""
    def __init__(self):
        self.joins: Dict[int, List[float]] = {}

    def add_join(self, guild_id: int):
        now = time.time()
        self.joins.setdefault(guild_id, []).append(now)
        self.joins[guild_id] = [t for t in self.joins[guild_id] if now - t < 30]

    def is_raiding(self, guild_id: int):
        joins = self.joins.get(guild_id, [])
        return len(joins) >= 5, len(joins)


raid_tracker = RaidTracker()


class EmbedFactory:
    """Consistent embed builder."""

    @staticmethod
    def base(title: str, description: str = "", color: int = Config.COLOR_PRIMARY) -> discord.Embed:
        # Truncate description to Discord's 4096 char limit
        if len(description) > 4090:
            description = description[:4087] + "..."
        embed = discord.Embed(
            title=title,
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
    def music(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base(title, description, Config.COLOR_PRIMARY)

    @staticmethod
    def space(title: str, description: str = "") -> discord.Embed:
        return EmbedFactory.base("Space", f"### {title}\n{description}", 0x0B3D91)
