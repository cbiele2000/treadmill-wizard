#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v cargo >/dev/null 2>&1; then
  if [ -f "$HOME/.cargo/env" ]; then source "$HOME/.cargo/env"; fi
fi
if ! command -v cargo >/dev/null 2>&1; then
  echo 'Zainstaluj Rust: https://rust-lang.org/install'; exit 1
fi
cargo build --release --locked
bundle="$PWD/dist/Treadmill Wizard.app"
mkdir -p "$bundle/Contents/MacOS" "$bundle/Contents/Resources"
cp "${CARGO_TARGET_DIR:-target}/release/gymtek" "$bundle/Contents/MacOS/gymtek"
cp assets/Gymtek.icns "$bundle/Contents/Resources/Gymtek.icns"
cp macos/Info.plist "$bundle/Contents/Info.plist"
codesign --force --deep --sign - "$bundle"
echo "Gotowe: $bundle"
echo "Uruchom: open \"$bundle\""
