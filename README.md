> Co-created with an AI assistant.

# ttext_minitel

Python server that displays weather and Mattermost messages on a Minitel (36x14 ASCII, served over HTTP).

## What it does

- Fetches weather from Open-Meteo and formats it for a 36x14 display
- Rotates between weather, logo, and ASCII art panels every 15 minutes
- Monitors a Mattermost channel and shows new messages with a blinking alert
- Archives Mattermost channels nightly (messages + attachments + HTML index)

## Setup

Copy `.env.example` to `.env` and fill in your values:

```
login=your_mattermost_login
password=your_mattermost_password
MATTERMOST_URL=https://your.mattermost.instance
MATTERMOST_CHANNEL_ID=your_channel_id
PORT=8002
```

## Run

```bash
pip install -r requirements.txt
python server_writer.py
```

## Deploy

```bash
./deploy.sh
```

Requires SSH access to the remote host and a `.env` with `REMOTE_USER` and `REMOTE_IP` set.
