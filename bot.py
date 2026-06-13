"""Discord music bot that plays audio from YouTube URLs.

Requires FFmpeg installed on the host and a DISCORD_TOKEN environment variable.
"""
import asyncio
import os

import discord
import yt_dlp
from discord.ext import commands

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Suppress noisy yt-dlp output and grab the best audio stream.
YTDL_OPTIONS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
}

FFMPEG_OPTIONS = {
    # Reconnect on dropped network streams so playback does not cut out.
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

ytdl = yt_dlp.YoutubeDL(YTDL_OPTIONS)


class YTDLSource(discord.PCMVolumeTransformer):
    """Wraps an FFmpeg audio source resolved from a YouTube URL or search term."""

    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get("title")
        self.url = data.get("webpage_url")

    @classmethod
    async def from_url(cls, url, *, loop=None):
        loop = loop or asyncio.get_event_loop()
        # Run blocking yt-dlp extraction off the event loop.
        data = await loop.run_in_executor(
            None, lambda: ytdl.extract_info(url, download=False)
        )
        if "entries" in data:
            data = data["entries"][0]
        return cls(
            discord.FFmpegPCMAudio(data["url"], **FFMPEG_OPTIONS),
            data=data,
        )


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (id: {bot.user.id})")


@bot.command(name="join", help="Join your current voice channel")
async def join(ctx):
    if not ctx.author.voice:
        await ctx.send("You need to be in a voice channel first.")
        return
    channel = ctx.author.voice.channel
    if ctx.voice_client:
        await ctx.voice_client.move_to(channel)
    else:
        await channel.connect()


@bot.command(name="play", help="Play audio from a YouTube URL or search term")
async def play(ctx, *, query: str):
    if not ctx.voice_client:
        if ctx.author.voice:
            await ctx.author.voice.channel.connect()
        else:
            await ctx.send("You need to be in a voice channel first.")
            return

    async with ctx.typing():
        try:
            player = await YTDLSource.from_url(query, loop=bot.loop)
        except Exception as exc:  # noqa: BLE001 - surface errors to the user
            await ctx.send(f"Could not load that track: {exc}")
            return

        if ctx.voice_client.is_playing():
            ctx.voice_client.stop()

        ctx.voice_client.play(
            player,
            after=lambda e: print(f"Player error: {e}") if e else None,
        )

    await ctx.send(f"Now playing: **{player.title}**")


@bot.command(name="pause", help="Pause playback")
async def pause(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()


@bot.command(name="resume", help="Resume playback")
async def resume(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()


@bot.command(name="stop", help="Stop playback and disconnect")
async def stop(ctx):
    if ctx.voice_client:
        ctx.voice_client.stop()
        await ctx.voice_client.disconnect()


def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN environment variable is not set.")
    bot.run(token)


if __name__ == "__main__":
    main()
