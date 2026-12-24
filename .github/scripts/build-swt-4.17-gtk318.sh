#!/bin/bash
# Build a GTK-3.18-compatible SWT 4.17 (Eclipse 4.17 / SWT 3.115.0) jar from the
# official Eclipse SWT drop, for use with DocFetcher on Ubuntu 16.04 (GTK 3.18.9).
#
# Usage: build-swt-4.17-gtk318.sh <aarch64|x86_64>
#   Expects: ROOT/PWD = repository root, WORK=${WORK:-$ROOT/.df-work},
#            JAVA_HOME pointing at a JDK with include/jni.h.
#   Output:  $WORK/swt/swt-patched.jar (patched classes + rebuilt native libs)
set -euxo pipefail

ARCH="$1"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="${WORK:-$ROOT/.df-work}"

case "$ARCH" in
  aarch64)
    SWT_DROP_URL="https://archive.eclipse.org/eclipse/downloads/drops4/R-4.17-202009021800/swt-4.17-gtk-linux-aarch64.zip"
    SWT_DROP_SHA256="e480b608322d4926d29fb8b0dc9cc6916f8055d9e411a5079ec0a3d50c9aa0d9"
    APT_SRC_FIX="yes"
    ;;
  x86_64)
    SWT_DROP_URL="https://archive.eclipse.org/eclipse/downloads/drops4/R-4.17-202009021800/swt-4.17-gtk-linux-x86_64.zip"
    SWT_DROP_SHA256="03abf2c462cf79b4ab03b58696f4738bf02f4c9baa5ef9b042d65b04f215ba39"
    APT_SRC_FIX="no"
    ;;
  *)
    echo "ERROR: unsupported arch for SWT build: $ARCH" >&2
    exit 1
    ;;
esac

[ -n "${JAVA_HOME:-}" ] && [ -f "$JAVA_HOME/include/jni.h" ] || {
  echo "ERROR: JAVA_HOME with include/jni.h is required" >&2
  exit 1
}

SWT_WORK="$WORK/swt"
SWT_REL="${SWT_WORK#"$ROOT"/}"
rm -rf "$SWT_WORK"
mkdir -p "$SWT_WORK/drop" "$SWT_WORK/src" "$SWT_WORK/classes" "$SWT_WORK/natives"

echo "== Fetch Eclipse SWT 4.17 drop ($ARCH) =="
curl -fsSL --retry 5 --retry-delay 3 -o "$SWT_WORK/drop.zip" "$SWT_DROP_URL"
echo "$SWT_DROP_SHA256  $SWT_WORK/drop.zip" | sha256sum -c -
unzip -q "$SWT_WORK/drop.zip" -d "$SWT_WORK/drop"
cp "$SWT_WORK/drop/swt.jar" "$SWT_WORK/swt.jar"
unzip -q "$SWT_WORK/drop/src.zip" -d "$SWT_WORK/src"

echo "== Patch SWT 4.17 sources for GTK 3.18 =="
python3 "$ROOT/.github/scripts/patch-swt-4.17-gtk318.py" "$SWT_WORK/src"

echo "== Compile patched SWT Java classes (FileDialog, DirectoryDialog) =="
javac -nowarn -encoding UTF-8 --release 8 \
  -cp "$SWT_WORK/swt.jar" -d "$SWT_WORK/classes" \
  "$SWT_WORK/src/org/eclipse/swt/widgets/FileDialog.java" \
  "$SWT_WORK/src/org/eclipse/swt/widgets/DirectoryDialog.java" \
  "$SWT_WORK/src/org/eclipse/swt/internal/gtk/GTK.java"
ls -la "$SWT_WORK/classes/org/eclipse/swt/widgets/" "$SWT_WORK/classes/org/eclipse/swt/internal/gtk/"

echo "== Rebuild SWT native libraries against GTK 3.18 (Ubuntu 16.04 container) =="
docker run --rm \
  -v "$ROOT":/w \
  -v "$JAVA_HOME/include":/jdk/include:ro \
  -e APT_SRC_FIX="$APT_SRC_FIX" \
  -w "/w/$SWT_REL/src" \
  ubuntu:16.04 bash -c '
    set -e
    if [ "$APT_SRC_FIX" = "yes" ]; then
      sed -i \
        -e "s#http://archive.ubuntu.com/ubuntu/#http://ports.ubuntu.com/ubuntu-ports/#g" \
        -e "s#http://security.ubuntu.com/ubuntu/#http://ports.ubuntu.com/ubuntu-ports/#g" \
        /etc/apt/sources.list
    fi
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      build-essential pkg-config libgtk-3-dev file ca-certificates >/dev/null
    pkg-config --modversion gtk+-3.0
    export JAVA_HOME=/jdk
    export CFLAGS="-O2 -fPIC"
    make -f make_linux.mak make_swt GTK_VERSION=3.0 JAVA_HOME=/jdk SWT_PTR_CFLAGS=-DJNI64
    ls -lh libswt-*-gtk-*.so
    file libswt-*-gtk-*.so
    if nm -D --undefined-only libswt-pi3-gtk-*.so | grep -Eq " (gtk_native_dialog_run|gtk_popover_popdown)$"; then
      echo "ERROR: GTK 3.20/3.22 symbols still directly referenced"
      nm -D --undefined-only libswt-pi3-gtk-*.so | grep -E "gtk_native_dialog_run|gtk_popover_popdown"
      exit 1
    fi
    echo "OK: no direct gtk_native_dialog_run/gtk_popover_popdown references"
  '

cp "$SWT_WORK/src/libswt-pi3-gtk-4936r26.so" "$SWT_WORK/natives/"
cp "$SWT_WORK/src/libswt-gtk-4936r26.so" "$SWT_WORK/natives/"
ls -lh "$SWT_WORK/natives/"

echo "== Assemble patched swt.jar =="
cp "$SWT_WORK/swt.jar" "$SWT_WORK/swt-patched.jar"
( cd "$SWT_WORK/classes" && jar uf "$SWT_WORK/swt-patched.jar" . )
( cd "$SWT_WORK/natives" && jar uf "$SWT_WORK/swt-patched.jar" libswt-pi3-gtk-4936r26.so libswt-gtk-4936r26.so )
# DocFetcher's build.py rejects Eclipse-signed jars; strip signature files if present.
zip -q -d "$SWT_WORK/swt-patched.jar" 'META-INF/ECLIPSE_.SF' 'META-INF/ECLIPSE_.RSA' 'META-INF/ECLIPSE_.DSA' || true
ls -lh "$SWT_WORK/swt-patched.jar"
unzip -l "$SWT_WORK/swt-patched.jar" | grep -E "libswt-(pi3-)?gtk-4936r26.so|FileDialog.class|DirectoryDialog.class"
