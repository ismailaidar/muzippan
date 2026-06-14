"""Discord music bot that plays audio from YouTube URLs and playlists with a per-guild queue.

Requires FFmpeg installed on the host and a DISCORD_TOKEN environment variable.
"""
import asyncio
import ctypes.util
import os
from collections import defaultdict, deque
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import discord
import yt_dlp
from discord.ext import commands

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Cap how many tracks a single playlist URL can enqueue at once.
MAX_PLAYLIST_TRACKS = 50

# Used to resolve a single track's playable audio stream right before playback.
YTDL_OPTIONS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
    # The default "web" client hands back googlevideo URLs that ffmpeg can't
    # fetch (HTTP 403). The "android" client returns directly playable URLs.
    "extractor_args": {"youtube": {"player_client": ["android"]}},
}

# Used to quickly expand playlist URLs into individual entries without
# resolving every video's stream up front.
YTDL_FLAT_OPTIONS = {
    **YTDL_OPTIONS,
    "noplaylist": False,
    "extract_flat": "in_playlist",
}

FFMPEG_OPTIONS = {
    # Reconnect on dropped network streams so playback does not cut out.
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

ytdl = yt_dlp.YoutubeDL(YTDL_OPTIONS)
ytdl_flat = yt_dlp.YoutubeDL(YTDL_FLAT_OPTIONS)

# Per-guild FIFO queue of pending (query, requester) tracks.
queues: dict[int, deque] = defaultdict(deque)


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
            entries = data["entries"]
            if not entries:
                raise ValueError("No results found for that query.")
            data = entries[0]
        return cls(
            discord.FFmpegPCMAudio(data["url"], **FFMPEG_OPTIONS),
            data=data,
        )


def _strip_radio_mix(url):
    """Strip YouTube's auto-generated "Mix"/Radio playlist params from a URL.

    Links copied from a playing video often include `list=RD<video_id>`
    (and `start_radio=1`), which point at an algorithmic radio mix rather
    than a real playlist and can fail to resolve. Drop those so the video
    itself is played instead.

    Also strips surrounding whitespace and the angle brackets Discord adds
    around URLs to suppress link embeds (e.g. `<https://...>`), which would
    otherwise stop yt-dlp from recognizing the URL.
    """
    url = url.strip().strip("<>").strip()
    parsed = urlparse(url)
    if not parsed.netloc.endswith(("youtube.com", "youtu.be")):
        return url
    query_params = parse_qs(parsed.query)
    playlist_id = query_params.get("list", [""])[0]
    if not playlist_id.startswith("RD"):
        return url
    for param in ("list", "start_radio", "index"):
        query_params.pop(param, None)
    return urlunparse(parsed._replace(query=urlencode(query_params, doseq=True)))


async def resolve_tracks(query, *, loop=None):
    """Return a list of (url, title) tracks for a query.

    Expands YouTube playlist URLs into their individual video entries
    (capped at MAX_PLAYLIST_TRACKS); single videos and search terms
    resolve to a single-item list.
    """
    query = _strip_radio_mix(query)
    loop = loop or asyncio.get_event_loop()
    info = await loop.run_in_executor(
        None, lambda: ytdl_flat.extract_info(query, download=False)
    )

    entries = info.get("entries")
    if entries is None:
        return [(info.get("webpage_url", query), info.get("title", query))]

    tracks = []
    for entry in entries:
        if entry is None:
            continue
        video_id = entry.get("id")
        url = f"https://www.youtube.com/watch?v={video_id}" if video_id else entry.get("url")
        if not url:
            continue
        tracks.append((url, entry.get("title", url)))
        if len(tracks) >= MAX_PLAYLIST_TRACKS:
            break
    if tracks:
        return tracks

    # The flat/playlist extraction sometimes comes back empty for what is
    # really a single video (YouTube response flakiness) - retry with a
    # direct single-video extraction before giving up.
    info = await loop.run_in_executor(
        None, lambda: ytdl.extract_info(query, download=False)
    )
    entries = info.get("entries")
    if entries:
        info = entries[0]
    return [(info.get("webpage_url", query), info.get("title", query))]


def _play_next(ctx):
    """Pop the next track off the guild queue and play it, if any."""
    queue = queues[ctx.guild.id]
    if not queue:
        return
    query, requester = queue.popleft()

    async def _start():
        try:
            player = await YTDLSource.from_url(query, loop=bot.loop)
        except Exception as exc:  # noqa: BLE001 - surface errors to the channel
            await ctx.send(f"Could not load `{query}`: {exc}")
            _play_next(ctx)
            return

        ctx.voice_client.play(
            player,
            after=lambda e: _after_playback(ctx, e),
        )
        await ctx.send(f"Now playing: **{player.title}** (requested by {requester})")

    bot.loop.create_task(_start())


def _after_playback(ctx, error):
    """Callback fired by discord.py when a track finishes; advances the queue."""
    if error:
        print(f"Player error: {error}")
    _play_next(ctx)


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


@bot.command(name="play", help="Play or queue a YouTube URL, playlist, or search term")
async def play(ctx, *, query: str):
    if not ctx.voice_client:
        if ctx.author.voice:
            await ctx.author.voice.channel.connect()
        else:
            await ctx.send("You need to be in a voice channel first.")
            return

    async with ctx.typing():
        try:
            tracks = await resolve_tracks(query, loop=bot.loop)
        except Exception as exc:  # noqa: BLE001 - surface errors to the channel
            await ctx.send(f"Could not load `{query}`: {exc}")
            return

    if not tracks:
        await ctx.send("No playable tracks were found.")
        return

    queue = queues[ctx.guild.id]
    was_idle = not ctx.voice_client.is_playing() and not ctx.voice_client.is_paused()

    for url, _title in tracks:
        queue.append((url, ctx.author.display_name))

    if len(tracks) == 1:
        if not was_idle:
            await ctx.send(f"Queued (position {len(queue)}): **{tracks[0][1]}**")
    else:
        await ctx.send(f"Queued {len(tracks)} tracks from playlist.")

    if was_idle:
        _play_next(ctx)


@bot.command(name="queue", help="Show the current queue")
async def queue_cmd(ctx):
    queue = queues[ctx.guild.id]
    if not queue:
        await ctx.send("The queue is empty.")
        return
    lines = [
        f"{i}. `{query}` (requested by {requester})"
        for i, (query, requester) in enumerate(queue, start=1)
    ]
    # Discord caps messages at 2000 characters; trim long queues.
    shown = lines[:20]
    text = "**Queue:**\n" + "\n".join(shown)
    if len(lines) > len(shown):
        text += f"\n...and {len(lines) - len(shown)} more."
    await ctx.send(text)


@bot.command(name="skip", help="Skip the current track")
async def skip(ctx):
    if ctx.voice_client and (ctx.voice_client.is_playing() or ctx.voice_client.is_paused()):
        # Stopping triggers the after-callback, which plays the next track.
        ctx.voice_client.stop()
        await ctx.send("Skipped.")


@bot.command(name="pause", help="Pause playback")
async def pause(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()


@bot.command(name="resume", help="Resume playback")
async def resume(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()


@bot.command(name="stop", help="Stop playback, clear the queue, and disconnect")
async def stop(ctx):
    queues[ctx.guild.id].clear()
    if ctx.voice_client:
        ctx.voice_client.stop()
        await ctx.voice_client.disconnect()


def _ensure_opus_loaded():
    """Load the libopus voice codec, which discord.py does not auto-load on macOS.

    Tries discord.py's default loader first, then falls back to locating the
    shared library via ctypes and common Homebrew install paths.
    """
    if discord.opus.is_loaded():
        return
    candidates = []
    found = ctypes.util.find_library("opus")
    if found:
        candidates.append(found)
    candidates += [
        "/opt/homebrew/lib/libopus.dylib",  # Apple Silicon Homebrew
        "/usr/local/lib/libopus.dylib",     # Intel Homebrew
        "libopus.so.0",                       # Linux
    ]
    for candidate in candidates:
        try:
            discord.opus.load_opus(candidate)
            if discord.opus.is_loaded():
                return
        except (OSError, TypeError):
            continue
    print("Warning: libopus could not be loaded; voice playback will not work.")


def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN environment variable is not set.")
    _ensure_opus_loaded()
    bot.run(token)


if __name__ == "__main__":
    main()
