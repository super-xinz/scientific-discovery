#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
dest="$HOME/Desktop/F-Scientist.app"
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
app="$build/F-Scientist.app"
mkdir -p "$app/Contents/"{MacOS,Resources} "$build/AppIcon.iconset"
printf '%s\n' "$ROOT" > "$app/Contents/Resources/project.txt"
swiftc -O desktop/main.swift -o "$app/Contents/MacOS/F-Scientist"
swift desktop/icon.swift "$build/AppIcon.iconset"
iconutil -c icns "$build/AppIcon.iconset" -o "$app/Contents/Resources/AppIcon.icns"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.fscientist.desktop</string>
<key>CFBundleName</key><string>F-Scientist</string>
<key>CFBundleExecutable</key><string>F-Scientist</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>0.2.0</string>
<key>CFBundleDevelopmentRegion</key><string>zh_CN</string>
<key>NSDocumentsFolderUsageDescription</key><string>读取本机 F-Scientist 项目，启动科研工具并保存实验记录。</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [[ -e "$dest" ]]; then
  if [[ "$(cat "$dest/Contents/Resources/project.txt" 2>/dev/null || true)" != "$ROOT" ]] &&
     [[ "$(osadecompile "$dest" 2>/dev/null || true)" != "do shell script \"/bin/bash $ROOT/scripts/studio.sh\"" ]]; then
    echo "桌面已有其他来源的同名软件，已保留。" >&2
    exit 1
  fi
  mkdir -p "$ROOT/.runtime/studio/backups"
  mv "$dest" "$ROOT/.runtime/studio/backups/$(date +%Y%m%d-%H%M%S)-$$.app"
fi
mv "$app" "$dest"
echo "$dest"
