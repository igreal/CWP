#!/bin/bash
# Monta CWP.app desde las fuentes Swift.
# swift-package de este CLT está roto (dyld): se compila directo con swiftc.
# SDKROOT: el SDK 27.0 no lo entiende swiftlang 6.3.3 → usar uno ≤26.
set -euo pipefail
cd "$(dirname "$0")/.."

SDKROOT="${SDKROOT:-/Library/Developer/CommandLineTools/SDKs/MacOSX26.sdk}"
mkdir -p .build
SDKROOT="$SDKROOT" swiftc -parse-as-library $(find Sources -name '*.swift' | tr '\n' ' ') \
  -o .build/CWPApp -framework WebKit -framework Charts -O

APP=dist/CWP.app
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "$APP/Contents/Runtime"
cp .build/CWPApp "$APP/Contents/MacOS/CWPApp"

# Runtime embebido (fase 1): copiar si existen en native/runtime/
for d in postgres redis python; do
  [ -d "runtime/$d" ] && cp -RL "runtime/$d" "$APP/Contents/Runtime/$d"
done
# app/ contiene symlinks selectivos (backend, mcp-servers, paquetes) → copiar contenido
[ -d "runtime/app" ] && mkdir -p "$APP/Contents/Runtime/app" && \
  cp -RL runtime/app/ "$APP/Contents/Runtime/app/"

cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key><string>CWPApp</string>
  <key>CFBundleIdentifier</key><string>com.cognitionworkers.cwp</string>
  <key>CFBundleName</key><string>CWP</string>
  <key>CFBundleVersion</key><string>0.1.0</string>
  <key>CFBundleShortVersionString</key><string>0.1.0</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>LSUIElement</key><true/>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

codesign --force --deep --sign - "$APP" 2>/dev/null || true

echo "✔ $APP ($(du -sh "$APP" | cut -f1))"
echo "  Ábrelo con: open $APP"
