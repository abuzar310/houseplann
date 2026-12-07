# Rendering on a rented or borrowed graphics card (not on Kaggle)

`run.sh` downloads Blender 5.2 and the Poly Haven models, finds the graphics card, renders the four final pictures,
times film frames, and renders the first-cut film. It runs on any Linux machine with an NVIDIA card, or slowly on a
processor alone.

## Kaggle does not allow this (2 Dec 2026)

Kaggle's free GPUs cannot be used for rendering. Its systems cancel the run ("Canceled by backend. Exit code: 137").
Kaggle staff: "Kaggles systems stop workloads that consume resources like GPUs that are not data science related
(ex. cannot be used for render farming)" (kaggle.com/product-feedback/317863).

What happened here on 2 Dec 2026, on two T4 cards:
- three runs of this script were cancelled 1.5–2 minutes in, each time just after Blender began to render;
- the one that got furthest shows the script itself works: `OK: render device: OPTIX: Tesla T4, Tesla T4; test picture
  rendered in 9.8 s`;
- a test with heavy GPU work from ordinary Python code ran untouched, with 1.7 GB of 32 GB memory in use, so the
  cancelling is about Blender, not about memory or the account.

So `run.sh` now stops at once on Kaggle and runs nothing. Do not work around it: that risks the account.

## Where it can run

- **A rented card** (RunPod, Vast.ai and similar; an RTX 4090 was about $0.30–0.40 an hour in 2026): open a terminal
  on the machine, then run the two commands below. Check the provider's rules first.
- **A friend's PC or laptop** with an NVIDIA RTX card: the same on Linux; on Windows follow `HANDOFF.md` section 4.
- **No graphics card:** it works but is slow. On 4 processor cores a 1280x720 film frame takes 35–50 s.

```bash
git clone --depth 1 -b claude/beautiful-hopper-jg2dsk https://github.com/abuzar310/houseplann && cd houseplann
bash tools/kaggle/run.sh all film
```

Results are in `kaggle-out/`: `report.txt` (the card, times, a line per step), `stills.zip` (the four pictures),
`film.mp4` and `film_sheet.jpg` (one frame per shot), and `out/logs` (a log per Blender run).

## On a budget of a few hundred rupees (5 Dec 2026)

The film as it stands (10 shots, 42 s, 936 frames) is small for a rented card. Estimates from the CPU times in
`HANDOFF.md` section 5 (an RTX 4090 is roughly 100x this cloud machine's processor); not yet measured on a card:

| Step | RTX 4090 |
|---|---|
| setup: Blender, models, first card test | 20-30 min |
| the four stills, 1920x1080, 128-192 samples | about 5-10 min |
| the film, 1920x1080, 32 samples + denoiser | about 30-60 min |
| **all, with margin** | **about 2-3 h: about $1, ₹80-120** |

Where to rent (prices from the sites' own pages, early Dec 2026; check before paying):
- **Lightning AI (lightning.ai), free tier — recommended, pay nothing.** A new account gets up to $30 of credits
  (5 on sign-up, 25 more when you add a card; nothing charged from your card unless you ask for more credits).
  Rendering is allowed. The H100 at $5.45 an hour is the fastest card they have for this scene: estimated 1-1.5 h
  for the four stills and the whole film, so about $8 of the $30. The H100 has a 4-hour cap per session, which is
  well above what the job needs. The L40S at $2.97 an hour has no session cap and is almost as fast (about 2 h).
  Note: Lightning AI's terms forbid a second free account to get the credits again, and they can ban both; if you
  run out, add a few dollars of credits to the same account, or switch to Vast.ai.
- **Vast.ai**: RTX 4090 from about $0.20-0.40 an hour; pays by card in dollars (an Indian card with international
  payments on). It asks for a first top-up of a few dollars; what is not spent stays in the account. Pick an offer
  with an RTX 3090/4090, at least 50 GB disk, and the PyTorch or plain Ubuntu (CUDA) template.
- **Jarvislabs (India, jarvislabs.ai/in)**: bills in rupees, per second, ₹500 to start. L4 about ₹41 an hour
  (slower than a 4090: plan 3-4 h, still about ₹150), RTX Pro 6000 spot about ₹109 an hour (faster than a 4090).
  A spot machine can be stopped by the site: run the same command again and it continues from the frames on disk.

Then, in the machine's terminal (Jupyter > Terminal, or SSH):

```bash
git clone --depth 1 -b claude/ecstatic-carson-7htc45 https://github.com/abuzar310/houseplann && cd houseplann
FILM_HOURS=3 bash tools/kaggle/run.sh setup test stills film
```

- `test` stops at once if the card does not work, so a bad machine costs only a few minutes: rent another.
- `FILM_HOURS=3` makes the film stop 3 h after the start and join what it has, as a cap on the bill.
- Download `kaggle-out/film.mp4`, `kaggle-out/stills.zip` and `kaggle-out/report.txt` (Jupyter's file browser,
  or `scp`). Then **destroy/delete the machine** on the site: a stopped machine can still charge for its disk.
- Higher quality if the first run was quick: delete `kaggle-out/out/film` (frames already on disk are skipped, not
  rendered again), then `FILM_SAMPLES=96 FILM_HOURS=3 bash tools/kaggle/run.sh film`.

## On Windows, no restart, no admin (6 Dec 2026)

`run.ps1` is a PowerShell version of `run.sh` and does the same steps on a Windows PC with an NVIDIA RTX card.
No WSL, no restart, no admin: it downloads Blender's portable zip and the Poly Haven models into
`%LOCALAPPDATA%\house-cache`, then renders into `.\kaggle-out\`. Needs an up-to-date NVIDIA Game Ready driver.

1. Install **Git for Windows** from git-scm.com (default options, Next through). Or download the repo as a ZIP:
   https://github.com/abuzar310/houseplann/archive/refs/heads/claude/ecstatic-carson-7htc45.zip and extract.
2. Open **Command Prompt** (press Win, type `cmd`, Enter). No admin needed.
3. Paste:
   ```
   cd %USERPROFILE%
   git clone --depth 1 -b claude/ecstatic-carson-7htc45 https://github.com/abuzar310/houseplann
   cd houseplann
   powershell -ExecutionPolicy Bypass -File tools\kaggle\run.ps1 setup test stills film
   ```
4. When done, the files are in `%USERPROFILE%\houseplann\kaggle-out\`:
   `film.mp4`, `stills.zip`, `report.txt`, and `out\logs\` (a log per Blender run).

**Measured on 7 Dec 2026** on a friend's PC: RTX 3080 Ti (12 GB, driver 616.64), i9-13900K, Windows 11, OptiX.
(The card was expected to be an RTX 3090; the scene used about 1.2 GB of the card's memory.)

| Step | Time |
|---|---|
| setup: Blender 5.2.5 (zip), shapely, Poly Haven models | 1 min 45 s |
| test: 480x270, 16 samples | 14 s (the picture itself 4.4 s) |
| 4 stills, 1920x1080, 128-192 samples | 1 min 44 s in all: 12-16 s a picture, plus 4-13 s to build the scene |
| film, 936 frames, 1920x1080, 32 samples + denoiser | 4.2-5.1 s a frame: about 70 min of rendering, 80-90 min in one go |
| check for broken frames, music, join to film.mp4 | about 1 min |

The film here took three runs (about 100 min in all): the PC crashed once and Blender crashed on several shots. No frame was broken
(`film_check.py`: 936 frames, 0 broken) and no frame was rendered twice.

What went wrong on that PC, and what `run.ps1` now does about it:
- **Blender did not start** ("side-by-side configuration is incorrect"). The script was started from the Claude
  desktop app, a packaged (Microsoft Store style) app: Windows redirects what such an app writes under
  `%LOCALAPPDATA%` into the app's own folder, and Blender then cannot find its runtime folders. `setup` notices and
  moves the cache to `%USERPROFILE%\house-cache`. From a plain Command Prompt the cache stays in `%LOCALAPPDATA%`.
- **The PC went to sleep** after 20 idle minutes, mid-render (and crashed doing so). The script now asks Windows to
  stay awake while it runs. No setting is changed.
- **Blender crashed at the start of a shot**, about one start in four (access violation in OpenColorIO at the first
  frame's save, once an illegal instruction). The script starts the shot again, up to four times.
- **The joined film had damaged frames**, a different number on each run, though every frame on disk was good.
  That PC's processor gives wrong results on its fast cores. `HOUSE_CPUS=FFFF0000` (only the 16 efficiency cores of
  an i9-13900K) gave no errors and the same film twice. `join` now warns when ffmpeg reports read errors.
  On a healthy PC none of this is needed.

## Steps and settings

`run.sh setup | test | stills | speed | film | all` (`all` = setup, test, stills, speed). Several steps run in order.

- `test` tries OptiX, then CUDA, and stops if neither works, instead of rendering for weeks on the processor.
- `stills` skips pictures already made.
- `film` renders `tools/blender/film_shots.py` in passes: every 8th frame, every 2nd, then all. It stops
  `FILM_HOURS` after the start (default 10) and joins what it has, repeating the last frame where one is missing. Run it
  again and it continues from the frames on disk.
- Before joining, `film` looks for broken frames (`tools/blender/film_check.py`: black walls, lamps off), deletes them
  and renders them once more. `report.txt` names them.

On a processor alone (how the first cut was made on 2 Dec 2026):

```bash
HOUSE_DEVICE=CPU FILM_RES=1280x720 FILM_SAMPLES=16 FILM_ARGS="--cheap marked" bash tools/kaggle/run.sh setup film
```
