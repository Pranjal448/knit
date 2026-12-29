#!/bin/bash
# Builds Knit.apk (for phones; ALL=1: for the emulator too). The tools come from App Builder (~/app-builder/tools); another place: TOOLS=...   build.sh [assembleDebug]
set -e; cd "$(dirname "$0")"; T=${TOOLS:-$HOME/app-builder/tools}
export JAVA_HOME=$T/java ANDROID_HOME=$T/android-sdk ANDROID_SDK_ROOT=$T/android-sdk GRADLE_USER_HOME=$T/gradle-home PATH=$T/java/bin:$PATH
K=${XDG_DATA_HOME:-$HOME/.local/share}/knit-key
if [ ! -f "$K/knit.p12" ]; then mkdir -p "$K"; chmod 700 "$K"; (umask 077; head -c 24 /dev/urandom | base64 | tr -d '\n/+=' > "$K/password"); keytool -genkeypair -alias knit -keyalg RSA -keysize 3072 -validity 20000 -storetype PKCS12 -keystore "$K/knit.p12" -storepass:file "$K/password" -dname "CN=Knit" 2>/dev/null; chmod 600 "$K/knit.p12"; fi
export KNIT_KEY=$K/knit.p12 KNIT_KEY_PASSWORD=$(cat "$K/password")
"$T"/gradle/bin/gradle ${ONLINE:---offline} --no-daemon ${LOUD:--q} ${1:-assembleRelease}
mkdir -p ../out; for one in release debug; do f=app/build/outputs/apk/$one/app-$one.apk; [ -f $f ] && cp $f ../out/Knit$([ $one = debug ] && echo -debug).apk; done; true
