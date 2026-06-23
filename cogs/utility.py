from __future__ import annotations
import asyncio, random, time, re, urllib.parse
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta, timezone
from contextlib import suppress
import discord
from discord.ext import commands
import aiohttp
from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration, make_bar
from core.database import db
from core.services import ai, cooldowns, cooldown


class HelpCategorySelect(discord.ui.Select):
    def __init__(self):
        COMMANDS_DATA = CONFIG.get("commands", {})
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
        COMMANDS_DATA = CONFIG.get("commands", {})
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
        COMMANDS_DATA = CONFIG.get("commands", {})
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


class Utility(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="ping", description="Check bot latency")
    async def ping(self, ctx: commands.Context):
        latency = round(self.bot.latency * 1000)
        await ctx.send(embed=EmbedFactory.base(
            "Connection Latency",
            f"Response time: **{latency}ms**",
            Config.COLOR_INFO
        ))

    @commands.hybrid_command(name="help", description="Open the interactive help center")
    async def help_cmd(self, ctx: commands.Context):
        view = HelpView(ctx.author.id)
        await ctx.send(embed=view.build_home_embed(), view=view)

    @commands.hybrid_command(name="userinfo", description="Get information about a user")
    async def userinfo(self, ctx: commands.Context, user: discord.Member = None):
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

    @commands.hybrid_command(name="serverinfo", description="Get information about this server")
    async def serverinfo(self, ctx: commands.Context):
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

    @commands.hybrid_command(name="avatar", description="Get a user's avatar")
    async def avatar(self, ctx: commands.Context, user: discord.Member = None):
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

    @commands.hybrid_command(name="banner", description="Get a user's banner")
    async def banner(self, ctx: commands.Context, user: discord.Member = None):
        user = user or ctx.author
        user = await self.bot.fetch_user(user.id)

        if not user.banner:
            return await ctx.send(f"{user.display_name} has no banner.", ephemeral=True)

        embed = EmbedFactory.info(f"{user.display_name}'s Banner", "")
        embed.set_image(url=user.banner.url)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="serverassets", description="Get server icon/banner")
    async def serverassets(self, ctx: commands.Context):
        guild = ctx.guild
        embed = EmbedFactory.info(f"{guild.name} Assets", "Links to current assets:")

        if guild.icon:
            embed.add_field(name="Icon", value=f"Download", inline=True)
        if guild.banner:
            embed.add_field(name="Banner", value=f"Download", inline=True)
        if guild.splash:
            embed.add_field(name="Splash", value=f"Download", inline=True)

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="serverstats", description="Premium analytics dashboard")
    async def serverstats(self, ctx: commands.Context):
        await ctx.defer()
        stats = await db.get_analytics(ctx.guild.id)

        total_msgs = sum(s["messages"] for s in stats)
        avg_msgs = total_msgs // len(stats) if stats else 0

        embed = EmbedFactory.info(f"Server Overview: {ctx.guild.name}", "")
        embed.add_field(name="👥 Population", value=f"Total: **{ctx.guild.member_count}**\nActive: **{len([m for m in ctx.guild.members if m.status != discord.Status.offline])}**", inline=True)
        embed.add_field(name="✍️ Engagement", value=f"Today: **{stats[0]['messages'] if stats else 0}** msgs\nWeekly: **{total_msgs}** msgs", inline=True)
        embed.add_field(name="🤖 Intelligence", value=f"AI Calls: **{sum(s['ai_calls'] for s in stats)}**", inline=True)

        top_channels = sorted(ctx.guild.text_channels, key=lambda c: c.position)[:3]
        embed.add_field(name="🔥 Top Channels", value="\n".join([f"#{c.name}" for c in top_channels]), inline=False)

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="remind", description="Set a reminder")
    async def remind(self, ctx: commands.Context, duration: str, *, message: str):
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

    @commands.hybrid_command(name="poll", description="Create a poll")
    async def poll(self, ctx: commands.Context, question: str, options: str):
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

        if ctx.interaction:
            message = await ctx.interaction.original_response()
        else:
            message = msg

        for i in range(len(opts)):
            await message.add_reaction(reactions[i])

    @commands.hybrid_command(name="rep", description="Give reputation points to a user")
    async def rep(self, ctx: commands.Context, user: discord.Member):
        if user == ctx.author: return await ctx.send("Self-rep is not allowed.")
        if user.bot: return await ctx.send("Bots do not have reputations.")

        cd = cooldowns.is_on_cooldown(ctx.author.id, "rep_give", 3600)
        if cd: return await ctx.send(f"Wait **{int(cd)}s** before repping again.")

        new_total = await db.adjust_rep(user.id, ctx.guild.id, 1)
        await ctx.send(embed=EmbedFactory.success("Reputation Increased", f"{user.mention} now has **{new_total}** reputation points!"))

    @commands.hybrid_command(name="weather", description="Get current weather for a city")
    async def weather(self, ctx: commands.Context, *, city: str):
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

    @commands.hybrid_command(name="time", description="Get the current time for a specified city")
    async def time_cmd(self, ctx: commands.Context, *, city: str):
        await ctx.defer()
        try:
            if city.lower() == "london":
                tz = timezone(timedelta(hours=1))
            elif city.lower() == "tokyo":
                tz = timezone(timedelta(hours=9))
            elif city.lower() == "new york":
                tz = timezone(timedelta(hours=-4))
            else:
                tz = timezone(timedelta(hours=0))

            current_time = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S %Z%z")
            await ctx.send(embed=EmbedFactory.info(f"Current Time in {city.title()}", f"**{current_time}**"))
        except Exception as e:
            await ctx.send(embed=EmbedFactory.error("Error", f"Could not get time for {city}. Error: {e}"))

    @commands.hybrid_command(name="translate", description="Translate text to another language")
    async def translate(self, ctx: commands.Context, *, text: str, to_lang: str = "en", from_lang: str = "auto"):
        if not Config.TRANSLATE_API_KEY:
            return await ctx.send(embed=EmbedFactory.error("API Key Missing", "Translation API key not set in .env"), ephemeral=True)

        await ctx.defer()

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

    @commands.hybrid_command(name="define", description="Get the definition of a word")
    async def define(self, ctx: commands.Context, *, word: str):
        await ctx.defer()

        encoded_word = urllib.parse.quote(word)
        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{encoded_word}"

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
                        for i, definition in enumerate(definitions[:3]):
                            desc_text = definition.get('definition', '')
                            # Truncate per-definition to avoid hitting Discord limits
                            if len(desc_text) > 900:
                                desc_text = desc_text[:897] + "..."
                            description += f"{i+1}. {desc_text}\n"
                        description += "\n"

                # Truncate overall description to Discord's 4096 char limit
                if len(description) > 4090:
                    description = description[:4087] + "..."

                embed = EmbedFactory.info(f"📖 Definition: {title}", description.strip())
                await ctx.send(embed=embed)

    @commands.hybrid_command(name="serverinsights", description="AI-powered server insights")
    async def serverinsights(self, ctx: commands.Context):
        await ctx.defer()
        guild = ctx.guild
        stats = await db.get_analytics(guild.id)

        total_msgs = sum(s["messages"] for s in stats) if stats else 0
        total_ai = sum(s["ai_calls"] for s in stats) if stats else 0

        info = {
            "server": guild.name,
            "members": guild.member_count,
            "channels": len(guild.channels),
            "roles": len(guild.roles),
            "total_messages": total_msgs,
            "ai_calls": total_ai,
            "bots": sum(1 for m in guild.members if m.bot),
            "humans": sum(1 for m in guild.members if not m.bot),
        }

        report = await ai.analyze_server(info) if ai.available else "AI unavailable. Set GROQ_API_KEY in .env."
        embed = EmbedFactory.info(f"Server Insights: {guild.name}", report[:1800])
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Utility(bot))
