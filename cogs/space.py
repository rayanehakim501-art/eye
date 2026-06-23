from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
import discord
from discord.ext import commands
import aiohttp
from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration, make_bar
from core.database import db
from core.services import ai


class NASACommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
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


async def setup(bot: commands.Bot):
    await bot.add_cog(NASACommands(bot))
