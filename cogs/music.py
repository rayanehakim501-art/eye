from __future__ import annotations

import asyncio
import json
import random
import re
import textwrap
import time
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field

import discord
import aiohttp
import yt_dlp
from discord import app_commands
from discord.ext import commands

from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_duration, make_bar
from core.database import db
from core.services import spotify, cooldowns, cooldown


try:
    import nacl  # type: ignore
    HAS_PYNACL = True
except Exception:
    HAS_PYNACL = False


# ── Data ──────────────────────────────────────────────────────────────────────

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


# ── Constants ─────────────────────────────────────────────────────────────────

FFMPEG_EFFECTS = CONFIG.get("ffmpeg_effects", {
    "bassboost": "equalizer=f=40:width_type=h:width=50:g=10",
    "nightcore": "asetrate=44100*1.25,atempo=1.06",
    "karaoke": "stereotools=mlev=0.03"
})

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


# ── Music Player ──────────────────────────────────────────────────────────────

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


# ── UI Controls ───────────────────────────────────────────────────────────────

class MusicControls(discord.ui.View):
    def __init__(self, bot, guild_id: int):
        super().__init__(timeout=None)
        self.bot = bot
        self.guild_id = guild_id

    def _get_player(self):
        return self.bot.players.get(self.guild_id)

    async def _update_panel(self, interaction: discord.Interaction):
        player = self._get_player()
        if player and player.current:
            try:
                embed = build_now_playing_embed(player)
                await interaction.message.edit(embed=embed, view=self)
            except Exception:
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
        count = len(player.queue)
        player.queue.clear()
        await interaction.response.send_message(f"🗑️ Cleared {count} songs", ephemeral=True)


# ── Now Playing Embed ─────────────────────────────────────────────────────────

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
        embed.add_field(name="📜 Up Next", value=next_songs, inline=False)

    return embed


# ── Paginator (for lyrics) ────────────────────────────────────────────────────

class PaginatorView(discord.ui.View):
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


# ═══════════════════════════════════════════════════════════════════════════════
#  COG
# ═══════════════════════════════════════════════════════════════════════════════

class Music(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.players: Dict[int, MusicPlayer] = {}

    # ── Helpers ──────────────────────────────────────────────────────────────

    async def search_youtube(self, query: str, requester_id: int) -> Optional[Song]:
        loop = asyncio.get_event_loop()

        def _search():
            processed_query = query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"
            with yt_dlp.YoutubeDL(ydl_options) as ydl:
                try:
                    info = ydl.extract_info(processed_query, download=False, process=True)
                    if not info:
                        return None
                    if 'entries' in info:
                        if not info['entries']:
                            return None
                        info = info['entries'][0]
                    return Song(
                        title=info.get('title', 'Unknown'),
                        url=info.get('url'),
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

    async def play_next(self, player: MusicPlayer):
        if player.queue and player.queue[0].url is None:
            song_placeholder = player.queue[0]
            resolved_song = await self.search_youtube(song_placeholder.query, song_placeholder.requester)
            if resolved_song:
                player.queue[0] = resolved_song
            else:
                player.queue.pop(0)
                return await self.play_next(player)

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
                self.bot.loop.create_task(self.on_song_end(player))

            player.voice_client.play(source, after=handle_next)
        except Exception as e:
            log.error(f"Play error: {e}")
            await player.text_channel.send(embed=EmbedFactory.error("Playback Error", f"Could not play **{song.title}**. Skipping..."))
            await self.play_next(player)

    async def on_song_end(self, player: MusicPlayer):
        await asyncio.sleep(0.5)
        await self.play_next(player)

        if player.text_channel and player.current:
            try:
                embed = build_now_playing_embed(player)
                if player.player_message and player.player_message.channel == player.text_channel:
                    await player.player_message.edit(embed=embed, view=MusicControls(self.bot, player.guild_id))
            except Exception:
                pass

    # ── Search ───────────────────────────────────────────────────────────────

    @commands.hybrid_command(name="search", description="Search for a song on YouTube")
    @app_commands.describe(query="The song to search for")
    async def search_cmd(self, ctx: commands.Context, *, query: str):
        await ctx.defer()
        loop = asyncio.get_event_loop()

        def _search_yt():
            with yt_dlp.YoutubeDL(ydl_options) as ydl:
                try:
                    info = ydl.extract_info(f"ytsearch5:{query}", download=False, process=False)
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
                            if len(results) >= 5:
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
        setattr(self.bot, f"last_search_results_{ctx.author.id}", results)

    # ── Play / Spotify ──────────────────────────────────────────────────────

    @commands.hybrid_command(name="play", description="Play a song from YouTube or a search query")
    @app_commands.describe(query="Song name or URL (YouTube or Spotify)")
    async def play(self, ctx: commands.Context, *, query: str):
        if not ctx.author.voice:
            return await ctx.send(
                embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"),
                ephemeral=True
            )

        await ctx.defer()

        player = self.players.get(ctx.guild.id)
        if not player:
            player = MusicPlayer(ctx.guild.id)
            self.players[ctx.guild.id] = player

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

        if query.isdigit():
            search_results = getattr(self.bot, f"last_search_results_{ctx.author.id}", None)
            if search_results and 1 <= int(query) <= len(search_results):
                query = search_results[int(query) - 1]['url']
            else:
                return await ctx.send(embed=EmbedFactory.error("Invalid Selection", "Please use `/search` first or provide a direct URL/song name."), ephemeral=True)

        song = await self.search_youtube(query, ctx.author.id)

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
            await self.play_next(player)
            embed = build_now_playing_embed(player)
            msg = await ctx.send(embed=embed, view=MusicControls(self.bot, ctx.guild.id))
            player.player_message = msg

    @commands.hybrid_command(name="spotify", description="Play music from Spotify (tracks or playlists)")
    @app_commands.describe(url="Spotify track or playlist URL")
    async def spotify_cmd(self, ctx: commands.Context, url: str):
        if not ctx.author.voice:
            return await ctx.send(
                embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"),
                ephemeral=True
            )

        await ctx.defer()

        player = self.players.get(ctx.guild.id)
        if not player:
            player = MusicPlayer(ctx.guild.id)
            self.players[ctx.guild.id] = player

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

        track_match = re.search(r'track[/:]([a-zA-Z0-9]{22})', url)
        if track_match:
            track_info = await spotify.get_track_info(track_match.group(1))
            if track_info:
                song = await self.search_youtube(track_info["query"], ctx.author.id)
                if song:
                    player.add_song(song)
                    if not player.is_playing():
                        await self.play_next(player)
                        return await ctx.send(embed=build_now_playing_embed(player))
                    return await ctx.send(embed=EmbedFactory.music("Added to Queue", f"**{song.title}**"))
            return await ctx.send(embed=EmbedFactory.error("Not Found", "Could not find that Spotify track on YouTube."))

        playlist_match = re.search(r'playlist[/:]([a-zA-Z0-9]{22})', url)
        if playlist_match:
            tracks = await spotify.get_playlist_tracks(playlist_match.group(1))
            if not tracks:
                return await ctx.send(embed=EmbedFactory.error("No Tracks", "Could not load playlist. Is it public?"))

            for track in tracks:
                player.add_song(Song(
                    title=track["title"], url=None, webpage="", duration=0,
                    thumbnail=None, uploader="Spotify", requester=ctx.author.id, query=track["query"]
                ))
            if not player.is_playing():
                await self.play_next(player)
            return await ctx.send(embed=EmbedFactory.success("Playlist Loaded", f"Added **{len(tracks)}** tracks from Spotify."))

        return await ctx.send(embed=EmbedFactory.error("Invalid Spotify URL", "Please provide a valid Spotify track or playlist URL."))

    @commands.hybrid_command(name="playnext", description="Play a song next in the queue")
    async def playnext(self, ctx: commands.Context, *, query: str):
        if not ctx.author.voice:
            return await ctx.send(embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"), ephemeral=True)

        await ctx.defer()
        player = self.players.get(ctx.guild.id)
        if not player:
            player = MusicPlayer(ctx.guild.id)
            self.players[ctx.guild.id] = player

        if not player.voice_client:
            if not HAS_PYNACL:
                return await ctx.send(embed=EmbedFactory.error("Voice Unavailable", "PyNaCl is not installed. Install with `pip install PyNaCl` to enable voice features."), ephemeral=True)
            player.voice_client = await ctx.author.voice.channel.connect()

        song = await self.search_youtube(query, ctx.author.id)
        if not song:
            return await ctx.send(embed=EmbedFactory.error("Not Found", f"Could not find: **{query}**"))

        player.queue.insert(0, song)
        await ctx.send(embed=EmbedFactory.music("Play Next", f"**{song.title}** will play after the current song."))

    # ── Playback Control ────────────────────────────────────────────────────

    @commands.hybrid_command(name="skip", description="Skip the current song")
    async def skip(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.voice_client or not player.voice_client.is_playing():
            return await ctx.send(
                embed=EmbedFactory.error("Nothing Playing", "There's no song to skip."),
                ephemeral=True
            )
        player.voice_client.stop()
        await ctx.send(embed=EmbedFactory.success("Skipped", "⏭️ Skipped to the next song."))

    @commands.hybrid_command(name="stop", description="Stop the music and leave")
    async def stop(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.voice_client:
            return await ctx.send(
                embed=EmbedFactory.error("Not Playing", "I'm not playing anything."),
                ephemeral=True
            )
        player.queue.clear()
        player.current = None
        await player.voice_client.disconnect()
        self.players.pop(ctx.guild.id, None)
        await ctx.send(embed=EmbedFactory.success("Stopped", "⏹️ Music stopped and disconnected."))

    @commands.hybrid_command(name="pause", description="Pause the current song")
    async def pause(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.voice_client or not player.voice_client.is_playing():
            return await ctx.send(embed=EmbedFactory.error("Not Playing", "No music is currently playing."), ephemeral=True)
        player.voice_client.pause()
        player.paused = True
        await ctx.send(embed=EmbedFactory.success("Paused", "Music paused."))

    @commands.hybrid_command(name="resume", description="Resume the current song")
    async def resume(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.voice_client or player.voice_client.is_playing():
            return await ctx.send(embed=EmbedFactory.error("Not Paused", "Music is not paused."), ephemeral=True)
        player.voice_client.resume()
        player.paused = False
        await ctx.send(embed=EmbedFactory.success("Resumed", "Music resumed."))

    # ── Queue Management ────────────────────────────────────────────────────

    @commands.hybrid_command(name="queue", description="View the music queue")
    async def queue_cmd(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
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

    @commands.hybrid_command(name="nowplaying", description="Show the currently playing song")
    async def nowplaying(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.current:
            return await ctx.send(
                embed=EmbedFactory.info("Nothing Playing", "Use `/play` to start music!"),
                ephemeral=True
            )
        embed = build_now_playing_embed(player)
        await ctx.send(embed=embed, view=MusicControls(self.bot, ctx.guild.id))

    @commands.hybrid_command(name="musichistory", description="View recently played songs")
    async def musichistory(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.history:
            return await ctx.send(embed=EmbedFactory.info("No History", "No songs have been played yet."), ephemeral=True)
        items = []
        for i, song in enumerate(player.history, 1):
            items.append(f"`{i}.` **{song.title}**")
        embed = EmbedFactory.music("Music History (Last 10)", "\n".join(items))
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="remove", description="Remove a song from the queue by its number")
    @app_commands.describe(index="The number of the song in the queue")
    async def remove(self, ctx: commands.Context, index: int):
        player = self.players.get(ctx.guild.id)
        if not player or not player.queue:
            return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is empty!"), ephemeral=True)
        if index < 1 or index > len(player.queue):
            return await ctx.send(embed=EmbedFactory.error("Invalid Index", "Please provide a valid song number."), ephemeral=True)
        removed_song = player.queue.pop(index - 1)
        await ctx.send(embed=EmbedFactory.success("Removed Song", f"Removed **{removed_song.title}** from the queue."))

    @commands.hybrid_command(name="jump", description="Jump to a specific song in the queue")
    @app_commands.describe(index="The number of the song in the queue")
    async def jump(self, ctx: commands.Context, index: int):
        player = self.players.get(ctx.guild.id)
        if not player or not player.queue:
            return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is empty!"), ephemeral=True)
        if index < 1 or index > len(player.queue):
            return await ctx.send(embed=EmbedFactory.error("Invalid Index", "Please provide a valid song number."), ephemeral=True)
        if index == 1:
            return await ctx.send(embed=EmbedFactory.info("Already Playing", "That song is already next in queue!"), ephemeral=True)
        songs_to_move = player.queue[:index - 1]
        player.queue = player.queue[index - 1:] + songs_to_move
        if player.voice_client and player.voice_client.is_playing():
            player.voice_client.stop()
        await ctx.send(embed=EmbedFactory.success("Jumped to Song", f"Jumping to **{player.queue[0].title}**."))

    @commands.hybrid_command(name="clearqueue", description="Clear all songs from the queue")
    async def clearqueue(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player or not player.queue:
            return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is already empty!"), ephemeral=True)
        count = len(player.queue)
        player.queue.clear()
        await ctx.send(embed=EmbedFactory.success("Queue Cleared", f"Cleared **{count}** songs from the queue."))

    # ── Playback Settings ──────────────────────────────────────────────────

    @commands.hybrid_command(name="volume", description="Set the volume (0-200)")
    @app_commands.describe(level="Volume level (0-200)")
    async def volume(self, ctx: commands.Context, level: int):
        if level < 0 or level > 200:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Volume", "Volume must be 0-200"),
                ephemeral=True
            )
        player = self.players.get(ctx.guild.id)
        if not player:
            return await ctx.send(
                embed=EmbedFactory.error("Not Playing", "No music is playing."),
                ephemeral=True
            )
        player.volume = level / 100
        if player.voice_client and player.voice_client.source:
            player.voice_client.source.volume = player.volume
        await ctx.send(embed=EmbedFactory.success("Volume Changed", f"Set to **{level}%**"))

    @commands.hybrid_command(name="loop", description="Toggle loop mode")
    async def loop(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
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

    @commands.hybrid_command(name="shuffle", description="Toggle shuffle mode")
    async def shuffle_cmd(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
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

    # ── Seeking ─────────────────────────────────────────────────────────────

    @commands.hybrid_command(name="seek", description="Seek to a specific time (e.g. 1:30)")
    async def seek(self, ctx: commands.Context, timestamp: str):
        player = self.players.get(ctx.guild.id)
        if not player or not player.current:
            return

        try:
            parts = list(map(int, timestamp.split(':')))
            seconds = parts[-1] + (parts[-2] * 60 if len(parts) > 1 else 0) + (parts[-3] * 3600 if len(parts) > 2 else 0)
        except Exception:
            return await ctx.send("Invalid format. Use MM:SS")

        if seconds > player.current.duration:
            return await ctx.send("Timestamp exceeds song duration.")

        options = player.get_ffmpeg_args()
        options['before_options'] += f' -ss {seconds}'

        player.voice_client.stop()
        source = discord.PCMVolumeTransformer(
            discord.FFmpegPCMAudio(player.current.url, **options),
            volume=player.volume
        )
        player.voice_client.play(source, after=lambda e: self.bot.loop.create_task(self.on_song_end(player)))
        await ctx.send(f"⏩ Seeked to `{timestamp}`")

    # ── Filters ──────────────────────────────────────────────────────────────

    @commands.hybrid_command(name="bassboost", description="Toggle bass boost filter")
    async def bassboost(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player:
            return
        effect = FFMPEG_EFFECTS["bassboost"]
        if effect in player.filters:
            player.filters.remove(effect)
            await ctx.send("🔊 Bass boost disabled.")
        else:
            player.filters.append(effect)
            await ctx.send("🔥 Bass boost enabled.")
        if player.voice_client and player.current:
            player.voice_client.stop()

    @commands.hybrid_command(name="nightcore", description="Toggle nightcore effect")
    async def nightcore(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player:
            return
        effect = FFMPEG_EFFECTS["nightcore"]
        if effect in player.filters:
            player.filters.remove(effect)
            await ctx.send("💨 Nightcore disabled.")
        else:
            player.filters.append(effect)
            await ctx.send("⚡ Nightcore enabled.")
        if player.voice_client and player.current:
            player.voice_client.stop()

    @commands.hybrid_command(name="karaoke", description="Toggle karaoke effect")
    async def karaoke(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player:
            return
        effect = FFMPEG_EFFECTS["karaoke"]
        if effect in player.filters:
            player.filters.remove(effect)
            await ctx.send("🎤 Karaoke disabled.")
        else:
            player.filters.append(effect)
            await ctx.send("🎤 Karaoke enabled.")
        if player.voice_client and player.current:
            player.voice_client.stop()

    # ── Autoplay ─────────────────────────────────────────────────────────────

    @commands.hybrid_command(name="autoplay", description="Toggle related song autoplay")
    async def autoplay_toggle(self, ctx: commands.Context):
        player = self.players.get(ctx.guild.id)
        if not player:
            return
        player.autoplay = not player.autoplay
        state = "Enabled" if player.autoplay else "Disabled"
        await ctx.send(embed=EmbedFactory.music("Autoplay", f"Autoplay is now **{state}**."))

    # ── Lyrics ───────────────────────────────────────────────────────────────

    @commands.hybrid_command(name="lyrics", description="Get lyrics for a song")
    @app_commands.describe(query="The song to search for (defaults to current song)")
    async def lyrics(self, ctx: commands.Context, *, query: str = None):
        if not Config.GENIUS_API_KEY:
            return await ctx.send(embed=EmbedFactory.error("Config Error", "Genius API Key is not set in .env"), ephemeral=True)

        await ctx.defer()

        if not query:
            player = self.players.get(ctx.guild.id)
            if player and player.current:
                query = player.current.title
            else:
                return await ctx.send(embed=EmbedFactory.error("No Query", "Please provide a song name or play something first."), ephemeral=True)

        async with aiohttp.ClientSession() as session:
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

            async with session.get(song_url) as resp:
                if resp.status != 200:
                    return await ctx.send(embed=EmbedFactory.error("Scrape Error", "Failed to fetch lyrics page."), ephemeral=True)
                html = await resp.text()
                lyrics_data = re.findall(r'<div data-lyrics-container="true".*?>(.*?)</div>', html, re.DOTALL)
                if not lyrics_data:
                    return await ctx.send(embed=EmbedFactory.error("Parse Error", "Could not extract lyrics from the page."), ephemeral=True)
                full_lyrics = "\n".join(lyrics_data)
                full_lyrics = re.sub(r'<br/?>', '\n', full_lyrics)
                full_lyrics = re.sub(r'<.*?>', '', full_lyrics)
                full_lyrics = full_lyrics.replace("&amp;", "&").replace("&quot;", '"').strip()

        chunks = textwrap.wrap(full_lyrics, 1024, replace_whitespace=False, drop_whitespace=False)
        pages = []
        for i, chunk in enumerate(chunks):
            embed = EmbedFactory.info(f"Lyrics: {title}", chunk)
            embed.set_thumbnail(url=thumbnail)
            embed.set_footer(text=f"Page {i + 1}/{len(chunks)} • Provided by Genius")
            pages.append(embed)

        if len(pages) == 1:
            await ctx.send(embed=pages[0])
        else:
            view = PaginatorView(pages, ctx.author.id)
            await ctx.send(embed=pages[0], view=view)

    # ── Favorites ────────────────────────────────────────────────────────────

    @commands.hybrid_group(name="favorites", description="Manage your favorite songs")
    async def favorites(self, ctx: commands.Context):
        if ctx.invoked_subcommand is None:
            await ctx.send_help(ctx.command)

    @favorites.command(name="add", description="Add a song to your favorites")
    @app_commands.describe(url="The YouTube URL to favorite")
    async def favorites_add(self, ctx: commands.Context, url: str):
        await ctx.defer()
        song = await self.search_youtube(url, ctx.author.id)
        if not song:
            return await ctx.send(embed=EmbedFactory.error("Not Found", "Could not find that song."))
        await db.execute(
            "INSERT OR IGNORE INTO favorites (user_id, track_name, track_url) VALUES (?, ?, ?)",
            (ctx.author.id, song.title, song.webpage)
        )
        await ctx.send(embed=EmbedFactory.success("Favorite Added", f"**{song.title}** added to your favorites."))

    @favorites.command(name="remove", description="Remove a song from your favorites")
    @app_commands.describe(url="The YouTube URL to remove")
    async def favorites_remove(self, ctx: commands.Context, url: str):
        await db.execute(
            "DELETE FROM favorites WHERE user_id = ? AND track_url = ?",
            (ctx.author.id, url)
        )
        await ctx.send(embed=EmbedFactory.success("Favorite Removed", "Removed from your favorites."))

    @favorites.command(name="list", description="List your favorite songs")
    async def favorites_list(self, ctx: commands.Context):
        rows = await db.fetch_all(
            "SELECT track_name, track_url FROM favorites WHERE user_id = ? ORDER BY rowid DESC",
            (ctx.author.id,)
        )
        if not rows:
            return await ctx.send(embed=EmbedFactory.info("No Favorites", "You have no saved favorites."), ephemeral=True)
        items = [f"`{i + 1}.` [{r['track_name']}]({r['track_url']})" for i, r in enumerate(rows[:20])]
        embed = EmbedFactory.music(f"Your Favorites ({len(rows)})", "\n".join(items))
        await ctx.send(embed=embed)

    # ── Playlists ────────────────────────────────────────────────────────────

    @commands.hybrid_group(name="playlist", description="Manage your playlists")
    async def playlist(self, ctx: commands.Context):
        if ctx.invoked_subcommand is None:
            await ctx.send_help(ctx.command)

    @playlist.command(name="create", description="Save the current queue as a playlist")
    @app_commands.describe(name="The name for the playlist")
    async def playlist_create(self, ctx: commands.Context, name: str):
        player = self.players.get(ctx.guild.id)
        if not player or not player.queue:
            return await ctx.send(embed=EmbedFactory.info("Empty Queue", "The queue is empty! Add some songs first."), ephemeral=True)
        tracks = [{"title": s.title, "url": s.webpage, "duration": s.duration} for s in player.queue]
        await db.save_playlist(ctx.author.id, name, tracks)
        await ctx.send(embed=EmbedFactory.success("Playlist Saved", f"Saved **{len(tracks)}** songs as **{name}**."))

    @playlist.command(name="load", description="Load a saved playlist into the queue")
    @app_commands.describe(name="The playlist name")
    async def playlist_load(self, ctx: commands.Context, name: str):
        playlists = await db.get_user_playlists(ctx.author.id)
        target = None
        for p in playlists:
            if p["name"] == name:
                target = p
                break
        if not target:
            return await ctx.send(embed=EmbedFactory.error("Not Found", f"No playlist named **{name}**."), ephemeral=True)

        if not ctx.author.voice:
            return await ctx.send(embed=EmbedFactory.error("Not in Voice", "Join a voice channel first!"), ephemeral=True)

        player = self.players.get(ctx.guild.id)
        if not player:
            player = MusicPlayer(ctx.guild.id)
            self.players[ctx.guild.id] = player

        if not player.voice_client:
            if not HAS_PYNACL:
                return await ctx.send(embed=EmbedFactory.error("Voice Unavailable", "PyNaCl is not installed."), ephemeral=True)
            player.voice_client = await ctx.author.voice.channel.connect()

        player.text_channel = ctx.channel
        tracks = json.loads(target["tracks"])
        for t in tracks:
            player.add_song(Song(
                title=t["title"], url=t.get("url"), webpage=t.get("url", ""),
                duration=t.get("duration", 0), thumbnail=None, uploader="Playlist",
                requester=ctx.author.id
            ))
        if not player.is_playing():
            await self.play_next(player)
        await ctx.send(embed=EmbedFactory.success("Playlist Loaded", f"Loaded **{len(tracks)}** songs from **{name}**."))

    @playlist.command(name="list", description="List your saved playlists")
    async def playlist_list(self, ctx: commands.Context):
        playlists = await db.get_user_playlists(ctx.author.id)
        if not playlists:
            return await ctx.send(embed=EmbedFactory.info("No Playlists", "You have no saved playlists."), ephemeral=True)
        items = [f"`{i + 1}.` **{p['name']}** ({len(json.loads(p['tracks']))} songs)" for i, p in enumerate(playlists)]
        embed = EmbedFactory.music(f"Your Playlists ({len(playlists)})", "\n".join(items))
        await ctx.send(embed=embed)

    @playlist.command(name="delete", description="Delete a saved playlist")
    @app_commands.describe(name="The playlist name to delete")
    async def playlist_delete(self, ctx: commands.Context, name: str):
        await db.execute(
            "DELETE FROM playlists WHERE user_id = ? AND name = ?",
            (ctx.author.id, name)
        )
        await ctx.send(embed=EmbedFactory.success("Playlist Deleted", f"Deleted **{name}**."))


async def setup(bot: commands.Bot):
    await bot.add_cog(Music(bot))
