#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
sdk=${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Android/Sdk}}
a=${ANDROID_JAR:-}
t=${BUILD_TOOLS_DIR:-}
if [[ -z "$a" && -d "$sdk/platforms" ]]; then
    a=$(find "$sdk/platforms" -maxdepth 2 -name android.jar | sort -V | tail -n 1 || true)
fi
if [[ -z "$t" && -d "$sdk/build-tools" ]]; then
    t=$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -n 1 || true)
fi
out=${BUILD_DIR:-out}
[[ -n "$a" && -f "$a" ]] || { echo "Missing Android platform (set ANDROID_SDK_ROOT or ANDROID_JAR)" >&2; exit 1; }
for tool in d8 aapt2 zipalign apksigner; do
    [[ -n "$t" && -x "$t/$tool" ]] || { echo "Missing build tool: $t/$tool (set ANDROID_SDK_ROOT or BUILD_TOOLS_DIR)" >&2; exit 1; }
done
mkdir -p "$out"
# A fresh compilation prevents deleted Java classes surviving an incremental build.
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/classes" "$work/dex"
javac --release 11 -cp "$a" -d "$work/classes" Main.java
"$t/d8" --lib "$a" --min-api 29 --output "$work/dex" "$work/classes/org/example/trepart/"*.class
"$t/aapt2" link -I "$a" --manifest AndroidManifest.xml -o "$work/base.apk"
zip -qj "$work/base.apk" "$work/dex/classes.dex"
"$t/zipalign" -f -p 4 "$work/base.apk" "$work/aligned.apk"
# This is a newly generated LOCAL DEBUG key, never a distribution identity.
if [[ ! -f "$out/debug-signing.p12" ]]; then
    keytool -genkeypair -keystore "$out/debug-signing.p12" -storepass android -keypass android -alias local-debug -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=Local Debug'
fi
"$t/apksigner" sign --ks "$out/debug-signing.p12" --ks-pass pass:android --out "$out/Trepart-debug.apk" "$work/aligned.apk"
"$t/apksigner" verify "$out/Trepart-debug.apk"
echo "Built: $out/Trepart-debug.apk"
