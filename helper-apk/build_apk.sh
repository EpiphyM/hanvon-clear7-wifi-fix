#!/usr/bin/env bash
set -euo pipefail

# Build Clear7WiFiHelper.apk
SDK="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
BT="${ANDROID_BUILD_TOOLS:-$SDK/build-tools/34.0.0}"
ANDROID_JAR="${ANDROID_JAR:-$SDK/platforms/android-34/android.jar}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD="$SCRIPT_DIR/build"
rm -rf "$BUILD"
mkdir -p "$BUILD/classes" "$BUILD/dex"

"$BT/aapt2" link -o "$BUILD/unaligned.apk" \
  -I "$ANDROID_JAR" \
  --manifest "$SCRIPT_DIR/AndroidManifest.xml" \
  --min-sdk-version 29 \
  --target-sdk-version 34 \
  --auto-add-overlay

javac -source 8 -target 8 -classpath "$ANDROID_JAR" -d "$BUILD/classes" \
  "$SCRIPT_DIR/src/com/hanvon/wifihelper/MainActivity.java"

"$BT/d8" --min-api 29 --lib "$ANDROID_JAR" --output "$BUILD/dex" \
  "$BUILD/classes/com/hanvon/wifihelper/"*.class

(cd "$BUILD/dex" && zip -q "$BUILD/unaligned.apk" classes.dex)
"$BT/zipalign" -f -p 4 "$BUILD/unaligned.apk" "$BUILD/aligned.apk"

KEYSTORE="$BUILD/temp_debug.keystore"
keytool -genkeypair -keystore "$KEYSTORE" -storepass android -keypass android \
  -alias helperkey -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Clear7WiFiHelper,O=OpenSource,C=CN" >/dev/null 2>&1

mkdir -p "$SCRIPT_DIR/../releases"
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
  --out "$SCRIPT_DIR/../releases/Clear7WiFiHelper.apk" "$BUILD/aligned.apk"

echo "Built: $SCRIPT_DIR/../releases/Clear7WiFiHelper.apk"
ls -lh "$SCRIPT_DIR/../releases/Clear7WiFiHelper.apk"
