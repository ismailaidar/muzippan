# Discord Music Bot

A Discord bot that plays audio from YouTube URLs (or search terms) in a voice channel.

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

| Command            | Description                                   |
| ------------------ | --------------------------------------------- |
| `!join`            | Join your current voice channel               |
| `!play <url/term>` | Play audio from a YouTube URL or search term  |
| `!pause`           | Pause playback                                |
| `!resume`          | Resume playback                               |
| `!stop`            | Stop playback and disconnect                  |

## Notes

- Streaming YouTube audio may conflict with YouTube's Terms of Service. Use responsibly.
- `yt-dlp` is updated frequently to keep up with YouTube changes; run
  `pip install -U yt-dlp` if playback stops working.
- Never commit your real bot token. Keep it in `.env` (already gitignored).
