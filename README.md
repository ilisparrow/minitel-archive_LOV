# Minitel Weather Display

A Python-based weather display service that outputs formatted ASCII weather data to a file and serves it over HTTP. Designed for 36x14 character displays, alternating between weather information and custom ASCII art.

## Features

- Real-time weather data from Open-Meteo API
- ASCII-only output (no accented characters or Unicode)
- Fixed 36 columns x 14 lines display format
- HTTP server to serve the generated content
- Configurable location (default: Lyon, France)
- Simple ASCII weather icons (sun, cloud, rain, snow, partly cloudy)
- **Smart Mattermost integration**:
  - Checks for new messages every minute
  - Shows blinking ALERT screen when new message arrives (15 seconds)
  - Displays message for 15 minutes with username and indented text
  - Returns to normal rotation after display period
- **Random panel rotation**: Every 15 minutes, randomly shows Weather, Logo, or ASCII Art
- **Nightly channel archiving**:
  - Archives all Mattermost channels incrementally
  - Runs at midnight and on startup
  - Downloads messages and file attachments (images, documents)
  - Generates browsable HTML interface with embedded images
  - Incremental updates (only new messages since last run)

## Requirements

- Python 3.7+
- See `requirements.txt` for dependencies

## Configuration

Configuration is done via environment variables or a `.env` file:

### Server Settings
- `PORT`: HTTP server port (default: 8002)
- `DATA_DIR`: Directory to write output file (default: /data)

### Location Settings
- `CITY`: City name for display (default: Lyon)
- `LAT`: Latitude (default: 45.7640 for Lyon)
- `LON`: Longitude (default: 4.8357 for Lyon)
- `TZ`: Timezone (default: Europe/Paris)

### Timing Settings
- `NORMAL_ROTATION_SECONDS`: How long to show each panel in normal rotation (default: 900 = 15 minutes)
- `WEATHER_REFRESH_SECONDS`: Seconds between weather API calls (default: 60)

### Mattermost Integration
- `login`: Mattermost username
- `password`: Mattermost password
- `MATTERMOST_URL`: Mattermost server URL (default: https://framateam.org)
- `MATTERMOST_CHANNEL_ID`: Channel ID to monitor for messages

### Message Display Timings
- `MESSAGE_DISPLAY_SECONDS`: How long to show a message (default: 900 = 15 minutes)
- `ALERT_BLINK_DURATION`: How long to blink ALERT screen (default: 15 seconds)
- `MESSAGE_CHECK_SECONDS`: How often to check for new messages (default: 60 = 1 minute)

### Archive Settings
- `ENABLE_NIGHTLY_ARCHIVE`: Enable/disable archiving (default: true)
- `ARCHIVE_DIR`: Where to store archives (default: /data/archive)
- `ARCHIVE_TIME`: Time to run nightly archive in HH:MM format (default: 00:00)

## Installation

### Local Development

```bash
pip install -r requirements.txt
```

### Docker Deployment

Use the included [deploy.sh](deploy.sh) script to deploy to a remote server:

```bash
./deploy.sh
```

This will:
1. Copy all necessary files to the remote server
2. Build a Docker image with all dependencies
3. Deploy and run the container

## Usage

```bash
python server_writer.py
```

### How It Works

The Python script runs continuously and:
1. **Writes to file**: Updates `/data/hello_world.txt` every second with the current display
2. **HTTP server**: Serves the file so the Minitel can fetch it via HTTP
3. **The Minitel**: Reads the `.txt` file and displays it (the Minitel doesn't run any code)

The service will:
1. In normal mode: Display a randomly chosen panel (Weather, Logo, or ASCII Art) for 15 minutes
2. Check for new Mattermost messages every minute
3. When messages arrive: Show blinking ALERT (15s) → Message (15min) → Return to normal rotation
4. Track displayed messages across restarts (won't re-show the same message)

Access the output at: `http://localhost:8002/hello_world.txt`

## Mattermost Integration

The service automatically monitors a Mattermost channel for new messages. When enabled:

1. **Smart Detection**: Checks for new messages every minute (configurable)
2. **No Unread Dependency**: Uses latest message ID tracking instead of unread status
3. **Token Persistence**: Saves authentication token to avoid repeated logins (cached for 7 days)
4. **Blinking ALERT**: When new message arrives, shows blinking screen alternating between "ALERT" and black for 15 seconds
5. **Message Display**: Shows the message for 15 minutes with:
   - Username on the first line
   - Message text indented (4 spaces) on subsequent lines
   - Automatic text wrapping to fit 36-column display
6. **Normal Rotation**: After 15 minutes, returns to random rotation (Weather, Logo, or ASCII Art)

### How to Get Channel ID

You can find the channel ID from the Mattermost URL or API. For example, in your curl command:
```
/channels/udg8jopxqt8ujcc8gu4y7xedfc/posts/unread
```
The channel ID is `udg8jopxqt8ujcc8gu4y7xedfc`

### Manual API Usage

You can also use the Mattermost functions directly:

```python
from server_writer import mattermost_login, fetch_latest_message, get_username

# Login and get token
token, user_id = mattermost_login()

# Fetch latest message from a channel
message = fetch_latest_message(token, channel_id)

# Get username from user ID
username = get_username(token, user_id)
```

## Output Format

The output is exactly 36 characters wide by 14 lines tall. The display rotates between different panels:

### Normal Rotation (when no messages)
Every 15 minutes, randomly displays ONE of:

1. **Weather Panel**
   - City name and current time
   - Temperature and wind information
   - Precipitation and cloud coverage
   - ASCII weather icon (10 lines)

2. **Logo Panel**
   - Custom ASCII art (configurable in the code)

3. **ASCII Art Panel**
   - Heart/love design embedded in code

The panel is chosen randomly and stays for the full 15 minutes.

### Message Display (when new message arrives)
1. **Blinking ALERT Panel** (15 seconds)
   - Alternates every second between:
     - "ALERT" text (centered)
     - Full black screen (empty)

2. **Message Panel** (15 minutes)
   - Username on first line
   - Message text indented on following lines
   - Auto-wrapped to fit display
   - Refreshes every second (Minitel refresh rate)

## Channel Archiving

The service automatically archives all Mattermost channels you have access to.

### How It Works

1. **Runs on startup**: Archives any new messages since last run
2. **Runs nightly**: At configured time (default midnight)
3. **Incremental**: Only downloads new messages and files
4. **Preserves everything**: Messages, images, documents, all metadata

### Archive Structure

```
/data/archive/
  ├── index.html                    # Main page listing all channels
  └── channels/
      ├── general/
      │   ├── index.html            # Browsable conversation
      │   ├── messages.json         # Full message data
      │   ├── .last_archived_post   # Tracking file
      │   └── files/
      │       ├── abc123_image.png
      │       └── def456_doc.pdf
      ├── random/
      │   └── ...
```

### Accessing Archives

1. Open `http://localhost:8002/archive/index.html` in a browser
2. Click on any channel to view its conversation
3. Images are displayed inline, files are downloadable
4. Clean, minimal styling for easy reading

### Features

- **Incremental updates**: Only new content is downloaded
- **Image display**: Images shown inline in the HTML
- **File downloads**: Documents available as download links
- **Full history**: All messages preserved in JSON format
- **Search-friendly**: Simple HTML structure, easy to search/grep
- **No duplicates**: Tracks last archived post per channel

## Customization

### Change the ASCII Logo
Edit the `LOGO_ART` variable in [server_writer.py](server_writer.py) (lines 39-55) with your own ASCII art. The code will automatically center and crop it to fit the 36x14 display.

### Add Different Weather Icons
Modify the `draw_icon()` function in [server_writer.py](server_writer.py) (lines 73-142) to customize weather icons.

## API Data Source

Weather data is provided by [Open-Meteo](https://open-meteo.com/), a free weather API that requires no authentication.

## License

This project is open source.
