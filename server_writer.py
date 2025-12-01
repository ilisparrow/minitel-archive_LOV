# server_writer.py
# CONSTRAINTS:
# - Output must be exactly 36 columns x 14 lines.
# - Default city is Lyon (France) and coordinates are for Lyon.
# - Output must not contain accented characters or non-ASCII symbols.
# - No leading tab or stray indentation at the beginning of any line.
# - Simple ASCII sun/cloud iconography only (no Unicode).
# - Every 5 seconds, alternate: show weather panel, then show the embedded ASCII logo below.

from pathlib import Path
from threading import Thread
from time import sleep, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import os, json, urllib.request, urllib.parse, datetime, random
from dotenv import load_dotenv

# Custom HTTP handler that blocks access to hidden files (security)
class SecureHTTPRequestHandler(SimpleHTTPRequestHandler):
    """HTTP handler that blocks access to hidden files starting with '.'"""
    def translate_path(self, path):
        # Get the translated path
        translated = super().translate_path(path)
        # Check if any path component starts with '.'
        rel_path = Path(translated).relative_to(Path.cwd())
        for part in rel_path.parts:
            if part.startswith('.'):
                # Block access to hidden files
                return None
        return translated

    def do_GET(self):
        # Check for hidden files in request path
        if '/' in self.path:
            for part in self.path.split('/'):
                if part.startswith('.'):
                    self.send_error(403, "Access denied to hidden files")
                    return

        # Call parent handler
        super().do_GET()

# Load environment variables from .env file
load_dotenv()

PORT = int(os.getenv("PORT", "8002"))
DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
FILE = DATA_DIR / "hello_world.txt"

# Location defaults: LYON
CITY = os.getenv("CITY", "Lyon")
LAT = float(os.getenv("LAT", "45.7640"))
LON = float(os.getenv("LON", "4.8357"))
TZ = os.getenv("TZ", "Europe/Paris")

REFRESH_INTERVAL_SECONDS = 15  # Minitel refreshes every second
NORMAL_ROTATION_SECONDS = int(os.getenv("NORMAL_ROTATION_SECONDS", "900"))  # 15 minutes
WEATHER_REFRESH_SECONDS = int(os.getenv("WEATHER_REFRESH_SECONDS", "600"))

# Mattermost configuration
MATTERMOST_URL = os.getenv("MATTERMOST_URL", "https://framateam.org")
MATTERMOST_LOGIN = os.getenv("login", "")
MATTERMOST_PASSWORD = os.getenv("password", "")
MATTERMOST_CHANNEL_ID = os.getenv("MATTERMOST_CHANNEL_ID", "")

# Message display configuration
MESSAGE_DISPLAY_SECONDS = int(os.getenv("MESSAGE_DISPLAY_SECONDS", "900"))  # 15 minutes = 900s
ALERT_BLINK_DURATION = int(os.getenv("ALERT_BLINK_DURATION", "15"))         # 15 seconds of blinking
MESSAGE_CHECK_SECONDS = int(os.getenv("MESSAGE_CHECK_SECONDS", "60"))       # Check every 1 minute

# Archive configuration
ENABLE_NIGHTLY_ARCHIVE = os.getenv("ENABLE_NIGHTLY_ARCHIVE", "true").lower() == "true"
ARCHIVE_DIR = Path(os.getenv("ARCHIVE_DIR", "/data/archive"))
ARCHIVE_TIME = os.getenv("ARCHIVE_TIME", "00:00")  # HH:MM format

OPEN_METEO = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude={lat}&longitude={lon}"
    "&current=temperature_2m,precipitation,rain,showers,snowfall,cloud_cover,wind_speed_10m,wind_direction_10m"
    "&timezone={tz}"
)

WIDTH, HEIGHT = 36, 14

# === List of ASCII art (ASCII only, no Unicode) ===
# Add your own ASCII art here - they will be randomly chosen
ASCII_ART_LIST = [
    r"""
                AAAA
        AAAAAAAAAAAAAAAAAAAA
     AAAAAAAAAA      AAAAAAAAAA
   AAAAAAAAAA          AAAAAAAAAA
   AAAA                      AAAA
   AAAA  A       AA   A   A  AAAA
 AAAAAA  A     A    A  A  A  AAAAAA
AAAAAAA  A     A    A   A A  AAAAAAA
 AAAAAA  A     A    A     A  AAAAAA
   AAAA  AAAAA   AA       A  AAAA
  AAAAAAAA                AAAAAAAA
     AAAAAAAAAA      AAAAAAAAAA
        AAAAAAAAAAAAAAAAAAAA
        AAAA   AAAAAA   AAAA
                AAAA
""".strip("\n"),
    r"""
                  ,-.
          ,      ( {o\
          {`"=,___) (`~
           \  ,_.-   )
     ~^~^~^`- ~^ ~^ '~^~^~^~
""".strip("\n"),
r"""
                    __o
                 _ |/<_
                (_)| (_)
""".strip("\n"),
]
# Tip: Add more ASCII art to this list and they will be randomly chosen

def ascii_only(s: str) -> str:
    # Strip non-ASCII just in case
    return s.encode("ascii", "ignore").decode("ascii")

def pad(text, width=WIDTH):
    t = ascii_only(text)[:width]
    return t + " " * (width - len(t))

def center(text, width=WIDTH):
    text = ascii_only(text)[:width]
    left = (width - len(text)) // 2
    right = width - len(text) - left
    return " " * left + text + " " * right

def draw_icon(kind):
    # ASCII-only icons (10 lines)
    if kind == "sun":
        art = [
            "           \\   |   /            ",
            "            .  |  .             ",
            "         .     |     .          ",
            "      ---  \\   |   /  ---       ",
            "            .  *  .             ",
            "      ---  /   |   \\  ---       ",
            "         .     |     .          ",
            "            .  |  .             ",
            "           /   |   \\            ",
            "                                  ",
        ]
    elif kind == "cloud":
        art = [
            "                                  ",
            "           _________              ",
            "        __/  _  _  \\__           ",
            "      _/  _ (_) (_)  _\\_         ",
            "     /__ (_)   _   (_) __\\        ",
            "        \\___\\_/ \\___/            ",
            "                                  ",
            "                                  ",
            "                                  ",
            "                                  ",
        ]
    elif kind == "partly":
        art = [
            "         \\   |   /     ______    ",
            "          .  |  .   __/  _  _\\   ",
            "       .     |     /  _ (_)  _\\  ",
            "    ---  \\   |   /  (_)  _  (_)  ",
            "          .  *  .    \\__(_)_/    ",
            "    ---  /   |   \\                ",
            "       .     |                    ",
            "          .  |                    ",
            "         /   |                    ",
            "                                  ",
        ]
    elif kind == "rain":
        art = [
            "           _________              ",
            "        __/  _  _  \\__           ",
            "      _/  _ (_) (_)  _\\_         ",
            "     /__ (_)   _   (_) __\\        ",
            "        \\___\\_/ \\___/            ",
            "          /  /  /  /             ",
            "         /  /  /  /              ",
            "        /  /  /  /               ",
            "       /  /  /  /                ",
            "                                  ",
        ]
    elif kind == "snow":
        art = [
            "           _________              ",
            "        __/  _  _  \\__           ",
            "      _/  _ (_) (_)  _\\_         ",
            "     /__ (_)   _   (_) __\\        ",
            "        \\___\\_/ \\___/            ",
            "          *   *   *              ",
            "        *   *   *   *            ",
            "          *   *   *              ",
            "        *   *   *   *            ",
            "                                  ",
        ]
    else:
        art = [" " * WIDTH for _ in range(10)]
    return [pad(line) for line in art]

def fetch_weather():
    try:
        url = OPEN_METEO.format(lat=LAT, lon=LON, tz=urllib.parse.quote(TZ))
        with urllib.request.urlopen(url, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        cur = data["current"]
        return {
            "temp": round(cur["temperature_2m"]),
            "precip": float(cur.get("precipitation", 0.0)),
            "rain": float(cur.get("rain", 0.0)) + float(cur.get("showers", 0.0)),
            "snow": float(cur.get("snowfall", 0.0)),
            "cloud": int(cur.get("cloud_cover", 0)),
            "wind": round(cur.get("wind_speed_10m", 0)),
            "wind_dir": int(cur.get("wind_direction_10m", 0)),
        }
    except Exception as e:
        print(f"Error fetching weather: {e}")
        # Return default values so display continues
        return {
            "temp": 0, "precip": 0.0, "rain": 0.0, "snow": 0.0,
            "cloud": 0, "wind": 0, "wind_dir": 0
        }

def wind_compass(deg):
    dirs = ["N","NE","E","SE","S","SW","W","NW"]
    idx = int((deg % 360) / 45) % 8
    return dirs[idx]

def classify(cond):
    if cond["snow"] > 0.0:
        return "snow"
    if cond["rain"] > 0.0 or cond["precip"] > 0.2:
        return "rain"
    if cond["cloud"] >= 70:
        return "cloud"
    if 30 <= cond["cloud"] < 70:
        return "partly"
    return "sun"

# === Mattermost Integration ===

def save_token(token, user_id):
    """Save authentication token to file for reuse."""
    token_file = DATA_DIR / ".mattermost_token"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        token_data = {
            "token": token,
            "user_id": user_id,
            "timestamp": time()
        }
        token_file.write_text(json.dumps(token_data))
    except Exception as e:
        print(f"Warning: Could not save token: {e}")

def save_last_message_id(message_id):
    """Save the last displayed message ID to avoid re-showing."""
    msg_file = DATA_DIR / ".last_message_id"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        msg_file.write_text(message_id)
        print(f"Saved last message ID: {message_id[:8]}...")
    except Exception as e:
        print(f"Warning: Could not save message ID: {e}")

def load_last_message_id():
    """Load the last displayed message ID."""
    msg_file = DATA_DIR / ".last_message_id"
    try:
        if msg_file.exists():
            msg_id = msg_file.read_text().strip()
            print(f"Loaded last message ID: {msg_id[:8]}...")
            return msg_id
        return None
    except Exception as e:
        print(f"Warning: Could not load last message ID: {e}")
        return None

def load_token():
    """Load saved authentication token if valid."""
    token_file = DATA_DIR / ".mattermost_token"
    try:
        if not token_file.exists():
            return None, None

        token_data = json.loads(token_file.read_text())
        # Tokens typically last 30 days, but we'll re-auth after 7 days to be safe
        age = time() - token_data.get("timestamp", 0)
        if age > (7 * 24 * 60 * 60):  # 7 days
            print("Saved token expired, need to re-authenticate")
            return None, None

        return token_data.get("token"), token_data.get("user_id")
    except Exception as e:
        print(f"Warning: Could not load saved token: {e}")
        return None, None

def mattermost_login(login=None, password=None, base_url=None, force_new=False):
    """
    Login to Mattermost and return authentication token and user ID.
    Uses cached token if available and valid.

    Args:
        login: Mattermost username (defaults to env variable)
        password: Mattermost password (defaults to env variable)
        base_url: Mattermost server URL (defaults to env variable)
        force_new: Force new login even if cached token exists

    Returns:
        tuple: (auth_token, user_id) or (None, None) on failure
    """
    # Try to load cached token first
    if not force_new:
        cached_token, cached_user_id = load_token()
        if cached_token and cached_user_id:
            print(f"Using cached Mattermost token (user_id: {cached_user_id})")
            return cached_token, cached_user_id

    login = login or MATTERMOST_LOGIN
    password = password or MATTERMOST_PASSWORD
    base_url = base_url or MATTERMOST_URL

    if not login or not password:
        print("Error: Mattermost credentials not configured")
        return None, None

    url = f"{base_url}/api/v4/users/login"
    data = json.dumps({"login_id": login, "password": password}).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")

        with urllib.request.urlopen(req, timeout=10) as response:
            auth_token = response.headers.get("Token")
            user_data = json.loads(response.read().decode("utf-8"))
            user_id = user_data.get("id")

            if auth_token and user_id:
                print(f"Successfully logged in as {login} (user_id: {user_id})")
                # Save token for reuse
                save_token(auth_token, user_id)
                return auth_token, user_id
            else:
                print("Error: No token or user_id in response")
                return None, None
    except Exception as e:
        print(f"Mattermost login failed: {e}")
        return None, None

def fetch_unread_posts(auth_token, user_id, channel_id, limit_before=30, limit_after=30, base_url=None):
    """
    Fetch unread posts from a Mattermost channel.

    Args:
        auth_token: Mattermost authentication token
        user_id: User ID from login
        channel_id: Channel ID to fetch posts from
        limit_before: Number of posts to fetch before unread
        limit_after: Number of posts to fetch after unread
        base_url: Mattermost server URL (defaults to env variable)

    Returns:
        dict: Response data with posts, or None on failure
    """
    base_url = base_url or MATTERMOST_URL

    if not auth_token or not user_id:
        print("Error: Authentication required. Call mattermost_login() first")
        return None

    url = (
        f"{base_url}/api/v4/users/{user_id}/channels/{channel_id}/posts/unread"
        f"?limit_after={limit_after}&limit_before={limit_before}"
        f"&skipFetchThreads=false&collapsedThreads=false&collapsedThreadsExtended=false"
    )

    try:
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")
        req.add_header("X-Requested-With", "XMLHttpRequest")

        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            print(f"Fetched unread posts from channel {channel_id}")
            return data
    except Exception as e:
        print(f"Failed to fetch unread posts: {e}")
        return None

def get_mattermost_channels(auth_token, user_id, team_id=None, base_url=None):
    """
    Get list of channels for the user.

    Args:
        auth_token: Mattermost authentication token
        user_id: User ID from login
        team_id: Optional team ID to filter channels
        base_url: Mattermost server URL (defaults to env variable)

    Returns:
        list: List of channel objects, or None on failure
    """
    base_url = base_url or MATTERMOST_URL

    if not auth_token or not user_id:
        print("Error: Authentication required. Call mattermost_login() first")
        return None

    url = f"{base_url}/api/v4/users/{user_id}/channels"
    if team_id:
        url = f"{base_url}/api/v4/users/{user_id}/teams/{team_id}/channels"

    try:
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")

        with urllib.request.urlopen(req, timeout=10) as response:
            channels = json.loads(response.read().decode("utf-8"))
            print(f"Found {len(channels)} channels")
            return channels
    except Exception as e:
        print(f"Failed to fetch channels: {e}")
        return None

def fetch_latest_message(auth_token, channel_id, base_url=None):
    """
    Fetch the latest message from a Mattermost channel.

    Args:
        auth_token: Mattermost authentication token
        channel_id: Channel ID to fetch posts from
        base_url: Mattermost server URL (defaults to env variable)

    Returns:
        dict: Message data with 'id', 'username', 'message', 'create_at' or None
    """
    base_url = base_url or MATTERMOST_URL

    if not auth_token:
        print("Error: Authentication required")
        return None

    # Get latest posts from channel (limit to 1)
    url = f"{base_url}/api/v4/channels/{channel_id}/posts?per_page=1&page=0"

    try:
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")

        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))

            # Get the order list (post IDs in order)
            order = data.get("order", [])
            if not order:
                return None

            # Get the latest post
            latest_post_id = order[0]
            posts = data.get("posts", {})
            post = posts.get(latest_post_id)

            if not post:
                return None

            # Return simplified message data
            return {
                "id": post.get("id"),
                "username": post.get("user_id", "Unknown"),  # Will need to fetch username separately
                "message": post.get("message", ""),
                "create_at": post.get("create_at", 0)
            }
    except Exception as e:
        print(f"Failed to fetch latest message: {e}")
        return None

def get_username(auth_token, user_id, base_url=None):
    """
    Get username from user ID.

    Args:
        auth_token: Mattermost authentication token
        user_id: User ID to lookup
        base_url: Mattermost server URL (defaults to env variable)

    Returns:
        str: Username or user_id if lookup fails
    """
    base_url = base_url or MATTERMOST_URL

    try:
        url = f"{base_url}/api/v4/users/{user_id}"
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")

        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("username", user_id)
    except Exception:
        return user_id

# === Archive Functions ===

def get_all_teams(auth_token, base_url=None):
    """Get all teams the user belongs to."""
    base_url = base_url or MATTERMOST_URL
    try:
        url = f"{base_url}/api/v4/users/me/teams"
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")

        with urllib.request.urlopen(req, timeout=10) as response:
            teams = json.loads(response.read().decode("utf-8"))
            return teams
    except Exception as e:
        print(f"Failed to get teams: {e}")
        return []

def get_all_channels(auth_token, base_url=None):
    """
    Get ALL channels from all teams (public + private user has access to).

    Returns:
        list: List of channel dictionaries with id, name, display_name, team_id
    """
    base_url = base_url or MATTERMOST_URL
    all_channels = []

    # Get all teams first
    teams = get_all_teams(auth_token, base_url)

    for team in teams:
        team_id = team.get("id")
        try:
            # Get all channels in this team
            url = f"{base_url}/api/v4/teams/{team_id}/channels"
            req = urllib.request.Request(url)
            req.add_header("Authorization", f"Bearer {auth_token}")

            with urllib.request.urlopen(req, timeout=10) as response:
                channels = json.loads(response.read().decode("utf-8"))
                all_channels.extend(channels)
        except Exception as e:
            print(f"Failed to get channels for team {team_id}: {e}")

    print(f"Found {len(all_channels)} total channels across all teams")
    return all_channels

def get_channel_posts(auth_token, channel_id, since_post_id=None, base_url=None):
    """
    Get all posts from a channel with pagination.

    Args:
        auth_token: Mattermost auth token
        channel_id: Channel ID
        since_post_id: Only get posts newer than this (for incremental)
        base_url: Mattermost server URL

    Returns:
        list: List of post objects in chronological order (oldest first)
    """
    base_url = base_url or MATTERMOST_URL
    all_posts = []
    page = 0
    per_page = 200

    while True:
        try:
            url = f"{base_url}/api/v4/channels/{channel_id}/posts?page={page}&per_page={per_page}"
            req = urllib.request.Request(url)
            req.add_header("Authorization", f"Bearer {auth_token}")

            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

                order = data.get("order", [])
                posts = data.get("posts", {})

                if not order:
                    break

                # Get posts in order
                for post_id in order:
                    post = posts.get(post_id)
                    if post:
                        # If we're doing incremental, stop when we reach the last archived post
                        if since_post_id and post_id == since_post_id:
                            all_posts.reverse()  # Reverse to get chronological order
                            return all_posts
                        all_posts.append(post)

                page += 1

                # If we got less than per_page, we're done
                if len(order) < per_page:
                    break

        except Exception as e:
            print(f"Failed to get posts for channel {channel_id} page {page}: {e}")
            break

    # Reverse to get chronological order (oldest first)
    all_posts.reverse()
    return all_posts

def get_file_info(auth_token, file_id, base_url=None):
    """Get file metadata."""
    base_url = base_url or MATTERMOST_URL
    try:
        url = f"{base_url}/api/v4/files/{file_id}/info"
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")

        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as e:
        print(f"Failed to get file info for {file_id}: {e}")
        return None

def download_file(auth_token, file_id, save_path, base_url=None):
    """
    Download a file from Mattermost.

    Args:
        auth_token: Mattermost auth token
        file_id: File ID to download
        save_path: Path object where to save the file
        base_url: Mattermost server URL

    Returns:
        bool: True if successful
    """
    base_url = base_url or MATTERMOST_URL

    try:
        # Get file info first to get the filename
        file_info = get_file_info(auth_token, file_id, base_url)
        if not file_info:
            return False

        # Create save directory if needed
        save_path.parent.mkdir(parents=True, exist_ok=True)

        # Download file
        url = f"{base_url}/api/v4/files/{file_id}"
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")

        with urllib.request.urlopen(req, timeout=30) as response:
            save_path.write_bytes(response.read())
            return True

    except Exception as e:
        print(f"Failed to download file {file_id}: {e}")
        return False

def generate_channel_html(channel_name, messages, files_dir):
    """Generate HTML page for a channel's conversation."""
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{channel_name} - Archive</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }}
        .message {{
            background: white;
            margin: 10px 0;
            padding: 15px;
            border-radius: 5px;
            border-left: 3px solid #3498db;
        }}
        .message-header {{
            color: #7f8c8d;
            font-size: 0.9em;
            margin-bottom: 8px;
        }}
        .username {{
            font-weight: bold;
            color: #2980b9;
        }}
        .timestamp {{
            color: #95a5a6;
        }}
        .message-content {{
            line-height: 1.6;
            white-space: pre-wrap;
        }}
        .attachment {{
            margin-top: 10px;
            padding: 10px;
            background: #ecf0f1;
            border-radius: 3px;
        }}
        .attachment img {{
            max-width: 100%;
            height: auto;
            margin-top: 5px;
            border-radius: 3px;
        }}
        .attachment a {{
            color: #3498db;
            text-decoration: none;
        }}
        .attachment a:hover {{
            text-decoration: underline;
        }}
        .back-link {{
            display: inline-block;
            margin-bottom: 20px;
            color: #3498db;
            text-decoration: none;
        }}
        .back-link:hover {{
            text-decoration: underline;
        }}
    </style>
</head>
<body>
    <a href="../../index.html" class="back-link">&larr; Back to channels</a>
    <h1>#{channel_name}</h1>
"""

    for msg in messages:
        username = msg.get("username", "Unknown")
        timestamp = datetime.datetime.fromtimestamp(msg.get("create_at", 0) / 1000).strftime("%Y-%m-%d %H:%M:%S")
        content = msg.get("message", "")

        html += f"""    <div class="message">
        <div class="message-header">
            <span class="username">{username}</span>
            <span class="timestamp">{timestamp}</span>
        </div>
        <div class="message-content">{content}</div>
"""

        # Add file attachments
        file_ids = msg.get("file_ids", [])
        if file_ids:
            for file_data in msg.get("files", []):
                filename = file_data.get("name", "file")
                file_id = file_data.get("id", "")
                mime_type = file_data.get("mime_type", "")

                if mime_type.startswith("image/"):
                    html += f"""        <div class="attachment">
            <img src="files/{file_id}_{filename}" alt="{filename}">
        </div>
"""
                else:
                    html += f"""        <div class="attachment">
            📎 <a href="files/{file_id}_{filename}" download>{filename}</a>
        </div>
"""

        html += "    </div>\n"

    html += """</body>
</html>"""

    return html

def generate_index_html(channels):
    """Generate main index.html with list of all channels."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mattermost Archive</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }
        h1 {
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }
        .channel-list {
            background: white;
            padding: 20px;
            border-radius: 5px;
        }
        .channel-item {
            padding: 12px;
            margin: 5px 0;
            border-left: 3px solid #3498db;
            background: #ecf0f1;
            border-radius: 3px;
        }
        .channel-item a {
            color: #2980b9;
            text-decoration: none;
            font-weight: bold;
        }
        .channel-item a:hover {
            text-decoration: underline;
        }
        .channel-info {
            color: #7f8c8d;
            font-size: 0.9em;
            margin-left: 10px;
        }
    </style>
</head>
<body>
    <h1>Mattermost Archive</h1>
    <div class="channel-list">
"""

    for channel in sorted(channels, key=lambda c: c.get("display_name", "")):
        name = channel.get("name", "unknown")
        display_name = channel.get("display_name", name)
        message_count = channel.get("message_count", 0)

        html += f"""        <div class="channel-item">
            <a href="channels/{name}/index.html">#{display_name}</a>
            <span class="channel-info">({message_count} messages)</span>
        </div>
"""

    html += """    </div>
</body>
</html>"""

    return html

def archive_channel(auth_token, channel, base_url=None):
    """
    Archive a single channel incrementally.

    Returns:
        int: Number of new messages archived
    """
    base_url = base_url or MATTERMOST_URL
    channel_id = channel.get("id")
    channel_name = channel.get("name", "unknown")

    # Create channel directory
    channel_dir = ARCHIVE_DIR / "channels" / channel_name
    channel_dir.mkdir(parents=True, exist_ok=True)

    files_dir = channel_dir / "files"
    files_dir.mkdir(exist_ok=True)

    messages_file = channel_dir / "messages.json"
    last_post_file = channel_dir / ".last_archived_post"

    # Load existing messages
    existing_messages = []
    if messages_file.exists():
        try:
            existing_messages = json.loads(messages_file.read_text())
        except:
            existing_messages = []

    # Get last archived post ID
    last_post_id = None
    if last_post_file.exists():
        last_post_id = last_post_file.read_text().strip()

    # Fetch new posts
    new_posts = get_channel_posts(auth_token, channel_id, last_post_id, base_url)

    if not new_posts:
        return 0

    print(f"  Archiving {len(new_posts)} new messages from #{channel_name}")

    # Download files and enrich messages
    for post in new_posts:
        file_ids = post.get("file_ids", [])
        post["files"] = []

        if file_ids:
            for file_id in file_ids:
                file_info = get_file_info(auth_token, file_id, base_url)
                if file_info:
                    filename = file_info.get("name", f"{file_id}")
                    file_path = files_dir / f"{file_id}_{filename}"

                    if download_file(auth_token, file_id, file_path, base_url):
                        post["files"].append(file_info)

        # Get username for display
        user_id = post.get("user_id")
        if user_id:
            post["username"] = get_username(auth_token, user_id, base_url)

    # Append new messages
    all_messages = existing_messages + new_posts

    # Save updated messages.json
    messages_file.write_text(json.dumps(all_messages, indent=2))

    # Save last post ID
    if new_posts:
        last_post_file.write_text(new_posts[-1].get("id", ""))

    # Generate HTML
    html = generate_channel_html(channel_name, all_messages, files_dir)
    (channel_dir / "index.html").write_text(html)

    return len(new_posts)

def nightly_archive_task():
    """Main archive task - archives all channels incrementally."""
    print(f"\n=== Starting nightly archive at {datetime.datetime.now()} ===")

    if not ENABLE_NIGHTLY_ARCHIVE:
        print("Archive disabled via config")
        return

    # Authenticate
    token, user_id = mattermost_login()
    if not token:
        print("Failed to authenticate for archiving")
        return

    # Create archive directory
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    # Get all channels
    channels = get_all_channels(token)

    if not channels:
        print("No channels found to archive")
        return

    total_new_messages = 0

    # Archive each channel
    for channel in channels:
        try:
            new_count = archive_channel(token, channel)
            total_new_messages += new_count
            channel["message_count"] = new_count  # For index display
        except Exception as e:
            print(f"Error archiving channel {channel.get('name')}: {e}")

    # Generate main index
    html = generate_index_html(channels)
    (ARCHIVE_DIR / "index.html").write_text(html)

    print(f"=== Archive complete: {total_new_messages} new messages across {len(channels)} channels ===\n")

def schedule_nightly_archive():
    """Scheduler that runs archive at midnight and on startup."""
    # Run once on startup (incremental)
    print("Running initial archive on startup...")
    try:
        nightly_archive_task()
    except Exception as e:
        print(f"Error in startup archive: {e}")

    while True:
        # Calculate time until next midnight
        now = datetime.datetime.now()
        hour, minute = map(int, ARCHIVE_TIME.split(":"))
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

        # If we've passed today's time, schedule for tomorrow
        if now >= next_run:
            next_run += datetime.timedelta(days=1)

        wait_seconds = (next_run - now).total_seconds()
        print(f"Next archive scheduled for {next_run} (in {wait_seconds/3600:.1f} hours)")

        # Sleep until next run
        sleep(wait_seconds)

        # Run archive
        try:
            nightly_archive_task()
        except Exception as e:
            print(f"Error in nightly archive: {e}")

def render_weather_panel(city, cond, now_local_str):
    l1 = center(f"METEO {city.upper()}")
    l2 = center(now_local_str)
    temp = f"{cond['temp']}C"   # ASCII only
    wind = f"{wind_compass(cond['wind_dir'])} {cond['wind']} km/h"
    cloud = f"{cond['cloud']}% clouds"
    stats1 = pad(f"T: {temp}    Wind: {wind}")
    stats2 = pad(f"Precip: {cond['precip']:.1f} mm   {cloud}")
    icon = draw_icon(classify(cond))  # 10 lines
    lines = [l1, l2, stats1, stats2] + icon
    return "\n".join(lines[:HEIGHT])

def format_ascii_art(art_string):
    """
    Format any ASCII art string to fit WIDTH x HEIGHT.
    Centers horizontally and vertically.
    """
    raw = art_string.splitlines()
    # Normalize: ASCII-only, replace tabs with 4 spaces, keep leading spaces
    raw = [ascii_only(line).replace("\t", "    ") for line in raw]
    # Width adjust: center each line to WIDTH, cropping if too long
    norm = []
    for line in raw:
        if len(line) <= WIDTH:
            left = (WIDTH - len(line)) // 2
            right = WIDTH - len(line) - left
            norm.append(" " * left + line + " " * right)
        else:
            start = (len(line) - WIDTH) // 2
            norm.append(line[start:start+WIDTH])
    # Height adjust to exactly HEIGHT lines: vertical center
    if len(norm) < HEIGHT:
        pad_top = (HEIGHT - len(norm)) // 2
        pad_bot = HEIGHT - len(norm) - pad_top
        norm = ([" " * WIDTH] * pad_top) + norm + ([" " * WIDTH] * pad_bot)
    elif len(norm) > HEIGHT:
        start = (len(norm) - HEIGHT) // 2
        norm = norm[start:start+HEIGHT]
    return norm

def render_ascii_art_panel(art_index):
    """Render ASCII art from the list by index."""
    if 0 <= art_index < len(ASCII_ART_LIST):
        return "\n".join(format_ascii_art(ASCII_ART_LIST[art_index]))
    else:
        # Fallback to empty panel
        return "\n".join([" " * WIDTH for _ in range(HEIGHT)])

def render_alert_panel(show_text=True):
    """
    Display blinking ALERT panel.
    Alternates between ALERT text and full black screen.

    Args:
        show_text: If True, show ALERT text. If False, show black (empty) screen.
    """
    if show_text:
        lines = [
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            center("ALERT"),
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
            " " * WIDTH,
        ]
    else:
        # Full black screen (all spaces)
        lines = [" " * WIDTH for _ in range(HEIGHT)]

    return "\n".join(lines[:HEIGHT])

def wrap_text(text, width, indent=0):
    """Wrap text to fit width with optional indent."""
    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        # Test if adding this word would exceed width
        test_line = current_line + (" " if current_line else "") + word
        if len(test_line) + indent <= width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word

    if current_line:
        lines.append(current_line)

    return lines

def render_message_panel(username, message):
    """
    Display Mattermost message with username on first line,
    then indented message text.
    """
    lines = []

    # Line 1: Username
    username_display = ascii_only(username)[:WIDTH]
    lines.append(pad(username_display))

    # Line 2 onwards: Message with indentation (4 spaces)
    indent = 4
    message_ascii = ascii_only(message)

    # Wrap message text to fit with indent
    wrapped = wrap_text(message_ascii, WIDTH - indent)

    for msg_line in wrapped:
        lines.append(pad(" " * indent + msg_line))
        if len(lines) >= HEIGHT:
            break

    # Pad to HEIGHT
    while len(lines) < HEIGHT:
        lines.append(" " * WIDTH)

    return "\n".join(lines[:HEIGHT])

def writer_loop():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    last_weather_fetch = 0.0
    last_message_check = 0.0
    cond = {
        "temp": 0, "precip": 0.0, "rain": 0.0, "snow": 0.0,
        "cloud": 0, "wind": 0, "wind_dir": 0
    }

    # Message display state - LOAD from file to persist across restarts
    last_displayed_message_id = load_last_message_id()
    current_message = None
    message_display_start = 0.0
    showing_alert = False
    alert_start = 0.0

    # Normal rotation state
    current_panel_start = 0.0
    current_panel_choice = None  # Will be randomly chosen

    # Mattermost authentication
    mm_token = None
    mm_user_id = None
    if MATTERMOST_LOGIN and MATTERMOST_PASSWORD and MATTERMOST_CHANNEL_ID:
        try:
            mm_token, mm_user_id = mattermost_login()
            if mm_token:
                print("Mattermost integration enabled")
                if last_displayed_message_id:
                    print(f"Will skip messages up to: {last_displayed_message_id[:8]}...")
        except Exception as e:
            print(f"Mattermost login failed: {e}")

    while True:
        now_ts = time()
        panel = None

        # Always refresh weather data periodically (moved here to ensure we have data)
        if now_ts - last_weather_fetch > WEATHER_REFRESH_SECONDS:
            cond = fetch_weather()
            last_weather_fetch = now_ts

        try:
            # === Check for new messages every minute ===
            if mm_token and MATTERMOST_CHANNEL_ID:
                if now_ts - last_message_check > MESSAGE_CHECK_SECONDS:
                    latest = fetch_latest_message(mm_token, MATTERMOST_CHANNEL_ID)
                    last_message_check = now_ts

                    # Check if this is a NEW message (different from last displayed)
                    if latest and latest["id"] != last_displayed_message_id:
                        # New message detected!
                        username = get_username(mm_token, latest["username"])
                        current_message = {
                            "username": username,
                            "message": latest["message"]
                        }
                        last_displayed_message_id = latest["id"]
                        # SAVE to file so we don't re-show it after restart
                        save_last_message_id(latest["id"])
                        showing_alert = True
                        alert_start = now_ts
                        print(f"NEW message from {username}: {latest['message'][:30]}...")

            # === Display Logic ===

            # Priority 1: Show ALERT briefly when new message arrives
            if showing_alert:
                elapsed = now_ts - alert_start
                if elapsed < ALERT_BLINK_DURATION:
                    # Show static ALERT text
                    panel = render_alert_panel(show_text=True)
                else:
                    # Alert period over, start showing message
                    showing_alert = False
                    message_display_start = now_ts
                    # Show message immediately
                    panel = render_message_panel(
                        current_message["username"],
                        current_message["message"]
                    )

            # Priority 2: Show message if within 15-minute display window
            elif current_message and (now_ts - message_display_start < MESSAGE_DISPLAY_SECONDS):
                panel = render_message_panel(
                    current_message["username"],
                    current_message["message"]
                )

            # Priority 3: Normal rotation - randomly choose panel every 15 minutes
            else:
                # Clear current message after display period
                if current_message and now_ts - message_display_start >= MESSAGE_DISPLAY_SECONDS:
                    current_message = None
                    current_panel_choice = None  # Force new random choice
                    print("Message display period ended, returning to normal rotation")

                # Check if we need to pick a new panel (every 15 minutes)
                if current_panel_choice is None or (now_ts - current_panel_start > NORMAL_ROTATION_SECONDS):
                    # Randomly choose: 0=weather, 1+ = ASCII art from list
                    # Total choices = 1 (weather) + len(ASCII_ART_LIST) (ASCII art pieces)
                    total_choices = 1 + len(ASCII_ART_LIST)
                    current_panel_choice = random.randint(0, total_choices - 1)
                    current_panel_start = now_ts

                    if current_panel_choice == 0:
                        print(f"Normal rotation: displaying weather for 15 minutes")
                    else:
                        art_index = current_panel_choice - 1
                        print(f"Normal rotation: displaying ASCII art #{art_index + 1} for 15 minutes")

                # Render the chosen panel
                ts = datetime.datetime.now().strftime("%d/%m %H:%M")
                if current_panel_choice == 0:
                    panel = render_weather_panel(CITY, cond, ts)
                else:
                    # ASCII art from list (index = current_panel_choice - 1)
                    art_index = current_panel_choice - 1
                    panel = render_ascii_art_panel(art_index)

            # === Write panel to file ===
            # Ensure panel is always set - if None, use default weather panel
            if panel is None:
                print("Warning: panel is None, using default weather display")
                ts = datetime.datetime.now().strftime("%d/%m %H:%M")
                panel = render_weather_panel(CITY, cond, ts)

            # Ensure exactly WIDTH x HEIGHT and ASCII-only
            lines = panel.splitlines()
            lines = [pad(line) for line in lines[:HEIGHT]]
            if len(lines) < HEIGHT:
                lines += [" " * WIDTH] * (HEIGHT - len(lines))
            FILE.write_text("\n".join(lines) + "\n")

        except Exception as e:
            # Minimal ASCII fallback
            print(f"Error in writer_loop: {e}")
            fallback = [
                center(f"METEO {CITY.upper()}"),
                center("Data unavailable"),
                pad("T: --C    Wind: -- km/h"),
                pad("Precip: --.- mm   --% clouds"),
            ] + [" " * WIDTH for _ in range(10)]
            FILE.write_text("\n".join(fallback[:HEIGHT]) + "\n")

        # Minitel refreshes every second
        sleep(REFRESH_INTERVAL_SECONDS)

if __name__ == "__main__":
    # Start background writer
    Thread(target=writer_loop, daemon=True).start()

    # Start nightly archive scheduler (if enabled)
    if ENABLE_NIGHTLY_ARCHIVE:
        Thread(target=schedule_nightly_archive, daemon=True).start()
        print(f"Archive enabled: will archive at {ARCHIVE_TIME} to {ARCHIVE_DIR}")

    # Serve DATA_DIR with secure handler (blocks access to .hidden files)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    os.chdir(DATA_DIR)
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), SecureHTTPRequestHandler)
    print(f"Writing to {FILE.resolve()} and serving {DATA_DIR} on http://0.0.0.0:{PORT}")
    print("Security: Hidden files (starting with '.') are blocked from HTTP access")
    httpd.serve_forever()




