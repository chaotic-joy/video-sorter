#!/bin/bash
# Builds "/Applications/More Sort.app": a launcher that runs server.py from this folder.
# Re-run after moving this folder or changing Python installs.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$(command -v python3)"
APP="/Applications/More Sort.app"

mkdir -p "$APP/Contents/MacOS"
rm -f "$APP/Contents/MacOS/"*
cat > "$APP/Contents/MacOS/more-sort" <<EOF
#!/bin/bash
# Starts the server in the background (or, if it's already running, server.py just
# reopens the page) and exits, so every click on the app works.
cd "$DIR" || exit 1
nohup "$PY" server.py >> "$DIR/server.log" 2>&1 &
EOF
chmod +x "$APP/Contents/MacOS/more-sort"

cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>More Sort</string>
  <key>CFBundleDisplayName</key><string>More Sort</string>
  <key>CFBundleIdentifier</key><string>local.video-reviewer</string>
  <key>CFBundleExecutable</key><string>more-sort</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>2</string>
  <key>CFBundleShortVersionString</key><string>2</string>
  <key>LSUIElement</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>More Sort uses Finder to move videos to the Trash and to show the folder picker.</string>
</dict>
</plist>
EOF

"$DIR/icon/make_icon.sh"
echo "Installed $APP"
