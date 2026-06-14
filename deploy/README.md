# Deploying to Oracle Cloud (Always Free) — 24/7, no cost

This runs the bot on a free Linux VM that stays on permanently. On Linux there
is **no architecture/Rosetta dance** (that was a macOS-only issue) — `apt`
installs native `ffmpeg` and `libopus`, and `pip` installs everything else.

## 1. Create the free VM

1. Sign up at <https://www.oracle.com/cloud/free/> (needs a card to verify — the
   "Always Free" resources are not charged).
2. In the console: **Compute → Instances → Create Instance**.
   - **Image:** Canonical Ubuntu 22.04 (or newer).
   - **Shape:** an *Always Free–eligible* shape:
     - `VM.Standard.A1.Flex` (Arm, generous: pick 1 OCPU / 6 GB), or
     - `VM.Standard.E2.1.Micro` (x86, smaller). Either works.
   - **Add SSH keys:** upload your public key (or let it generate one and
     download the private key).
3. Click **Create** and wait for it to show **Running**. Note its **public IP**.

## 2. Connect

```bash
ssh ubuntu@YOUR_PUBLIC_IP        # use -i /path/to/private_key if you downloaded one
```

## 3. Install system dependencies

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip ffmpeg libopus0 git
```

## 4. Get the code onto the VM

Either clone it (if you push this repo to GitHub) or copy it from your Mac:

```bash
# Option A: from GitHub
git clone YOUR_REPO_URL skalippan-project

# Option B: copy from your Mac (run this on your Mac, not the VM)
# scp -r /Users/ismailaidar/projects/skalippan-project ubuntu@YOUR_PUBLIC_IP:~/skalippan-project
```

## 5. Set up the Python environment

```bash
cd ~/skalippan-project
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

## 6. Add your token

Create `~/skalippan-project/.env` with your real token (this file is gitignored):

```bash
echo 'DISCORD_TOKEN=your-real-token-here' > ~/skalippan-project/.env
chmod 600 ~/skalippan-project/.env
```

## 7. Run it as a service (auto-restart + survives reboot)

```bash
sudo cp ~/skalippan-project/deploy/skalippan-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now skalippan-bot
```

Check it:

```bash
systemctl status skalippan-bot
journalctl -u skalippan-bot -f      # live logs; Ctrl+C to stop watching
```

That's it — the bot now runs 24/7 and restarts automatically if it crashes or
the VM reboots. You can close your laptop.

## Updating later

```bash
cd ~/skalippan-project
git pull                            # or re-copy files
.venv/bin/pip install -r requirements.txt
sudo systemctl restart skalippan-bot
```

## If YouTube starts blocking (datacenter IP)

Cloud IPs sometimes trigger "Sign in to confirm you're not a bot". If that
happens, export your YouTube cookies and point yt-dlp at them:

1. In a browser, install a "Get cookies.txt" extension, log into YouTube, export
   `cookies.txt`.
2. Copy it to the VM as `~/skalippan-project/cookies.txt`.
3. Add `"cookiefile": "cookies.txt"` to `YTDL_OPTIONS` in `bot.py`, then
   `sudo systemctl restart skalippan-bot`.
