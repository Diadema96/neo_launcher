#!/bin/bash
# ─────────────────────────────────────────────────────────────
#  J Launcher — Wake from Sleep installer
#  Runs launcher automatically when Mac wakes from sleep
# ─────────────────────────────────────────────────────────────

set -e

PLIST_NAME="com.jlauncher.wake.plist"
LAUNCH_AGENTS="$HOME/Library/LaunchAgents"
SCRIPT_DIR="/Users/diadema/neo_launcher"
LOG_DIR="$SCRIPT_DIR/logs"

echo ""
echo "Installing J Launcher (Wake from Sleep mode)..."
echo ""

# 1. Create logs folder
mkdir -p "$LOG_DIR"
echo "  ✓  Log folder ready: $LOG_DIR"

# 2. Copy plist to LaunchAgents
mkdir -p "$LAUNCH_AGENTS"
cp "$PLIST_NAME" "$LAUNCH_AGENTS/$PLIST_NAME"
echo "  ✓  Service file installed"

# 3. Load the service
launchctl unload "$LAUNCH_AGENTS/$PLIST_NAME" 2>/dev/null || true
launchctl load   "$LAUNCH_AGENTS/$PLIST_NAME"
echo "  ✓  Service loaded"

echo ""
echo "  ✅ J Launcher will now run automatically when your Mac wakes from sleep!"
echo ""
echo "  How it works:"
echo "    • When you wake your Mac, launcher starts listening"
echo "    • Say 'J' and clap twice to launch apps"
echo "    • Mic automatically deactivates after launch (privacy mode)"
echo "    • If you don't use it within 5 minutes, it auto-shuts down"
echo ""
echo "  Useful commands:"
echo "    View logs    : tail -f $LOG_DIR/jlauncher.log"
echo "    Stop service : launchctl unload ~/Library/LaunchAgents/$PLIST_NAME"
echo "    Start service: launchctl load   ~/Library/LaunchAgents/$PLIST_NAME"
echo ""
