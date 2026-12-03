#!/usr/bin/env bash
# Render the house on a Kaggle GPU (or any Linux machine with an NVIDIA card). See tools/kaggle/README.md.
#
#   bash tools/kaggle/run.sh [setup|test|stills|speed|film|all ...]      (default: all; several steps run in order)
#
#   setup   download Blender (newest 5.2.x), add shapely to its Python, fetch the Poly Haven models
#   test    a tiny render that finds a working graphics card (OptiX, else CUDA) and remembers it
#   stills  the four final pictures (master, kitchen, living, front) at 1920x1080; skips ones already made
#   speed   times a 1920x1080 film frame at two quality levels and estimates the whole film
#   join    joins the film frames on disk again (film does this itself at the end)
#   film    the first-cut film (tools/blender/film_shots.py) in passes, every 8th frame, then every 2nd, then all,
#           until FILM_HOURS after the run started (default 10, under Kaggle's 12 h), then joins it: film.mp4
#
# Results go to /kaggle/working (Kaggle's saved output folder), elsewhere to ./kaggle-out:
#   report.txt    the summary: GPU, device, times, film estimate
#   stills.zip    the pictures, to download
#   film.mp4      the film, and film_sheet.jpg (one frame per shot)
#   out/          everything, with a log of every Blender run in out/logs
#
# Overrides (mainly for a quick check without a GPU): HOUSE_DEVICE (e.g. CPU), HOUSE_RES, HOUSE_SAMPLES,
# HOUSE_SHOTS, HOUSE_SPEED_RES, HOUSE_SPEED_SAMPLES, HOUSE_CACHE, BLENDER_SERIES, FILM_RES, FILM_SAMPLES, FILM_STEPS,
# FILM_HOURS, FILM_ARGS (extra film.py options, e.g. "--cheap marked" on a CPU).
set -uo pipefail

# Kaggle does not allow rendering: its systems cancel it ("Canceled by backend. Exit code: 137"), as its staff state
# (kaggle.com/product-feedback/317863: GPUs "cannot be used for render farming"). Three runs on 2 Dec 2026 were
# cancelled within two minutes. So this script refuses to run there, to protect the account.
if [ -d /kaggle/working ]; then
  echo "== STOPPED: Kaggle does not allow rendering and cancels it. Nothing was run. See tools/kaggle/README.md."
  exit 1
fi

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
RUN_START=$(date +%s)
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

film() {
  local dev res spp deadline step shot log ff
  dev=$(device); res="${FILM_RES:-1920x1080}"; spp="${FILM_SAMPLES:-32}"
  deadline=$(awk -v s="$RUN_START" -v h="${FILM_HOURS:-10}" 'BEGIN{printf "%d", s + h * 3600}')
  say "film: $res, $spp samples on $dev, passes ${FILM_STEPS:-8 2 1}, until $(date -u -d "@$deadline" '+%H:%M UTC')"
  for step in ${FILM_STEPS:-8 2 1}; do
    for shot in $(python3 "$REPO/tools/blender/film_shots.py" ids); do
      [ "$(date +%s)" -lt "$deadline" ] || break 2
      log="$LOGS/film-$shot.log"
      echo "== film: $shot, every ${step} frame(s) ..."
      blend "$REPO/tools/blender/film.py" -- --shot "$shot" --extra "$ASSETS" --out "$OUT/film" --res "$res" \
        --samples "$spp" --device "$dev" --step "$step" --deadline "$deadline" ${FILM_ARGS:-} >>"$log" 2>&1 \
        || { say "film: $shot FAILED (pass $step). Last lines of out/logs/film-$shot.log:"; tail -6 "$log" | tee -a "$REPORT"; }
    done
    say "film pass $step done: $(find "$OUT/film" -name 'f*.png' | wc -l) frames on disk, $(grep -h 'DONE' "$LOGS"/film-*.log | tail -1 | grep -oE '[0-9.]+ s a frame' || echo '?') (last shot)"
  done
  check_film "$dev" "$res" "$spp"
  join_film
}

# The Python that checks and joins the film (Pillow, numpy, soundfile, ffmpeg), set up once.
film_py() {
  local py="$CACHE/py/bin/python"
  if [ ! -x "$py" ]; then
    python3 -m venv "$CACHE/py" >"$LOGS/pip-film.log" 2>&1 \
      && "$py" -m pip install -q --disable-pip-version-check pillow numpy soundfile imageio-ffmpeg >>"$LOGS/pip-film.log" 2>&1
  fi
  "$py" -c "import PIL, numpy" 2>/dev/null || py=python3
  echo "$py"
}

# Broken frames (black walls, lamps off: tools/blender/film_check.py) are deleted and rendered again, once.
check_film() {
  local py bad shot frames
  py=$(film_py)
  bad=$("$py" "$REPO/tools/blender/film_check.py" "$OUT/film" --delete 2>>"$LOGS/check.log" | grep '^BAD') || return 0
  while read -r _ shot frames; do
    say "film: broken frames in $shot ($frames), rendering them again"
    blend "$REPO/tools/blender/film.py" -- --shot "$shot" --extra "$ASSETS" --out "$OUT/film" --res "$2" \
      --samples "$3" --device "$1" --frames "$frames" ${FILM_ARGS:-} >>"$LOGS/film-$shot.log" 2>&1 \
      || say "film: $shot FAILED (broken frames). See out/logs/film-$shot.log"
  done <<<"$bad"
  bad=$("$py" "$REPO/tools/blender/film_check.py" "$OUT/film" 2>>"$LOGS/check.log" | grep '^BAD') \
    && say "film: frames still broken after a second render: $bad"
  return 0
}

# Join the frames on disk into film.mp4, with the music (tools/film_music.py: 80 bpm, one 3 s bar per shot).
join_film() {
  local py bars swell music=""
  py=$(film_py)
  command -v ffmpeg >/dev/null || export FFMPEG="$("$py" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())' 2>/dev/null)"
  read -r bars swell < <("$py" "$REPO/tools/blender/film_shots.py" music)
  if "$py" "$REPO/tools/film_music.py" "$OUT/music.wav" --bars "$bars" --lift 999 --swell "$swell" >"$LOGS/music.log" 2>&1; then
    music="$OUT/music.wav"
  else
    say "no music (see out/logs/music.log): $(tail -1 "$LOGS/music.log")"
  fi
  if "$py" "$REPO/tools/blender/film_assemble.py" "$OUT/film" "$WORK/film.mp4" --sheet "$WORK/film_sheet.jpg" \
       ${music:+--music "$music"} >"$LOGS/assemble.log" 2>&1; then
    say "$(grep -m1 '^FILM' "$LOGS/assemble.log")"
  else
    say "joining the film FAILED. Last lines of out/logs/assemble.log:"; tail -6 "$LOGS/assemble.log" | tee -a "$REPORT"
  fi
}

[ $# -gt 0 ] || set -- all
status=0
for step in "$@"; do
  case "$step" in
    setup) setup ;;
    test) gpu_test ;;
    stills) stills ;;
    speed) speed ;;
    film) film ;;
    join) join_film ;;
    all) setup && gpu_test && stills && speed ;;
    *) echo "usage: bash tools/kaggle/run.sh [setup|test|stills|speed|film|join|all ...]"; exit 2 ;;
  esac
  status=$?
  [ $status -eq 0 ] || break
done
say "finished '$*'. Files are in $WORK: report.txt, stills.zip, film.mp4, out/"
exit $status
