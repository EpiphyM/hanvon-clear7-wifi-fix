#!/usr/bin/env bash
set -euo pipefail

# Build Clear7WifiFix.zip (Magisk RRO module)
# Usage: ./build_module.sh /path/to/ServiceWifiResources.apk

WIFI_RES_APK="${1:-}"
if [ -z "$WIFI_RES_APK" ] || [ ! -f "$WIFI_RES_APK" ]; then
  echo "Usage: $0 /path/to/ServiceWifiResources.apk"
  echo "Tip: Pull it from device with:"
  echo '  adb pull "$(adb shell pm path com.android.wifi.resources | sed s/package:// | tr -d "\r")" ./ServiceWifiResources.apk'
  exit 1
fi

SDK="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
BT="${ANDROID_BUILD_TOOLS:-$SDK/build-tools/34.0.0}"
ANDROID_JAR="${ANDROID_JAR:-$SDK/platforms/android-34/android.jar}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$SCRIPT_DIR/out"
STAGE="$OUT/module_stage"
rm -rf "$OUT"
mkdir -p "$OUT" "$STAGE/system/product/overlay"

cp -R "$SCRIPT_DIR/module/"* "$STAGE/"

"$BT/aapt2" compile "$SCRIPT_DIR/rro/res/values/bools.xml" -o "$OUT/"
"$BT/aapt2" link -o "$OUT/unaligned.apk" \
  -I "$ANDROID_JAR" \
  -I "$WIFI_RES_APK" \
  --manifest "$SCRIPT_DIR/rro/AndroidManifest.xml" \
  --min-sdk-version 34 \
  --target-sdk-version 34 \
  "$OUT/values_bools.arsc.flat"

"$BT/zipalign" -f -p 4 "$OUT/unaligned.apk" "$OUT/aligned.apk"

KEYSTORE="$OUT/temp_debug.keystore"
keytool -genkeypair -keystore "$KEYSTORE" -storepass android -keypass android \
  -alias overlaykey -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Clear7WifiFix,O=OpenSource,C=CN" >/dev/null 2>&1

"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
  --out "$STAGE/system/product/overlay/Clear7WifiFixOverlay.apk" "$OUT/aligned.apk"

mkdir -p "$SCRIPT_DIR/../releases"
rm -f "$SCRIPT_DIR/../releases/Clear7WifiFix.zip"
(cd "$STAGE" && zip -r -q "$SCRIPT_DIR/../releases/Clear7WifiFix.zip" .)

echo "Built: $SCRIPT_DIR/../releases/Clear7WifiFix.zip"
ls -lh "$SCRIPT_DIR/../releases/Clear7WifiFix.zip"
