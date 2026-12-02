# Rendering on a free Kaggle GPU

Kaggle notebooks give about 30 free GPU hours a week (two NVIDIA T4 cards, sessions up to 12 hours). `run.sh`
downloads Blender 5.2 and the Poly Haven models, finds the graphics card, renders the four final pictures and times
film frames. Blender uses both T4 cards.

## Once: the account
1. Sign up at kaggle.com (Register, then "Register with Google" works).
2. Verify your phone: profile picture (top right) > Settings > Phone verification. Without it Kaggle does not allow
   the GPU or the internet in a notebook.

## Each time: the notebook
1. Create > New Notebook.
2. Settings (menu at the top, or the panel on the right):
   - **Accelerator: GPU T4 x2**;
   - **Internet: on**.
3. Paste this into the first cell and run it (the play button, or Shift+Enter):

   ```
   !rm -rf /tmp/houseplann && git clone -q --depth 1 -b claude/beautiful-hopper-jg2dsk https://github.com/abuzar310/houseplann /tmp/houseplann
   !bash /tmp/houseplann/tools/kaggle/run.sh all
   ```

   It prints a line for each step. Setup takes a few minutes, then the test picture, the four pictures and the
   speed test.
4. When it says `finished`, open the Output panel on the right (`/kaggle/working`) and download `stills.zip` and
   `report.txt`.
5. **Stop the session** (the power button at the top) as soon as you have the files. The weekly GPU hours count
   while a session is open, even when nothing runs.

For a long render you do not want to watch: Save Version > "Save & Run All (Commit)". Kaggle then runs the notebook
in the background, up to 12 hours, with the browser closed, and keeps `/kaggle/working` as that version's output.

## What `report.txt` says
- `GPU:` the cards Kaggle gave (two Tesla T4 lines).
- `OK: render device: OPTIX: Tesla T4, Tesla T4`: Blender found both cards. If OptiX fails it tries CUDA. If both
  fail it stops instead of rendering on the CPU.
- One line per picture with its render time.
- `film frame at 1920x1080, 32 samples: N s`, and the same at 96 samples, with the time for the whole ~93 s film. This
  decides the film's quality setting and how many sessions it needs.

Steps can be run on their own: `run.sh setup`, `test`, `stills`, `speed`. Pictures already in
`/kaggle/working/out/stills` are skipped, but `/kaggle/working` is empty in a new session unless the notebook was saved
with its output.
