#!/usr/bin/env python3
"""
Test script for Mattermost integration.
Run this to verify your Mattermost credentials and channel ID are working.
"""

from server_writer import (
    mattermost_login,
    fetch_latest_message,
    get_username,
    get_mattermost_channels,
    render_message_panel,
    render_warning_panel,
    MATTERMOST_CHANNEL_ID
)

def main():
    print("=" * 50)
    print("Mattermost Integration Test")
    print("=" * 50)

    # Test login
    print("\n1. Testing login...")
    token, user_id = mattermost_login()

    if not token:
        print("❌ Login failed. Check your credentials in .env")
        return

    print(f"✓ Login successful! User ID: {user_id}")

    # Test channel listing
    print("\n2. Fetching your channels...")
    channels = get_mattermost_channels(token, user_id)

    if channels:
        print(f"✓ Found {len(channels)} channels:")
        for ch in channels[:5]:  # Show first 5
            print(f"   - {ch.get('display_name', 'N/A')} (ID: {ch.get('id', 'N/A')})")
        if len(channels) > 5:
            print(f"   ... and {len(channels) - 5} more")

    # Test fetching latest message
    if MATTERMOST_CHANNEL_ID:
        print(f"\n3. Fetching latest message from channel {MATTERMOST_CHANNEL_ID}...")
        message = fetch_latest_message(token, MATTERMOST_CHANNEL_ID)

        if message:
            username = get_username(token, message["username"])
            print(f"✓ Latest message found:")
            print(f"   From: {username}")
            print(f"   ID: {message['id']}")
            print(f"   Text: {message['message'][:50]}...")

            # Test rendering
            print("\n4. Testing message panel rendering...")
            panel = render_message_panel(username, message['message'])
            print("─" * 36)
            print(panel)
            print("─" * 36)

            print("\n5. Testing warning panel rendering...")
            warning = render_warning_panel()
            print("─" * 36)
            print(warning)
            print("─" * 36)
        else:
            print("❌ No messages found in channel")
    else:
        print("\n3. ⚠ MATTERMOST_CHANNEL_ID not set in .env")
        print("   Set MATTERMOST_CHANNEL_ID to test message fetching")

    print("\n" + "=" * 50)
    print("Test complete!")
    print("=" * 50)

if __name__ == "__main__":
    main()
