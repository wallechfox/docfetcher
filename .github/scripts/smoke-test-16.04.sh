#!/bin/bash
# Usage: smoke-test-16.04.sh <extracted-portable-app-dir> <work-dir> <report-file>
#
# Runs in an ubuntu:16.04 container (native arch of the runner) with Xvfb:
#   1. SWT smoke test (menu popup + classic DirectoryDialog/FileDialog) using
#      the bundled patched SWT jar, dialogs cancelled via xdotool Escape.
#   2. DocFetcher UI test: launches ./DocFetcher.sh, waits for the window,
#      performs left/right clicks across the UI and types text, then checks
#      that the process is still alive.
set -euo pipefail
APP_DIR="$1"
WORK="$2"
REPORT="$3"

set +e
docker run --rm \
  -v "$APP_DIR":/app:ro \
  -v "$WORK":/work:ro \
  ubuntu:16.04 bash -c '
    set -x
    if [ "$(uname -m)" = "aarch64" ]; then
      sed -i \
        -e "s#http://archive.ubuntu.com/ubuntu/#http://ports.ubuntu.com/ubuntu-ports/#g" \
        -e "s#http://security.ubuntu.com/ubuntu/#http://ports.ubuntu.com/ubuntu-ports/#g" \
        /etc/apt/sources.list
    fi
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      xvfb xauth xdotool libgtk-3-0 libgl1-mesa-glx libglu1-mesa libxtst6 libxrender1 \
      libxi6 libxext6 libxfixes3 libcairo-gobject2 libatk1.0-0 libpango-1.0-0 \
      libgdk-pixbuf2.0-0 libsm6 libice6 libx11-6 fonts-dejavu-core ca-certificates file >/dev/null
    cp -a /app /tmp/app
    chmod -R a+rX /tmp/app
    chmod +x /tmp/app/DocFetcher.sh /tmp/app/jre/bin/java /tmp/app/docfetcher-daemon-linux 2>/dev/null || true
    mkdir -p /tmp/dfhome
    echo "container arch: $(uname -m), gtk: $(dpkg-query -W -f=\${Version} libgtk-3-0 2>/dev/null || true)"
    ls -la /tmp/app
    ls -la /tmp/app/lib/swt || true
    Xvfb :99 -screen 0 1400x900x24 -nolisten tcp > /tmp/xvfb.log 2>&1 &
    XVFB_PID=$!
    sleep 1
    export DISPLAY=:99
    export HOME=/tmp/dfhome
    cd /tmp/app

    echo "----- SWT dialog/menu test (patched SWT 4.17 on GTK 3.18) -----"
    SWT_JAR=$(ls /tmp/app/lib/swt-4.17-gtk-linux-*.jar 2>/dev/null | head -1)
    [ -n "$SWT_JAR" ] || SWT_JAR=$(ls /tmp/app/lib/swt/swt-4.17-gtk-linux-*.jar 2>/dev/null | head -1)
    echo "SWT_JAR=$SWT_JAR"
    if [ -z "$SWT_JAR" ]; then
      echo "SMOKE: SWT jar not found in bundle"
      ls -la /tmp/app/lib | head -40
      exit 1
    fi
    /tmp/app/jre/bin/java -cp "$SWT_JAR:/work/smoke" SwtSmoke > /tmp/swt.log 2>&1 &
    SWT_PID=$!
    for dlg in SMOKE_DIR_DIALOG SMOKE_FILE_DIALOG; do
      dwid=$(timeout 40 xdotool search --sync --onlyvisible --name "$dlg" 2>/dev/null | head -1)
      echo "dialog $dlg window: ${dwid:-NOT_FOUND}"
      if [ -n "$dwid" ]; then
        sleep 0.5
        xdotool windowfocus "$dwid" 2>/dev/null || true
        sleep 0.3
        xdotool key --clearmodifiers Escape
      fi
    done
    for i in $(seq 1 40); do
      kill -0 $SWT_PID 2>/dev/null || break
      sleep 0.5
    done
    if kill -0 $SWT_PID 2>/dev/null; then
      echo "SwtSmoke did not exit in time -> killing"
      kill -9 $SWT_PID 2>/dev/null || true
    fi
    wait $SWT_PID
    SWT_RC=$?
    echo "SwtSmoke exit code: $SWT_RC"
    cat /tmp/swt.log
    echo "----- end SWT test -----"
    SWT_OK=0
    if [ "$SWT_RC" -eq 0 ] && grep -q "SWT_SMOKE_DONE" /tmp/swt.log && grep -q "SWT_SMOKE_OK" /tmp/swt.log; then
      SWT_OK=1
    fi

    echo "----- DocFetcher UI click test -----"
    ./DocFetcher.sh > /tmp/df.log 2>&1 &
    APP_PID=$!
    WID=""
    for i in $(seq 1 120); do
      WID=$(xdotool search --onlyvisible --name "DocFetcher" 2>/dev/null | head -1)
      [ -n "$WID" ] && break
      kill -0 $APP_PID 2>/dev/null || break
      sleep 0.5
    done
    echo "DocFetcher window: ${WID:-NOT_FOUND}"
    ALIVE=0
    if [ -n "$WID" ]; then
      sleep 2
      eval $(xdotool getwindowgeometry --shell "$WID")
      echo "window geometry: $X,$Y ${WIDTH}x${HEIGHT}"
      xdotool windowfocus "$WID" 2>/dev/null || true
      sleep 0.3
      click_at() { xdotool mousemove --window "$WID" "$1" "$2" click "$3"; sleep 0.8; }
      click_at $((WIDTH/2)) $((HEIGHT/2)) 1
      click_at $((WIDTH/2)) $((HEIGHT/2)) 3
      xdotool key --clearmodifiers Escape
      sleep 0.5
      click_at $((WIDTH/3)) $((HEIGHT/3)) 3
      xdotool key --clearmodifiers Escape
      sleep 0.5
      click_at 60 45 1
      sleep 0.5
      xdotool key --clearmodifiers Escape
      click_at $((WIDTH-60)) 45 1
      sleep 0.5
      xdotool key --clearmodifiers Escape
      click_at $((WIDTH-25)) 45 1
      sleep 1
      xdotool key --clearmodifiers Escape
      xdotool type --delay 60 "smoke"
      sleep 0.5
      xdotool key --clearmodifiers Return
      sleep 1
      if kill -0 $APP_PID 2>/dev/null; then
        ALIVE=1
        echo "SMOKE: DocFetcher alive after UI clicks"
        kill $APP_PID 2>/dev/null || true
        sleep 1
        kill -9 $APP_PID 2>/dev/null || true
      else
        wait $APP_PID
        echo "SMOKE: DocFetcher exited after UI clicks (rc=$?)"
      fi
    else
      echo "SMOKE: DocFetcher window not found or process died during startup"
      kill $APP_PID 2>/dev/null || true
    fi
    echo "----- DocFetcher log -----"
    cat /tmp/df.log
    echo "----- end DocFetcher log -----"
    kill $XVFB_PID 2>/dev/null || true
    if [ "$SWT_OK" -eq 1 ] && [ "$ALIVE" -eq 1 ]; then
      echo "SMOKE: OK (SWT menu/dialogs OK, DocFetcher alive after UI clicks)"
      exit 0
    fi
    echo "SMOKE: FAILED (swt_ok=$SWT_OK alive=$ALIVE)"
    exit 1
  ' 2>&1 | tee "$REPORT"
RC="${PIPESTATUS[0]}"
set -e
echo "smoke_rc=$RC"
if [ "$RC" -ne 0 ]; then
  echo "ERROR: Ubuntu 16.04 smoke test failed"
  exit 1
fi
if grep -q "symbol lookup error\|UnsatisfiedLinkError\|Exception in thread" "$REPORT"; then
  echo "ERROR: runtime error found in smoke test log"
  exit 1
fi
