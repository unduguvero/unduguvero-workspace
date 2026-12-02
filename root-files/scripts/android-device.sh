#!/usr/bin/env bash
# Physical Android helper. Safe by default: never uninstalls or resets the handset.
# Supports USB and wireless mDNS serial identifiers, including whitespace and parentheses.
set -Eeuo pipefail
umask 077
fail(){ printf '[android:error] %s\n' "$*" >&2; exit 1; }
log(){ printf '[android] %s\n' "$*"; }
need(){ command -v "$1" >/dev/null 2>&1 || fail "Missing $1"; }
find_workspace_root(){
  if [[ -n "${UVSE_WORKSPACE_ROOT:-}" ]]; then
    [[ -f "$UVSE_WORKSPACE_ROOT/uvse-mobile/package.json" && -f "$UVSE_WORKSPACE_ROOT/uvse-api/pyproject.toml" ]] ||
      fail "UVSE_WORKSPACE_ROOT is not an Undugu Vero workspace: $UVSE_WORKSPACE_ROOT"
    (cd -- "$UVSE_WORKSPACE_ROOT" && pwd -P)
    return
  fi
  local dir
  dir="$(pwd -P)"
  while :; do
    if [[ -f "$dir/uvse-mobile/package.json" && -f "$dir/uvse-api/pyproject.toml" ]]; then
      printf '%s' "$dir"
      return
    fi
    [[ "$dir" == / ]] && break
    dir="$(dirname -- "$dir")"
  done
  fail 'Run from inside the Undugu Vero workspace or set UVSE_WORKSPACE_ROOT.'
}
ROOT="$(find_workspace_root)"
MOBILE="$ROOT/uvse-mobile"
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/unduguvero/android"
NODE_VERSION="$(tr -d '\r\n' < "$MOBILE/.nvmrc")"
node24(){
  if command -v fnm >/dev/null; then eval "$(fnm env --shell bash)"; fnm use "$NODE_VERSION" >/dev/null || fail "Install Node $NODE_VERSION via fnm first"; fi
  need node; need corepack
  [[ "$(node -p 'process.versions.node')" == "$NODE_VERSION" ]] || fail "Node $NODE_VERSION required"
  [[ "$(corepack pnpm --version)" == '12.21.0' ]] || fail 'pnpm 12.21.0 required'
}
serial(){
  need adb
  adb start-server >/dev/null
  local selected line candidate
  local -a all=() usb=()
  if [[ -n "${ANDROID_SERIAL:-}" ]]; then
    selected="$ANDROID_SERIAL"
  else
    # adb devices -l separates the state with whitespace, but wireless mDNS
    # service instance names can themselves contain spaces, e.g. " (2)".
    # Do NOT parse device rows with awk '$1/$2': it truncates valid serials.
    while IFS= read -r line; do
      if [[ "$line" =~ ^(.+)[[:space:]]+device([[:space:]]|$) ]]; then
        candidate="${BASH_REMATCH[1]}"
        all+=("$candidate")
        [[ "$line" == *'usb:'* ]] && usb+=("$candidate")
      fi
    done < <(adb devices -l)
    if ((${#all[@]} == 0)); then
      adb devices -l >&2 || true
      fail 'No authorized ADB transport. For Wi-Fi, ensure Wireless debugging is enabled and adb connect HOST:PORT is active; USB requires debugging authorization.'
    fi
    if ((${#usb[@]} == 1)); then
      selected="${usb[0]}"
    elif ((${#all[@]} == 1)); then
      selected="${all[0]}"
    else
      adb devices -l >&2
      fail 'Multiple authorized ADB transports. Set ANDROID_SERIAL to the complete serial shown by adb devices -l.'
    fi
  fi
  [[ "$(adb -s "$selected" get-state 2>/dev/null)" == 'device' ]] ||
    fail "Device '$selected' unavailable/unauthorized. Verify with: adb -s \"$selected\" get-state"
  printf '%s' "$selected"
}

reverse(){
  local id="$1"; shift
  for port in "$@"; do adb -s "$id" reverse "tcp:$port" "tcp:$port"; done
}
usage(){ cat <<'HELP'
Usage: bash <management-repo>/root-files/scripts/android-device.sh <command> [args]
  doctor                  Check Java / Android SDK paths / ADB and handset
  devices                 List device transports and select the target
  reverse                 ADB reverse UVSE Metro/API ports on the selected serial
  reverse-clean           Remove only legacy UVSE Metro routes tcp:8081 and tcp:8082
  mdns                    List discoverable wireless debugging services
  connect HOST:PORT       adb connect to a device already paired through Android settings
  pair HOST:PORT          Pair wirelessly; ADB prompts for the code from phone
  client                  Gradle build + ADB install UVSE Client (:8182)
  admin                   Gradle build + ADB install UVSE Admin (:8181)
  prebuild APP            Regenerate Expo Android project from config plugins
  metro-client            Start Client Metro without rebuilding native binary
  metro-admin             Start Admin Metro without rebuilding native binary
  UVSE_EXPO_CLEAR=1        Clear Expo's transform cache at Metro startup
  launch APP              Open an installed UVSE app (APP: client/admin)
  apk-client              Gradle assembleDebug, preserve APK (does not install)
  apk-admin               Gradle assembleDebug, preserve APK (does not install)
  install-apk FILE        ADB install -r FILE; never uninstall existing apps
  screenshot              Capture private device screenshot to XDG state dir, not uploaded
  logcat                  Display React Native/Expo logcat; may include sensitive local data

Build commands target the Expo apps in uvse-mobile. They require Node 24,
Android SDK and JDK. Use ANDROID_SERIAL to select USB versus Wi-Fi when more
than one transport is present.
The explicit prebuild command regenerates the native project; keep native
customizations in Expo config plugins or back them up before using it.
Wireless mDNS names may include spaces; quote the full ANDROID_SERIAL value.
This build path intentionally bypasses Expo --device selection: Gradle builds,
ADB installs using the complete authorized serial. You do not need an IP transport.
The HOST:PORT is the connection endpoint, not the pairing-code endpoint.
HELP
}
doctor(){
  log 'Android local build prerequisites:'
  for cmd in adb java javac; do if command -v "$cmd" >/dev/null; then printf '  [OK] %s\n' "$cmd"; else printf '  [MISSING] %s\n' "$cmd"; fi; done
  local sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
  [[ -d "$sdk" ]] && log "Android SDK: $sdk" || log "Missing Android SDK at $sdk"
  for path in "$sdk/platform-tools/adb" "$sdk/platforms" "$sdk/build-tools"; do
    [[ -e "$path" ]] && log "Present: $path" || log "Missing: $path";
  done
  if command -v java >/dev/null; then java -version 2>&1 | head -n 3; fi
  if command -v adb >/dev/null; then
    if command -v pgrep >/dev/null && pgrep -x adb >/dev/null 2>&1; then
      adb devices -l
      adb mdns services || true
    else
      log 'ADB server is stopped; doctor leaves it stopped.'
    fi
  fi
}
devices(){ adb devices -l; local id; id="$(serial)"; log "Selected $id";
  adb -s "$id" shell getprop ro.product.model
  adb -s "$id" shell getprop ro.build.version.release
  adb -s "$id" shell getprop ro.build.version.sdk
}
project(){
  case "$1" in
    admin) printf '%s' "$MOBILE/apps/admin";;
    client) printf '%s' "$MOBILE/apps/client";;
    *) fail "Unknown app $1";;
  esac
}
port(){ case "$1" in client) echo 8182;; admin) echo 8181;; esac; }
ready_app(){
  [[ -f "$(project "$1")/app.json" ]] || fail "Missing Expo app $(project "$1")."
}
prebuild_app(){
  local app="$1" force="${2:-false}" dir
  dir="$(project "$app")"
  ready_app "$app"
  export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-http://127.0.0.1:${UVSE_API_PORT:-8100}}"
  if [[ "$force" == true || ! -f "$dir/android/gradlew" ]]; then
    log "Generating $app Android project from Expo config plugins."
    (cd "$dir" && corepack pnpm exec expo prebuild --platform android --no-install)
  else
    log "$app Android project already exists; preserving native project files."
  fi
}
# Expo SDK 57's --device resolution uses a model name, and can misparse an
# mDNS serial containing spaces. Avoid that selector entirely: prebuild the
# project only when needed, let Gradle create the APK, and install with the
# complete ADB serial that was already verified above.
android_package(){
  local app="$1" dir
  dir="$(project "$app")"
  node -e '
const fs = require("node:fs");
const data = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
const id = data.expo?.android?.package;
if (typeof id !== "string" || !/^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$/.test(id)) {
  console.error("Android package ID missing/invalid in app.json");
  process.exit(2);
}
process.stdout.write(id);
' "$dir/app.json"
}
build_install(){
  node24
  local app="$1" id p dir apk pkg
  dir="$(project "$app")"
  ready_app "$app"
  id="$(serial)"
  p="$(port "$app")"
  export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-http://127.0.0.1:${UVSE_API_PORT:-8100}}"
  pkg="$(android_package "$app")"
  reverse "$id" "$p" "${UVSE_API_PORT:-8100}"
  if [[ ! -f "$dir/android/gradlew" ]]; then
    log "Generating $app Android project via Expo prebuild (without Expo device selection)."
    (cd "$dir" && corepack pnpm exec expo prebuild --platform android --no-install)
  fi
  [[ -f "$dir/android/gradlew" ]] || fail "Expo prebuild did not create $dir/android/gradlew"
  log "Building $app debug APK using Gradle; target ADB device: $id"
  (cd "$dir/android" && bash ./gradlew :app:assembleDebug --console=plain)
  apk="$dir/android/app/build/outputs/apk/debug/app-debug.apk"
  [[ -s "$apk" ]] || fail "Gradle finished but APK not found: $apk"
  log "Installing $apk on $id"
  adb -s "$id" install -r "$apk"
  if ! adb -s "$id" shell pm path "$pkg" | grep -q '^package:'; then
    fail "ADB install returned but $pkg was not found on the device. Inspect Android package ID / logs."
  fi
  log "Installed: $pkg"
  log "To serve its JS bundle: bash ${BASH_SOURCE[0]} metro-$app"
  log "In a second terminal after Metro is ready: bash ${BASH_SOURCE[0]} launch $app"
  log "No Expo --device resolution was used. Android project remains in $dir/android/."
}
launch_app(){
  local app="$1" id pkg
  id="$(serial)"
  ready_app "$app"
  pkg="$(android_package "$app")"
  adb -s "$id" shell pm path "$pkg" | grep -q '^package:' || fail "$pkg is not installed on $id"
  log "Launching $pkg on $id"
  adb -s "$id" shell monkey -p "$pkg" -c android.intent.category.LAUNCHER 1
}
metro(){
  node24; local app="$1" id p dir;local -a args;dir="$(project "$app")";ready_app "$app"
  id="$(serial)";export ANDROID_SERIAL="$id";p="$(port "$app")"; reverse "$id" "$p" "${UVSE_API_PORT:-8100}"
  export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-http://127.0.0.1:${UVSE_API_PORT:-8100}}"
  log "Starting $app Metro on localhost:$p with the ADB reverse route; keep terminal open."
  args=(--localhost --port "$p" --dev-client --android)
  [[ "${UVSE_EXPO_CLEAR:-0}" == 1 ]] && args+=(--clear)
  cd "$dir"; exec corepack pnpm exec expo start "${args[@]}"
}
assemble_apk(){
  node24
  local app="$1" dir; dir="$(project "$app")"
  prebuild_app "$app"
  (cd "$dir/android" && ./gradlew assembleDebug)
  local apk="$dir/android/app/build/outputs/apk/debug/app-debug.apk"
  [[ -f "$apk" ]] || fail "APK build succeeded but expected $apk missing. Inspect Gradle outputs."
  mkdir -p "$ROOT/_local/builds"
  cp "$apk" "$ROOT/_local/builds/uvse-${app}-debug.apk"
  log "APK ready: $ROOT/_local/builds/uvse-${app}-debug.apk"
}
case "${1:-help}" in
  doctor) doctor;; devices) devices;; reverse) id="$(serial)";reverse "$id" 8181 8182 "${UVSE_API_PORT:-8100}";adb -s "$id" reverse --list;;
  reverse-clean) id="$(serial)";adb -s "$id" reverse --remove tcp:8081;adb -s "$id" reverse --remove tcp:8082;adb -s "$id" reverse --list;;
  mdns) need adb;adb mdns services;; connect) need adb;[[ $# -eq 2 ]]||fail 'Supply HOST:PORT';adb connect "$2";;
  pair) need adb;[[ $# -eq 2 ]]||fail 'Supply HOST:PORT';adb pair "$2";;
  client|admin) build_install "$1";;
  prebuild) [[ $# -eq 2 ]] || fail "Usage: $0 prebuild client|admin"; node24; prebuild_app "$2" true;;
  metro-admin) metro admin;;metro-client) metro client;;
  launch) [[ $# -eq 2 ]] || fail "Usage: $0 launch client|admin"; launch_app "$2";;
  apk-client) assemble_apk client;;apk-admin) assemble_apk admin;;
  install-apk) need adb;[[ $# -eq 2 && -f "$2" ]]||fail 'Supply a real APK file';id="$(serial)";adb -s "$id" install -r "$2";;
  screenshot) id="$(serial)";mkdir -p "$STATE";f="$STATE/samsung-$(date '+%Y%m%d-%H%M%S').png";adb -s "$id" exec-out screencap -p > "$f";log "Screenshot stored locally: $f (may contain private info)";;
  logcat) id="$(serial)";log 'Device logs can contain private data; do not upload raw logs without redaction.';adb -s "$id" logcat -v time -s ReactNativeJS:V ReactNative:V Expo:V AndroidRuntime:E '*:S';;
  help|--help|-h) usage;; *) usage;fail "Unknown command: $1";;
esac
