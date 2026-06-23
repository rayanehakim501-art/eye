"""
Cog — All Discord event handlers, background tasks, UI views, and game state.
"""

from __future__ import annotations

import asyncio
import random
import time
import re
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta, timezone
from contextlib import suppress

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration, raid_tracker
from core.database import db
from core.services import ai, spotify, cooldowns, cooldown

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# ════════════════════════════════════════════════════════════
#  MODULE-LEVEL GAME STATE
# ════════════════════════════════════════════════════════════

_wordchain_games: Dict[int, dict] = {}
_connect4_games: Dict[int, dict] = {}
_mafia_games: Dict[int, dict] = {}
_uno_games: Dict[int, dict] = {}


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
            user = await interaction.client.fetch_user(ticket["user_id"])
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
            user = await interaction.client.fetch_user(int(self.user_id.value))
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
#  EVENTS COG
# ════════════════════════════════════════════════════════════

class Events(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.start_time = time.time()
        self.players: Dict[int, Any] = {}
        self.spam_cooldowns: Dict[Tuple[int, int], List[float]] = {}
        self.xp_cooldowns: Dict[Tuple[int, int], List[float]] = {}
        self.dm_tunnels: Dict[int, int] = {}
        self.hangman_games: Dict[int, Any] = {}
        self.fasttype_games: Dict[int, Any] = {}
        self.user_to_channel: Dict[int, int] = {}
        self._processed_messages: Dict[int, float] = {}
        # Recent-mention cache for ghost-ping fallback: msg_id -> {author_id, channel_id, guild_id, content, ts}
        self._recent_mentions: Dict[int, dict] = {}

    async def cog_load(self):
        self.bot.add_view(TicketPanelView())
        self.bot.add_view(TicketControlView())
        self.bot.tree.on_error = self.on_tree_error
        self.reminder_task.start()
        self.status_task.start()
        self.voice_check_task.start()
        self.giveaway_task.start()

    # ── Events ──────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        now = time.time()
        self._processed_messages = {mid: ts for mid, ts in self._processed_messages.items() if now - ts < 60}
        if message.id in self._processed_messages:
            return
        self._processed_messages[message.id] = now

        if message.guild:
            ft_game = self.fasttype_games.get(message.guild.id)
            if ft_game and ft_game.author_id == message.author.id and ft_game.start_time and not ft_game.end_time:
                strip_prefix = str(self.bot.command_prefix)
                if not message.content.startswith(strip_prefix):
                    ft_game.end(message.content)
                    embed = EmbedFactory.success("⌨️ Fast Type Results", f"{message.author.mention}, you finished!\n\n"
                                                f"**WPM:** `{ft_game.wpm:.2f}`\n"
                                                f"**Accuracy:** `{ft_game.accuracy:.2f}%`")
                    await message.channel.send(embed=embed)
                    del self.fasttype_games[message.guild.id]
                    return

        prefix = str(self.bot.command_prefix)
        content = (message.content or "").strip()
        is_command = False
        if message.guild and content:
            if content.startswith(prefix):
                is_command = True
            elif self.bot.user and self.bot.user.mention in content:
                is_command = True

        if message.guild and message.channel.id in self.dm_tunnels:
            if not is_command:
                user_id = self.dm_tunnels[message.channel.id]
                user = self.bot.get_user(user_id) or await self.bot.fetch_user(user_id)
                if user:
                    try:
                        await user.send(f"**[Support]**: {message.content}")
                        await message.add_reaction("\U0001F4E8")
                        return
                    except discord.Forbidden:
                        await message.channel.send(f"{Icons.ERROR} Unable to send DM to the user.")

        if not message.guild and message.author.id in self.user_to_channel:
            channel_id = self.user_to_channel[message.author.id]
            channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
            if channel:
                await channel.send(f"**[User DM]**: {message.content}")
                return

        await self.bot.process_commands(message)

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

        # Cache messages with mentions for ghost-ping fallback
        if message.guild and message.mentions and not message.author.bot:
            self._recent_mentions[message.id] = {
                "author_id": message.author.id,
                "channel_id": message.channel.id,
                "guild_id": message.guild.id,
                "content": message.content[:500],
                "ts": time.time()
            }
        # Prune stale entries
        now_pts = time.time()
        self._recent_mentions = {mid: d for mid, d in self._recent_mentions.items() if now_pts - d["ts"] < 60}

        if message.guild and not is_command:
            await db.track_activity(message.guild.id, "messages")
            if not message.author.bot:
                await self.process_xp(message)
            if not message.author.guild_permissions.administrator:
                await self.process_automod(message)

    @commands.Cog.listener()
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

    @commands.Cog.listener()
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

    @commands.Cog.listener()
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

    async def on_tree_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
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

    @commands.Cog.listener("on_message_delete")
    async def ghost_ping_detector(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        if message.mentions and (discord.utils.utcnow() - message.created_at).total_seconds() < 60:
            await db.log_ghost_ping(message.guild.id, message.channel.id, message.author.id, message.content)

    @commands.Cog.listener("on_raw_message_delete")
    async def ghost_ping_raw_fallback(self, payload: discord.RawMessageDeleteEvent):
        """Fallback for ghost pings when the message isn't in Discord's cache."""
        if not payload.guild_id:
            return
        cached_data = self._recent_mentions.pop(payload.message_id, None)
        if cached_data:
            await db.log_ghost_ping(
                cached_data["guild_id"],
                cached_data["channel_id"],
                cached_data["author_id"],
                cached_data["content"]
            )

    @commands.Cog.listener("on_guild_channel_delete")
    async def anti_nuke_monitor(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        config = await db.get_automod_config(guild.id)
        if not config.get("anti_nuke_enabled"):
            return

        deleter = None
        async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_delete):
            if entry.target.id == channel.id:
                deleter = entry.user
                break

        log.warning(f"Anti-Nuke: Channel #{channel.name} ({channel.type}) deleted by {deleter or 'unknown'}")

        # ── Auto-restore the deleted channel ──
        restored = None
        try:
            reason = f"Anti-Nuke auto-restore (deleted by {deleter})" if deleter else "Anti-Nuke auto-restore"
            # Re-create the channel with the same name, category, position, and permission overwrites
            overwrites = {
                guild.default_role: channel.overwrites.get(guild.default_role) if channel.overwrites else None,
            }
            # Replicate permission overwrites for roles/members that were in the original
            for target, ow in channel.overwrites.items():
                if target != guild.default_role:
                    overwrites[target] = ow

            restored = await guild.create_text_channel(
                name=channel.name or "deleted-channel",
                category=channel.category,
                topic=getattr(channel, "topic", None),
                position=channel.position,
                overwrites={k: v for k, v in overwrites.items() if v is not None},
                reason=reason,
            )
            log.info(f"Anti-Nuke: Restored channel #{restored.name} ({restored.id})")
        except discord.Forbidden:
            log.error("Anti-Nuke: Missing permissions to restore channel")
        except Exception as e:
            log.error(f"Anti-Nuke: Failed to restore channel: {e}")

        # ── Auto-punish the deleter ──
        if deleter and not deleter.bot and deleter.id != guild.owner_id:
            try:
                await guild.ban(
                    deleter,
                    reason=f"Anti-Nuke: Deleted channel #{channel.name}",
                    delete_message_days=0,
                )
                log.warning(f"Anti-Nuke: Banned {deleter} ({deleter.id}) for deleting #{channel.name}")
            except discord.Forbidden:
                log.error("Anti-Nuke: Missing permissions to ban the channel deleter")
            except Exception as e:
                log.error(f"Anti-Nuke: Failed to ban {deleter}: {e}")

        # ── Notify the log channel ──
        log_channel_id = config.get("log_channel")
        if log_channel_id:
            log_channel = guild.get_channel(log_channel_id)
            if log_channel and isinstance(log_channel, discord.TextChannel):
                embed = discord.Embed(
                    title="\u26a0\ufe0f Anti-Nuke Triggered",
                    color=0xE74C3C,
                    timestamp=discord.utils.utcnow(),
                )
                embed.add_field(name="Deleted Channel", value=f"#{channel.name} ({channel.type})", inline=False)
                embed.add_field(name="Deleted By", value=str(deleter) if deleter else "Unknown", inline=False)
                embed.add_field(name="Restored Channel", value=restored.mention if restored else "Failed", inline=False)
                if deleter and not deleter.bot:
                    embed.add_field(name="Action Taken", value=f"Banned {deleter}", inline=False)
                embed.set_footer(text=f"Channel ID: {channel.id}")
                with suppress(discord.HTTPException):
                    await log_channel.send(embed=embed)

    # ── XP Processing ───────────────────────────────────────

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

        if config["anti_scam"]:
            scam_patterns = [
                r'(free|nitro|steam)\s+(nitro|gift|codes)',
                r'@everyone.*nitro',
            ]
            if any(re.search(p, message.content.lower()) for p in scam_patterns):
                with suppress(discord.Forbidden, discord.NotFound):
                    await message.delete()
                return

    # ── Background Tasks ────────────────────────────────────

    @tasks.loop(seconds=60)
    async def status_task(self):
        total_users = sum(g.member_count for g in self.bot.guilds)
        statuses = CONFIG.get("bot", {}).get("status_rotation", [
            {"type": "watching", "text": "over the server"},
            {"type": "watching", "text": f"over {len(self.bot.guilds)} servers"},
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
        text = choice["text"].replace("{guilds}", str(len(self.bot.guilds))).replace("{users}", str(total_users))
        try:
            if stype == "playing":
                activity = discord.Game(name=text)
            else:
                activity = discord.Activity(
                    type=getattr(discord.ActivityType, stype),
                    name=text
                )
            await self.bot.change_presence(activity=activity)
        except:
            pass

    @status_task.before_loop
    async def before_status(self):
        await self.bot.wait_until_ready()

    @tasks.loop(seconds=30)
    async def reminder_task(self):
        try:
            reminders = await db.get_due_reminders()
            for reminder in reminders:
                try:
                    user = await self.bot.fetch_user(reminder["user_id"])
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
        await self.bot.wait_until_ready()

    @tasks.loop(minutes=2)
    async def voice_check_task(self):
        for guild_id, player in list(self.players.items()):
            if player.voice_client and player.voice_client.is_connected():
                if len(player.voice_client.channel.members) == 1:
                    if player.is_playing() or player.paused:
                        continue
                    await player.voice_client.disconnect()
                    if player.text_channel:
                        await player.text_channel.send(embed=EmbedFactory.info("Auto-Disconnect", "Left the voice channel as I was left alone."))
                    self.players.pop(guild_id, None)

    @voice_check_task.before_loop
    async def before_voice_check(self):
        await self.bot.wait_until_ready()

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
        await self.bot.wait_until_ready()

    async def _end_giveaway(self, gw):
        if not gw:
            return
        await db.end_giveaway(gw["id"])
        try:
            channel = self.bot.get_channel(gw["channel_id"])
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


# ════════════════════════════════════════════════════════════
#  SETUP
# ════════════════════════════════════════════════════════════

async def setup(bot: commands.Bot):
    await bot.add_cog(Events(bot))
