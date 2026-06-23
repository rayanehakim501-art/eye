from __future__ import annotations

import json
import re
import time
import base64
import asyncio
import functools
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
from discord.ext import commands

from .config import Config, log, EmbedFactory
from .database import db


# Optional imports
try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False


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
            config = await db.get_automod_config(guild_id=0)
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
            return "AI service is unavailable. Set GROQ_API_KEY in .env"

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
                await db.save_ai_memory(user_id, messages[1:])

            return answer
        except Exception as e:
            return f"AI Error: {e}"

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
        return await self.chat(prompt, system=f"You are a {style} writing expert.")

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
        url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks?limit=100"

        try:
            async with aiohttp.ClientSession() as session:
                while url and len(tracks) < 1000:
                    async with session.get(
                        url,
                        headers={"Authorization": f"Bearer {token}"}
                    ) as resp:
                        if resp.status != 200:
                            break
                        data = await resp.json()

                    for item in data.get("items", []):
                        track = item.get("track")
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


# XP helper functions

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
