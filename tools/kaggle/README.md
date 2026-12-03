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
