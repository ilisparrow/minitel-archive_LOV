# Mattermost Archive Feature

## Quick Start

The service automatically archives all Mattermost channels incrementally.

**Access**: `http://localhost:8002/archive/index.html`

## How It Works

- **Runs on startup**: Archives new messages since last run
- **Runs at midnight**: Scheduled nightly archive
- **Incremental only**: Only downloads new content
- **All channels**: Archives everything you have access to

## Configuration (.env)

```bash
ENABLE_NIGHTLY_ARCHIVE=true
ARCHIVE_DIR=/data/archive
ARCHIVE_TIME=00:00
```

## Archive Structure

```
/data/archive/
  ├── index.html                    # Main page - list of channels
  └── channels/
      ├── channel-name/
      │   ├── index.html            # Conversation view
      │   ├── messages.json         # All messages (JSON)
      │   ├── .last_archived_post   # Last archived message ID
      │   └── files/                # Downloaded images/files
```

## Features

- ✅ Messages with timestamps and usernames
- ✅ Images displayed inline in HTML
- ✅ Files available for download
- ✅ Full JSON export for searching/processing
- ✅ Clean, minimal HTML interface
- ✅ No duplicates (tracks last archived post)

## API Endpoints Used

- `GET /api/v4/users/me/teams` - Get teams
- `GET /api/v4/teams/{id}/channels` - Get channels
- `GET /api/v4/channels/{id}/posts` - Get messages
- `GET /api/v4/files/{id}` - Download files
- `GET /api/v4/users/{id}` - Get usernames

## Troubleshooting

**No channels appearing?**
- Check Mattermost credentials in `.env`
- Ensure account has channel access

**Archive not running?**
- Check `ENABLE_NIGHTLY_ARCHIVE=true` in `.env`
- View logs for error messages

**Files not downloading?**
- Large files may timeout (increase timeout if needed)
- Check network connection to Mattermost server
