from __future__ import annotations
import asyncio, random, time, re
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timezone
from contextlib import suppress
import discord
from discord.ext import commands
from discord import app_commands
import aiohttp
from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration, make_bar, is_adminish, safe_int, raid_tracker
from core.database import db
from core.services import ai

EXCLUSIVE_COMMANDS = {
    cmd["name"]: cmd for cmd in CONFIG.get("commands", {}).get("exclusive", {}).get("commands", [])
}


class Exclusive(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="investigate", description="Deep-dive user investigation")
    async def investigate(self, ctx: commands.Context, user: discord.Member = None):
        if not is_adminish(ctx):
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
            "xp": safe_int(data["xp"] if data else 0),
            "level": safe_int(data["level"] if data else 0),
            "messages": safe_int(data["messages"] if data else 0),
            "reputation": safe_int(rep["points"] if rep else 0),
        }

        report = await ai.audit_guild({"investigation_target": audit_data}) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."

        embed = EmbedFactory.info(f"Investigation: {user.display_name}", report[:1800])
        embed.add_field(name="Quick Facts", value=f"⭐ Level: **{audit_data['level']}**\n⭐ Reputation: **{audit_data['reputation']}**\n🗨️ Messages: **{audit_data['messages']}**", inline=False)
        await ctx.send(embed=embed)

    @commands.command(name="deepinvestigate", description="Deep-dive user investigation (enhanced)")
    async def deepinvestigate(self, ctx: commands.Context, user: discord.Member = None):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()
        user = user or ctx.author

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
            "xp": safe_int(data["xp"] if data else 0),
            "level": safe_int(data["level"] if data else 0),
            "messages": safe_int(data["messages"] if data else 0),
            "reputation": safe_int(rep["points"] if rep else 0),
            "warnings": infractions_count,
        }

        prompt_data = {"deep_investigation_target": audit_data}
        report = await ai.audit_guild(prompt_data) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."

        embed = EmbedFactory.info(f"Deep Investigation: {user.display_name}", report[:1800])
        embed.add_field(name="Risk Snapshot", value=f"🟠 Warnings/Infractions: **{infractions_count}**\n⭐ Level: **{audit_data['level']}**\n⭐ Reputation: **{audit_data['reputation']}**", inline=False)
        await ctx.send(embed=embed)

    @commands.command(name="trustscore", description="AI trust assessment")
    async def trustscore(self, ctx: commands.Context, user: discord.Member = None):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()
        user = user or ctx.author

        rep = await db.get_rep(user.id, ctx.guild.id)
        data = await db.get_user_data(user.id, ctx.guild.id)

        base_points = safe_int(rep["points"] if rep else 0)
        level = safe_int(data["level"] if data else 0)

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

    @commands.command(name="serverhealth", description="Overall server health check")
    async def serverhealth(self, ctx: commands.Context):
        if not is_adminish(ctx):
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

    @commands.command(name="raidscan", description="Scan for pending raids")
    async def raidscan(self, ctx: commands.Context):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()

        guild = ctx.guild
        is_raiding, join_count = raid_tracker.is_raiding(guild.id)
        status = "RAID SUSPECTED" if is_raiding else "No active raid signal"

        embed = EmbedFactory.warning("Raid Scan", f"Signal: **{status}**\nJoins in last window: **{join_count}**")
        await ctx.send(embed=embed)

    @commands.command(name="forensics", description="Detailed message forensics")
    async def forensics(self, ctx: commands.Context, message_id: int = None):
        if not is_adminish(ctx):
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

    @commands.command(name="socialgraph", description="Visual user relationship map")
    async def socialgraph(self, ctx: commands.Context, user: discord.Member = None):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()

        user = user or ctx.author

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
            member = ctx.guild.get_member(uid) or await self.bot.fetch_user(uid)
            lines.append(f"{member.mention} — **{c}** mentions")

        embed = EmbedFactory.info("Social Graph", f"Target: {user.mention}")
        embed.add_field(name="Recent Mention Cluster", value="\n".join(lines) if lines else "No mention data found in recent history.", inline=False)
        await ctx.send(embed=embed)

    @commands.command(name="ghostpingtracker", description="Track deleted pings")
    async def ghostpingtracker(self, ctx: commands.Context, user: discord.Member = None):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()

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
            author = ctx.guild.get_member(author_id) or await self.bot.fetch_user(author_id)
            desc.append(f"{author.mention}: {str(r['content'])[:120]}")

        embed = EmbedFactory.info("Ghost Ping Tracker", "This bot version does not include an automatic deleted-message ping collector.")
        embed.add_field(name="Recent Stored Records", value="\n".join(desc) if desc else "No records found (or collector not enabled).", inline=False)
        await ctx.send(embed=embed)

    @commands.command(name="messageheatmap", description="Server-wide activity map")
    async def messageheatmap(self, ctx: commands.Context):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()

        stats = await db.get_analytics(ctx.guild.id, days=14)
        if not stats:
            return await ctx.send(embed=EmbedFactory.info("No Data", "No analytics data yet."), ephemeral=True)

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

    @commands.command(name="threatlevel", description="AI server threat assessment")
    async def threatlevel(self, ctx: commands.Context):
        if not is_adminish(ctx):
            return await ctx.send(embed=EmbedFactory.error("Permission Denied", "Admin only."), ephemeral=True)
        await ctx.defer()

        guild = ctx.guild
        danger_perms = ["administrator", "manage_guild", "manage_roles", "manage_webhooks", "ban_members"]
        risk_roles = [r.name for r in guild.roles if any(getattr(r.permissions, p, False) for p in danger_perms) and not getattr(r, "managed", False)]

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

    @commands.command(name="moderate", description="AI-moderate a message")
    @commands.has_permissions(moderate_members=True)
    async def moderate_cmd(self, ctx: commands.Context, message_id: str):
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
            "BAN": Config.COLOR_DARK_RED,
        }

        embed = EmbedFactory.base(
            f"🛡️ AI Moderation — {verdict}",
            f"**Verdict:** `{verdict}`\n"
            f"**Confidence:** `{confidence*100:.1f}%`\n"
            f"**Reason:** {reason}\n\n"
            f"**Message:** {msg.content[:500]}"
        )
        await ctx.send(embed=embed)

    @commands.command(name="summarize", description="AI summary of recent messages")
    async def summarize(self, ctx: commands.Context, limit: int = 50):
        await ctx.defer()
        messages = []
        async for msg in ctx.channel.history(limit=limit):
            if not msg.author.bot:
                messages.append(f"{msg.author.name}: {msg.content}")

        transcript = "\n".join(reversed(messages))
        summary = await ai.chat(f"Summarize the main topics of this chat history:\n\n{transcript}",
                               system="You are a chat analysis expert.")
        await ctx.send(embed=EmbedFactory.info("Channel Summary", summary))

    @commands.command(name="sentiment", description="AI Sentiment analysis of a user")
    async def sentiment(self, ctx: commands.Context, user: discord.Member = None):
        await ctx.defer()
        user = user or ctx.author
        messages = []
        async for msg in ctx.channel.history(limit=30):
            if msg.author == user:
                messages.append(msg.content)

        if not messages:
            return await ctx.send("No recent data to analyze.")

        analysis = await ai.analyze_sentiment(" ".join(messages))
        score = analysis["score"]
        meter = make_bar(int((score + 1) * 50), 100, 15)
        await ctx.send(embed=EmbedFactory.info(f"Sentiment: {user.display_name}",
                      f"**Tone:** {analysis['label']}\n**Scale:** [L] {meter} [H]\nScore: `{score}`"))

    @commands.command(name="rewrite", description="AI rewrite text in a different style")
    async def rewrite(self, ctx: commands.Context, *, text: str):
        if not ai.available:
            return await ctx.send(embed=EmbedFactory.error("AI Unavailable", "Set GROQ_API_KEY in .env."), ephemeral=True)
        await ctx.defer()
        result = await ai.rewrite_text(text)
        await ctx.send(embed=EmbedFactory.info("Rewritten Text", result[:2000]))

    @commands.command(name="roast", description="AI roast a user")
    async def roast(self, ctx: commands.Context, user: discord.Member = None):
        if not ai.available:
            return await ctx.send(embed=EmbedFactory.error("AI Unavailable", "Set GROQ_API_KEY in .env."), ephemeral=True)
        await ctx.defer()
        target = user or ctx.author
        result = await ai.chat(f"Give a funny, creative roast for {target.display_name}. Keep it under 200 characters, playful not mean.")
        await ctx.send(embed=EmbedFactory.info(f"🔥 Roast: {target.display_name}", result[:2000]))

    @commands.command(name="detectai", description="Detect if text was AI-generated")
    async def detectai(self, ctx: commands.Context, *, text: str):
        if not ai.available:
            return await ctx.send(embed=EmbedFactory.error("AI Unavailable", "Set GROQ_API_KEY in .env."), ephemeral=True)
        await ctx.defer()
        result = await ai.detect_ai_content(text)
        await ctx.send(embed=EmbedFactory.info("AI Detection Result", result[:2000]))

    @commands.command(name="ticketai", description="AI summarize a support ticket transcript")
    async def ticketai(self, ctx: commands.Context, *, transcript: str):
        if not ai.available:
            return await ctx.send(embed=EmbedFactory.error("AI Unavailable", "Set GROQ_API_KEY in .env."), ephemeral=True)
        await ctx.defer()
        result = await ai.summarize_ticket(transcript)
        await ctx.send(embed=EmbedFactory.info("Ticket Summary", result[:2000]))

    @commands.command(name="serveraudit", description="AI-powered server security & organization audit")
    @commands.has_permissions(administrator=True)
    async def serveraudit(self, ctx: commands.Context):
        await ctx.defer()
        guild = ctx.guild

        danger_perms = ["administrator", "manage_guild", "manage_roles", "manage_webhooks", "ban_members"]
        risk_roles = [r.name for r in guild.roles if any(getattr(r.permissions, p) for p in danger_perms) and not r.managed]
        inactive_channels = []
        for c in guild.text_channels[:20]:
            last_msg = [m async for m in c.history(limit=1)]
            if not last_msg or (discord.utils.utcnow() - last_msg[0].created_at).days > 30:
                inactive_channels.append(c.name)

        audit_data = {
            "member_count": guild.member_count,
            "risk_roles": risk_roles,
            "inactive_count": len(inactive_channels),
            "mod_weakness": "None" if any(r.name.lower() in ["staff", "mod"] for r in guild.roles) else "No dedicated Mod role detected",
        }

        ai_report = await ai.audit_guild(audit_data)

        sec_score = max(0, 100 - (len(risk_roles) * 5))
        org_score = max(0, 100 - (len(inactive_channels) * 10))

        embed = EmbedFactory.info("Server Security Audit", ai_report)
        embed.add_field(name="🛡️ Security Grade", value=f"{make_bar(sec_score, 100)} **{sec_score}%**", inline=False)
        embed.add_field(name="📂 Organization Grade", value=f"{make_bar(org_score, 100)} **{org_score}%**", inline=False)
        embed.add_field(name="⚠️ Critical Findings", value=f"Detected {len(risk_roles)} roles with high-risk permissions.", inline=False)
        await ctx.send(embed=embed)

    @commands.command(name="ask", description="Ask the AI a question")
    async def ask(self, ctx: commands.Context, *, question: str):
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

    @commands.command(name="chatbot", description="Enable/Disable AI chatbot for the server (Admin only)")
    @commands.has_permissions(administrator=True)
    async def chatbot(self, ctx: commands.Context, action: str):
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

    @commands.command(name="profile", description="AI Personality Profiler")
    async def profile(self, ctx: commands.Context, user: discord.Member = None):
        await ctx.defer()
        user = user or ctx.author
        user_data = await db.get_user_data(user.id, ctx.guild.id)
        rep_data = await db.get_rep(user.id, ctx.guild.id)

        if not user_data:
            return await ctx.send("User has no network presence data.")

        stats = {
            "messages": user_data["messages"],
            "level": user_data["level"],
            "rep": rep_data["points"],
        }

        personality = await ai.profile_user(user.display_name, stats)

        embed = EmbedFactory.info(f"Profile: {user.display_name}", personality)
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="Engagement Score", value=f"{user_data['level'] * 10}", inline=True)
        embed.add_field(name="Reputation", value=f"⭐ {rep_data['points']}", inline=True)
        embed.add_field(name="Social Tier", value="Premium Node" if user_data["level"] > 10 else "Standard Node", inline=True)

        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Exclusive(bot))
