# Discord Music Bot

A Discord bot that plays audio from YouTube URLs, YouTube playlists, or search
terms in a voice channel, with a per-guild queue.

## Requirements

- Python 3.9+
- [FFmpeg](https://ffmpeg.org/) installed and on your `PATH` (system dependency)
- A Discord bot token from the [Discord Developer Portal](https://discord.com/developers/applications)

## Setup

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Install FFmpeg (example for Debian/Ubuntu):
   ```bash
   sudo apt-get install ffmpeg
   ```
3. Create your bot in the Discord Developer Portal and enable the **Message Content Intent**
   under Bot settings.
4. Copy `.env.example` to `.env` and set `DISCORD_TOKEN`, then export it:
   ```bash
   export DISCORD_TOKEN=your-bot-token-here
   ```
5. Run the bot:
   ```bash
   python bot.py
   ```

## Commands

| Command            | Description                                              |
| ------------------ | --------------------------------------------------------- |
| `!join`            | Join your current voice channel                          |
| `!play <url/term>` | Play or queue a YouTube video, playlist, or search term  |
| `!queue`           | Show the current track queue                             |
| `!skip`            | Skip the current track and play the next one in queue    |
| `!pause`           | Pause playback                                           |
| `!resume`          | Resume playback                                          |
| `!stop`            | Stop playback, clear the queue, and disconnect           |

## Playlists

Pasting a YouTube playlist URL with `!play` queues every video in the
playlist (up to `MAX_PLAYLIST_TRACKS`, 50 by default) and starts playing
immediately if nothing else is playing.

## Notes

- Streaming YouTube audio may conflict with YouTube's Terms of Service. Use responsibly.
- `yt-dlp` is updated frequently to keep up with YouTube changes; run
  `pip install -U yt-dlp` if playback stops working.
- Never commit your real bot token. Keep it in `.env` (already gitignored).
