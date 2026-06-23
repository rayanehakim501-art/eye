from __future__ import annotations
import re, random, time, json
from typing import Optional, Any
from datetime import datetime, timedelta
import discord
from discord.ext import commands
from discord import app_commands
from core.config import Config, log, Icons, EmbedFactory, fmt_number, is_adminish, safe_int
from core.database import db
from core.services import ai


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="warn", description="Warn a user")
    @commands.has_permissions(moderate_members=True)
    @app_commands.describe(user="The user to warn", reason="Reason for the warning")
    async def warn(self, ctx: commands.Context, user: discord.Member, *, reason: str = "No reason provided"):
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

    @commands.hybrid_command(name="warnings", description="View a user's warnings")
    @commands.has_permissions(moderate_members=True)
    @app_commands.describe(user="The user to check")
    async def warnings(self, ctx: commands.Context, user: discord.Member):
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
                name=f"#{i} \u2022 {w['created_at'][:10]}",
                value=f"**Reason:** {w['reason']}\n**Mod:** {mod_name}",
                inline=False
            )

        if len(warnings) > 10:
            embed.set_footer(text=f"+{len(warnings) - 10} more warnings")

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="clearwarnings", description="Clear all warnings for a user")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(user="The user")
    async def clearwarnings(self, ctx: commands.Context, user: discord.Member):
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

    @commands.hybrid_command(name="kick", description="Kick a user")
    @commands.has_permissions(kick_members=True)
    @app_commands.describe(user="The user to kick", reason="Reason for kick")
    async def kick(self, ctx: commands.Context, user: discord.Member, *, reason: str = "No reason provided"):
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

    @commands.hybrid_command(name="ban", description="Ban a user")
    @commands.has_permissions(ban_members=True)
    @app_commands.describe(user="The user to ban", reason="Reason for ban", delete_days="Delete their recent messages (0-7)")
    async def ban(self, ctx: commands.Context, user: discord.Member, delete_days: int = 0, *, reason: str = "No reason provided"):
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

    @commands.hybrid_command(name="unban", description="Unban a user by ID")
    @commands.has_permissions(ban_members=True)
    @app_commands.describe(user_id="The user's ID")
    async def unban(self, ctx: commands.Context, user_id: str):
        try:
            user = await self.bot.fetch_user(int(user_id))
            await ctx.guild.unban(user, reason=f"By: {ctx.author}")
            embed = EmbedFactory.success("User Unbanned", f"**{user}** has been unbanned.")
            await ctx.send(embed=embed)
        except (ValueError, discord.NotFound):
            await ctx.send(
                embed=EmbedFactory.error("Not Found", "User not found or not banned."),
                ephemeral=True
            )

    @commands.hybrid_command(name="softban", description="Ban and immediately unban a user to clear messages")
    @commands.has_permissions(kick_members=True)
    @app_commands.describe(user="The user to softban", reason="Reason for softban")
    async def softban(self, ctx: commands.Context, user: discord.Member, *, reason: str = "No reason provided"):
        if user.top_role >= ctx.author.top_role:
            return await ctx.send(
                embed=EmbedFactory.error("Cannot Softban", "You cannot softban someone with a higher role."),
                ephemeral=True
            )

        try:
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

    @commands.hybrid_command(name="mute", description="Timeout a user")
    @commands.has_permissions(moderate_members=True)
    @app_commands.describe(user="The user", duration="Duration in minutes", reason="Reason")
    async def mute(self, ctx: commands.Context, user: discord.Member, duration: int, *, reason: str = "No reason"):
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

    @commands.hybrid_command(name="unmute", description="Remove timeout from a user")
    @commands.has_permissions(moderate_members=True)
    async def unmute(self, ctx: commands.Context, user: discord.Member):
        try:
            await user.timeout(None)
        except discord.Forbidden:
            return await ctx.send(
                embed=EmbedFactory.error("Cannot Unmute", "I don't have permission."),
                ephemeral=True
            )

        await ctx.send(embed=EmbedFactory.success("User Unmuted", f"{user.mention} can now speak again."))

    @commands.hybrid_command(name="purge", description="Delete multiple messages")
    @commands.has_permissions(manage_messages=True)
    @app_commands.describe(amount="Number of messages (1-100)")
    async def purge(self, ctx: commands.Context, amount: int):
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

    @commands.hybrid_command(name="nuke", description="Clone and delete a channel")
    @commands.has_permissions(administrator=True)
    async def nuke(self, ctx: commands.Context):
        channel = ctx.channel
        new_channel = await channel.clone(reason="Nuke command")
        await new_channel.edit(position=channel.position)
        await channel.delete(reason="Nuke command")
        await new_channel.send(f"\u2622 **Channel Nuked** by {ctx.author.mention}", delete_after=10)

    @commands.command(name="slowmode", description="Set channel slowmode")
    @commands.has_permissions(manage_channels=True)
    async def slowmode(self, ctx: commands.Context, seconds: int):
        await ctx.channel.edit(slowmode_delay=seconds)
        await ctx.send(embed=EmbedFactory.success("Slowmode Set", f"Channel slowmode is now **{seconds}s**."))

    @commands.hybrid_command(name="lock", description="Lock a channel")
    @commands.has_permissions(manage_channels=True)
    async def lock(self, ctx: commands.Context, channel: discord.TextChannel = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send(embed=EmbedFactory.success("Channel Locked", f"{channel.mention} has been locked."))

    @commands.hybrid_command(name="unlock", description="Unlock a channel")
    @commands.has_permissions(manage_channels=True)
    async def unlock(self, ctx: commands.Context, channel: discord.TextChannel = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send(embed=EmbedFactory.success("Channel Unlocked", f"{channel.mention} has been unlocked."))

    @commands.hybrid_command(name="lockdown", description="Lock down the entire server (Admin only)")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(confirm="Type 'confirm' to proceed")
    async def lockdown(self, ctx: commands.Context, confirm: str):
        if confirm.lower() != "confirm":
            return await ctx.send(embed=EmbedFactory.warning("Confirmation Required", "Please type 'confirm' to proceed with this action."), ephemeral=True)

        await ctx.defer()

        everyone_role = ctx.guild.default_role
        overwrites = everyone_role.permissions

        if not overwrites.send_messages:
            return await ctx.send(embed=EmbedFactory.info("Server Already Locked", "The server is already in lockdown mode."), ephemeral=True)

        try:
            await everyone_role.edit(send_messages=False, reason=f"Server lockdown by {ctx.author}")
            embed = EmbedFactory.error("Server Lockdown Initiated", "All channels have been locked. Only staff can send messages.")
            await ctx.send(embed=embed)
        except discord.Forbidden:
            await ctx.send(embed=EmbedFactory.error("Permission Denied", "I do not have permission to manage roles."), ephemeral=True)

    @commands.hybrid_command(name="unlockdown", description="Unlock the entire server (Admin only)")
    @commands.has_permissions(administrator=True)
    async def unlockdown(self, ctx: commands.Context):
        await ctx.defer()

        everyone_role = ctx.guild.default_role
        overwrites = everyone_role.permissions

        if overwrites.send_messages:
            return await ctx.send(embed=EmbedFactory.info("Server Already Unlocked", "The server is not in lockdown mode."), ephemeral=True)

        try:
            await everyone_role.edit(send_messages=True, reason=f"Server unlockdown by {ctx.author}")
            embed = EmbedFactory.success("Server Lockdown Lifted", "All channels have been unlocked. Members can now send messages.")
            await ctx.send(embed=embed)
        except discord.Forbidden:
            await ctx.send(embed=EmbedFactory.error("Permission Denied", "I do not have permission to manage roles."), ephemeral=True)

    @commands.hybrid_command(name="jail", description="Jail a user (removes all roles)")
    @commands.has_permissions(administrator=True)
    async def jail(self, ctx: commands.Context, user: discord.Member, *, reason: str = "No reason"):
        jail_role = discord.utils.get(ctx.guild.roles, name="Jailed")
        if not jail_role:
            jail_role = await ctx.guild.create_role(name="Jailed", color=0x34495e, reason="Auto-created for Jail system")
            for channel in ctx.guild.channels:
                await channel.set_permissions(jail_role, send_messages=False, speak=False)

        role_ids = [r.id for r in user.roles if r != ctx.guild.default_role]
        await db.execute(
            "INSERT INTO infractions (guild_id, user_id, type, reason, duration) VALUES (?, ?, ?, ?, ?)",
            (ctx.guild.id, user.id, "jail", json.dumps(role_ids), 0)
        )

        await user.edit(roles=[jail_role], reason=f"Jail: {reason}")
        await ctx.send(embed=EmbedFactory.error("User Jailed", f"{user.mention} has been moved to isolation."))

    @commands.hybrid_command(name="unjail", description="Release a user from jail and restore roles")
    @commands.has_permissions(administrator=True)
    async def unjail(self, ctx: commands.Context, user: discord.Member):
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

    @commands.hybrid_command(name="dmtunnel", description="Start a DM tunnel chatting system with a user")
    @commands.has_permissions(manage_messages=True)
    @app_commands.describe(user="The user to tunnel with")
    async def dmtunnel(self, ctx: commands.Context, user: discord.User):
        if user.bot:
            return await ctx.send(f"{Icons.ERROR} Cannot tunnel with bots.")

        self.bot.dm_tunnels[ctx.channel.id] = user.id
        self.bot.user_to_channel[user.id] = ctx.channel.id

        await ctx.send(embed=EmbedFactory.success("DM Tunnel Started", f"Now tunneling with **{user}** ({user.id}).\nAll messages sent in this channel will be forwarded to them unless they start with `{Config.PREFIX}`."))

    @commands.hybrid_command(name="closetunnel", description="Close the active DM tunnel in this channel")
    @commands.has_permissions(manage_messages=True)
    async def closetunnel(self, ctx: commands.Context):
        user_id = self.bot.dm_tunnels.pop(ctx.channel.id, None)
        if user_id:
            self.bot.user_to_channel.pop(user_id, None)
            await ctx.send(embed=EmbedFactory.info("Tunnel Closed", "The DM tunnel has been terminated."))
        else:
            await ctx.send(f"{Icons.ERROR} No active tunnel in this channel.", ephemeral=True)

    @commands.command(name="membercount", description="Show member statistics")
    async def membercount(self, ctx: commands.Context):
        guild = ctx.guild
        total = guild.member_count
        bots = sum(1 for m in guild.members if m.bot)
        humans = total - bots

        embed = EmbedFactory.info(f"Members in {guild.name}", "")
        embed.add_field(name="Total", value=fmt_number(total))
        embed.add_field(name="Humans", value=fmt_number(humans))
        embed.add_field(name="Bots", value=fmt_number(bots))
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="history", description="View user moderation history")
    @commands.has_permissions(moderate_members=True)
    async def history(self, ctx: commands.Context, user: discord.Member):
        infractions_data = await db.get_infractions(ctx.guild.id, user.id)

        if not infractions_data:
            return await ctx.send(embed=EmbedFactory.info("No History", f"{user.mention} has no recorded moderation history."), ephemeral=True)

        description = []
        for i, infraction in enumerate(infractions_data[:10], 1):
            moderator = ctx.guild.get_member(infraction["moderator_id"]) if infraction.get("moderator_id") else "Unknown"
            reason_text = infraction["reason"] if infraction["reason"] else "No reason"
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

    @commands.hybrid_command(name="massrole", description="Add a role to all members (Admin only)")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(role="The role to add", confirm="Type 'confirm' to proceed")
    async def massrole(self, ctx: commands.Context, role: discord.Role, confirm: str):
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

    @commands.hybrid_command(name="massnick", description="Change/reset nicknames for all members (Admin only)")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(new_nick_format="New nickname format (use {name} for original name, leave empty to reset)", confirm="Type 'confirm' to proceed")
    async def massnick(self, ctx: commands.Context, new_nick_format: Optional[str] = None, confirm: str = None):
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

    @commands.hybrid_command(name="antinuke", description="Configure anti-nuke settings (Admin only)")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(action="Enable or disable anti-nuke protection")
    async def antinuke(self, ctx: commands.Context, action: str):
        if action not in ("enable", "disable"):
            return await ctx.send(embed=EmbedFactory.error("Invalid Action", "Action must be 'enable' or 'disable'."), ephemeral=True)

        await ctx.defer()

        new_state = (action == "enable")
        await db.update_automod_setting(ctx.guild.id, "anti_nuke_enabled", new_state)

        state = "enabled" if new_state else "disabled"
        embed = EmbedFactory.success(
            "Anti-Nuke Configuration",
            f"Anti-nuke protection is now **{state}**."
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="automod", description="Configure automod settings")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(action="Enable or disable")
    async def automod(self, ctx: commands.Context, action: str):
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

    @commands.command(name="giveaway", description="Manage giveaways")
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
        self,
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
                "React with \U0001f389 to enter!"
            )
            msg = await ctx.channel.send(embed=embed)
            await msg.add_reaction("\U0001f389")
            await db.add_giveaway(
                ctx.guild.id, ctx.channel.id, msg.id,
                ctx.author.id, prize, winners, ends_at
            )
            await ctx.send("\u2705 Giveaway started!")

        elif action in ("end", "reroll"):
            if not message_id:
                return await ctx.send("Provide a `message_id`.", ephemeral=True)

            await ctx.defer(ephemeral=True)
            try:
                msg = await ctx.channel.fetch_message(int(message_id))
                reaction = discord.utils.get(msg.reactions, emoji="\U0001f389")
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
                        await self.bot._end_giveaway(gw)
                        await ctx.send("\u2705 Giveaway ended!")
                    else:
                        winner = random.choice(users)
                        await ctx.send(f"\U0001f389 Winner: {winner.mention}")
                else:
                    win_count = min(winners, len(users))
                    picked = random.sample(users, win_count)
                    await ctx.send(
                        f"\U0001f389 Reroll Winners: {', '.join(w.mention for w in picked)}"
                    )
            except discord.NotFound:
                await ctx.send("Message not found.")


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
