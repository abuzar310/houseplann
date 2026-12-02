#!/usr/bin/env bash
# Render the house on a Kaggle GPU (or any Linux machine with an NVIDIA card). See tools/kaggle/README.md.
#
#   bash tools/kaggle/run.sh [setup|test|stills|speed|all]      (default: all)
#
#   setup   download Blender (newest 5.2.x), add shapely to its Python, fetch the Poly Haven models
#   test    a tiny render that finds a working graphics card (OptiX, else CUDA) and remembers it
#   stills  the four final pictures (master, kitchen, living, front) at 1920x1080; skips ones already made
#   speed   times a 1920x1080 film frame at two quality levels and estimates the whole film
#
# Results go to /kaggle/working (Kaggle's saved output folder), elsewhere to ./kaggle-out:
#   report.txt    the summary: GPU, device, times, film estimate
#   stills.zip    the pictures, to download
#   out/          everything, with a log of every Blender run in out/logs
#
# Overrides (mainly for a quick check without a GPU): HOUSE_DEVICE (e.g. CPU), HOUSE_RES, HOUSE_SAMPLES,
# HOUSE_SHOTS, HOUSE_SPEED_RES, HOUSE_SPEED_SAMPLES, HOUSE_CACHE, BLENDER_SERIES.
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [ -d /kaggle/working ]; then WORK=/kaggle/working; else WORK="$REPO/kaggle-out"; fi
OUT="$WORK/out"
LOGS="$OUT/logs"
REPORT="$WORK/report.txt"
CACHE="${HOUSE_CACHE:-/tmp/house-cache}"
BL="$CACHE/blender"
ASSETS="$CACHE/blender-assets"
SERIES="${BLENDER_SERIES:-5.2}"
FILM_FRAMES=2232   # the planned film: 27 shots on 3 s bars, about 93 s at 24 fps (docs/film/BRIEF.md)
mkdir -p "$OUT" "$LOGS" "$CACHE"

say() { echo "== $*" | tee -a "$REPORT"; }
fail() { say "STOPPED: $*"; exit 1; }
blend() { "$BL/blender" -b --factory-startup --python-exit-code 1 -P "$@"; }
rtime() { grep -m1 '^RENDERED' "$1" | grep -oE 'in [0-9.]+ s'; }   # render time, from build_scene.py's RENDERED line
device() { cat "$CACHE/device" 2>/dev/null || echo "${HOUSE_DEVICE:-OPTIX}"; }

setup() {
  say "setup $(date -u '+%Y-%m-%d %H:%M UTC'), repo $(git -C "$REPO" rev-parse --short HEAD 2>/dev/null)"
  if command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | while read -r l; do say "GPU: $l"; done
  else
    say "WARNING: no NVIDIA graphics card found. On Kaggle: Settings > Accelerator > GPU T4 x2."
  fi

  if [ ! -x "$BL/blender" ]; then
    local tarball
    tarball=$(curl -fsSL --retry 3 "https://download.blender.org/release/Blender$SERIES/" \
      | grep -oE "blender-$SERIES\.[0-9]+-linux-x64\.tar\.xz" | sort -uV | tail -1)
    [ -n "$tarball" ] || fail "could not reach download.blender.org. On Kaggle: Settings > Internet must be on."
    say "downloading $tarball"
    curl -fL --retry 4 -sS -o "$CACHE/$tarball" "https://download.blender.org/release/Blender$SERIES/$tarball" \
      || fail "Blender download failed"
    rm -rf "$BL" && mkdir -p "$BL"
    tar -xJf "$CACHE/$tarball" -C "$BL" --strip-components=1 || fail "could not unpack $tarball"
    rm -f "$CACHE/$tarball"
  fi
  if ! "$BL/blender" -b --factory-startup --version >"$LOGS/blender-version.log" 2>&1; then
    # a bare server can lack the X11/GL libraries Blender links to, even in background mode
    say "installing the system libraries Blender needs"
    (apt-get -qq update && apt-get -qq install -y libxrender1 libxi6 libxkbcommon0 libxxf86vm1 libxfixes3 \
       libsm6 libice6 libgl1 libegl1 libglu1-mesa) >"$LOGS/apt.log" 2>&1
    "$BL/blender" -b --factory-startup --version >"$LOGS/blender-version.log" 2>&1 \
      || { tail -5 "$LOGS/blender-version.log"; fail "Blender does not start (see out/logs/blender-version.log)"; }
  fi
  say "$(head -1 "$LOGS/blender-version.log")"

  local py
  py=$(ls "$BL"/"$SERIES"/python/bin/python3* 2>/dev/null | head -1)
  [ -n "$py" ] || fail "Blender's own Python not found under $BL/$SERIES/python/bin"
  if ! "$py" -c "import shapely" 2>/dev/null; then
    ("$py" -m ensurepip -q; "$py" -m pip install -q --disable-pip-version-check shapely) >"$LOGS/pip.log" 2>&1
    "$py" -c "import shapely" 2>/dev/null || { tail -5 "$LOGS/pip.log"; fail "could not add shapely to Blender's Python"; }
  fi

  python3 "$REPO/tools/blender/fetch_assets.py" "$ASSETS" >"$LOGS/assets.log" 2>&1 \
    || { tail -5 "$LOGS/assets.log"; fail "could not download the Poly Haven models (see out/logs/assets.log)"; }
  say "Blender, shapely and the Poly Haven models are ready"
}

gpu_test() {
  local dev log line
  for dev in ${HOUSE_DEVICE:-OPTIX CUDA}; do
    log="$LOGS/test-$dev.log"
    say "test render on $dev (the first GPU render can spend a few minutes preparing the card)"
    blend "$REPO/tools/blender/build_scene.py" -- --extra "$ASSETS" --shot living --res 480x270 --samples 16 \
      --device "$dev" --out "$OUT/test" --name "test-$dev.png" >"$log" 2>&1
    line=$(grep -m1 "render device:" "$log")
    # works = rendered, on the card asked for, no card error, and not a blank picture (a black 480x270 PNG is ~1 KB)
    if grep -q "^RENDERED" "$log" && { [ "$dev" = CPU ] || ! echo "$line" | grep -q "CPU"; } \
       && ! grep -qiE "(optix|cuda).*(error|fail)|failed to (create|load|compile)|out of memory" "$log" \
       && [ "$(stat -c %s "$OUT/test/test-$dev.png" 2>/dev/null || echo 0)" -gt 20000 ]; then
      echo "$dev" >"$CACHE/device"
      say "OK: $line; test picture rendered $(rtime "$log")"
      return 0
    fi
    say "$dev did not work (${line:-no device line}). Last lines of out/logs/test-$dev.log:"
    tail -4 "$log" | tee -a "$REPORT"
  done
  fail "no graphics card worked, and the CPU would take weeks. On Kaggle: Settings > Accelerator > GPU T4 x2."
}

stills() {
  local dev res shot spp name log n=0
  dev=$(device); res="${HOUSE_RES:-1920x1080}"
  for shot in ${HOUSE_SHOTS:-master kitchen living front}; do
    n=$((n + 1))
    spp=128; [ "$shot" = front ] && spp=192
    spp="${HOUSE_SAMPLES:-$spp}"
    name="$shot-$res-${spp}spp.png"
    if [ -s "$OUT/stills/$name" ]; then say "still $n: $name is already there, skipped"; continue; fi
    log="$LOGS/still-$shot.log"
    echo "== rendering still $n: $shot at $res, $spp samples on $dev ..."
    blend "$REPO/tools/blender/build_scene.py" -- --extra "$ASSETS" --shot "$shot" --res "$res" --samples "$spp" \
      --device "$dev" --out "$OUT/stills" --name "$name" >"$log" 2>&1
    if grep -q "^RENDERED" "$log"; then
      say "still $n: $name rendered $(rtime "$log") (scene built $(grep -m1 -oE 'built in [0-9.]+ s' "$log" | cut -d' ' -f2-))"
    else
      say "still $n: $shot FAILED. Last lines of out/logs/still-$shot.log:"; tail -6 "$log" | tee -a "$REPORT"
    fi
  done
  (cd "$OUT" && rm -f "$WORK/stills.zip" && python3 -m zipfile -c "$WORK/stills.zip" stills) && say "pictures zipped: stills.zip"
}

speed() {
  local dev res w h spp log mean
  dev=$(device); res="${HOUSE_SPEED_RES:-1920x1080}"; w=${res%x*}; h=${res#*x}
  for spp in ${HOUSE_SPEED_SAMPLES:-32 96}; do
    log="$LOGS/speed-${spp}spp.log"
    echo "== timing film frames at $res, $spp samples on $dev ..."
    HOUSE_REPO="$REPO" HOUSE_EXTRA_ASSETS="$ASSETS" HOUSE_DEVICE="$dev" \
      blend "$REPO/tools/blender/film_tests/cycles_anim.py" -- - "$OUT/speed" "$w" "$h" "$spp" 1,37,72 \
      --seed fixed --prefix "speed-${spp}spp" >"$log" 2>&1
    mean=$(grep -oE "rest mean [0-9.]+" "$log" | awk '{print $3}')
    if [ -n "$mean" ]; then
      say "film frame at $res, $spp samples: $mean s. The ~93 s film ($FILM_FRAMES frames) would take about $(awk -v m="$mean" -v n="$FILM_FRAMES" 'BEGIN{printf "%.1f", m*n/3600}') h"
    else
      say "speed test at $spp samples FAILED. Last lines of out/logs/speed-${spp}spp.log:"; tail -6 "$log" | tee -a "$REPORT"
    fi
  done
}

case "${1:-all}" in
  setup) setup ;;
  test) gpu_test ;;
  stills) stills ;;
  speed) speed ;;
  all) setup && gpu_test && stills && speed ;;
  *) echo "usage: bash tools/kaggle/run.sh [setup|test|stills|speed|all]"; exit 2 ;;
esac
status=$?
say "finished '${1:-all}'. Files are in $WORK: report.txt, stills.zip, out/"
exit $status
