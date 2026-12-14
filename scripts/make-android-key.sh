#!/usr/bin/env bash
# One-time setup: create the Android signing key and add it to GitHub as repository secrets.
# After this, every GitHub build makes a signed production APK (LaundryOnWheels-1.0.N.apk)
# that installs over the previous version.
#
# Run on your laptop (WSL), from the project folder:   bash scripts/make-android-key.sh
#
# KEEP THE KEY FILE SAFE (it is saved OUTSIDE the project so it never goes to GitHub).
# If you lose it, installed apps can't take updates and everyone must reinstall.
set -euo pipefail

KS="$HOME/laundry-release.keystore"
ALIAS="laundry"

if ! command -v keytool >/dev/null; then
  echo "keytool (Java) is missing. Install it with:"
  echo "  sudo apt update && sudo apt install -y openjdk-17-jre-headless"
  exit 1
fi

if [ -f "$KS" ]; then
  echo "A key already exists at $KS. Reusing it (never replace it once apps are installed)."
  read -rsp "Its password: " PW; echo
else
  while true; do
    read -rsp "Choose a password for the key (8+ characters): " PW; echo
    read -rsp "Type it again: " PW2; echo
    [ "$PW" = "$PW2" ] && [ ${#PW} -ge 8 ] && break
    echo "Passwords didn't match or were too short. Try again."
  done
  keytool -genkeypair -v -keystore "$KS" -storetype PKCS12 -alias "$ALIAS" \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass "$PW" -keypass "$PW" \
    -dname "CN=Laundry on Wheels, O=Afrivance AI, L=Nairobi, C=KE"
  chmod 600 "$KS"
  echo "Key created: $KS"
fi

# Check the password opens the key before uploading anything
keytool -list -keystore "$KS" -storepass "$PW" -alias "$ALIAS" >/dev/null \
  || { echo "That password doesn't open $KS"; exit 1; }

B64=$(base64 -w0 "$KS")

if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
  echo "Adding the 4 secrets to this repository with the GitHub CLI..."
  printf '%s' "$B64"   | gh secret set ANDROID_KEYSTORE_BASE64
  printf '%s' "$PW"    | gh secret set ANDROID_KEYSTORE_PASSWORD
  printf '%s' "$ALIAS" | gh secret set ANDROID_KEY_ALIAS
  printf '%s' "$PW"    | gh secret set ANDROID_KEY_PASSWORD
  echo "Done. Start a build: GitHub > Actions > Build Android APK > Run workflow."
else
  OUT="$HOME/laundry-keystore-base64.txt"
  printf '%s' "$B64" > "$OUT"; chmod 600 "$OUT"
  echo
  echo "GitHub CLI not set up, so add the secrets by hand:"
  echo "  GitHub repo > Settings > Secrets and variables > Actions > New repository secret"
  echo "    ANDROID_KEYSTORE_BASE64   = the whole contents of $OUT"
  echo "    ANDROID_KEYSTORE_PASSWORD = the password you just chose"
  echo "    ANDROID_KEY_ALIAS         = $ALIAS"
  echo "    ANDROID_KEY_PASSWORD      = the same password"
  echo "Then delete $OUT (the key file $KS stays)."
fi

echo
echo "Back up $KS and its password now (e.g. a password manager plus a USB stick)."
