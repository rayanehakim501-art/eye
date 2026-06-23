from __future__ import annotations
import os, sys, time, logging, asyncio
from pathlib import Path
import discord
from discord.ext import commands
from core.config import Config, CONFIG, log
from core.database import db

# ─── Render keep-alive (disabled locally) ───
KEEPALIVE_ENABLED = os.environ.get("RENDER", "") == "true" or os.environ.get("KEEPALIVE", "").lower() == "true"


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

    async def setup_hook(self):
        log.info("Setting up bot...")
        cogs_list = [
            "cogs.events",
            "cogs.moderation",
            "cogs.economy",
            "cogs.music",
            "cogs.games",
            "cogs.fun",
            "cogs.utility",
            "cogs.exclusive",
            "cogs.space",
        ]
        for cog in cogs_list:
            try:
                await self.load_extension(cog)
                log.info(f"Loaded cog: {cog}")
            except Exception as e:
                log.error(f"Failed to load cog {cog}: {e}")

        try:
            synced = await self.tree.sync()
            log.info(f"Synced {len(synced)} slash commands")
        except Exception as e:
            log.error(f"Failed to sync commands: {e}")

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


bot = GodsEyeBot()


def is_process_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x400, False, pid)
        if not handle:
            return False
        kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def main():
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
    log.info(f"Keep-alive server: {'ENABLED' if KEEPALIVE_ENABLED else 'disabled'}")

    async def start_bot():
        """Start the health server + bot together."""
        if KEEPALIVE_ENABLED:
            try:
                from keep_alive import start_keepalive
                await start_keepalive()
            except Exception as e:
                log.warning(f"Failed to start keep-alive server: {e}")

        await bot.start(Config.DISCORD_TOKEN, log_handler=None)

    try:
        if KEEPALIVE_ENABLED:
            asyncio.run(start_bot())
        else:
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
