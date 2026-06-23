from __future__ import annotations

import json
import time
import random
import sqlite3
import asyncio
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from contextlib import asynccontextmanager

from .config import Config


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
            try:
                db.execute("ALTER TABLE infractions ADD COLUMN moderator_id INTEGER")
            except sqlite3.OperationalError:
                pass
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
        await self.execute(
            "UPDATE reputation SET points = ? WHERE user_id = ? AND guild_id = ?",
            (points, user_id, guild_id)
        )

    async def add_xp(self, user_id: int, guild_id: int, amount: int) -> Tuple[int, int, bool]:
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
        await self.execute(
            "UPDATE users SET level = ? WHERE user_id = ? AND guild_id = ?",
            (level, user_id, guild_id)
        )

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
        history_json = json.dumps(history[-10:])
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
        allowed_columns = {"anti_nuke_enabled", "anti_spam", "anti_invite", "anti_scam",
                          "anti_mention", "max_mentions", "toxicity_threshold", "mod_mode", "log_channel"}
        if setting not in allowed_columns:
            return
        await self.execute(
            f"UPDATE automod SET {setting} = ? WHERE guild_id = ?",
            (value, guild_id)
        )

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
