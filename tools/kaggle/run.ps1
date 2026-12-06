# Render the house on a Windows PC with an NVIDIA RTX card. Mirror of run.sh for Windows (no restart, no admin).
#
#   powershell -ExecutionPolicy Bypass -File tools\kaggle\run.ps1 [setup|test|stills|speed|film|join|all ...]
#
# Default: all film. Output goes to .\kaggle-out\ (same layout as run.sh): report.txt, stills.zip, film.mp4,
# film_sheet.jpg, out\ (with out\logs per Blender run).
#
# Overrides (environment variables): HOUSE_DEVICE (OPTIX|CUDA|CPU), HOUSE_RES, HOUSE_SAMPLES, HOUSE_SHOTS,
# HOUSE_SPEED_RES, HOUSE_SPEED_SAMPLES, HOUSE_CACHE, BLENDER_SERIES, FILM_RES, FILM_SAMPLES, FILM_STEPS,
# FILM_HOURS, FILM_ARGS.

$ErrorActionPreference = 'Continue'   # native tools write to stderr; exit codes are checked by hand
$ProgressPreference = 'SilentlyContinue'   # much faster Invoke-WebRequest downloads

$REPO = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$WORK = Join-Path $REPO 'kaggle-out'
$OUT  = Join-Path $WORK 'out'
$LOGS = Join-Path $OUT 'logs'
$REPORT = Join-Path $WORK 'report.txt'
$CACHE = if ($env:HOUSE_CACHE) { $env:HOUSE_CACHE } else { Join-Path $env:LOCALAPPDATA 'house-cache' }
$BL    = Join-Path $CACHE 'blender'
$ASSETS = Join-Path $CACHE 'blender-assets'
$SERIES = if ($env:BLENDER_SERIES) { $env:BLENDER_SERIES } else { '5.2' }
$FILM_FRAMES = 2232
$RUN_START = Get-Date
foreach ($d in @($OUT, $LOGS, $CACHE)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }

function Say($msg) { $line = "== $msg"; Write-Host $line; Add-Content -Path $REPORT -Value $line }
function Fail($msg) { Say "STOPPED: $msg"; exit 1 }
function BlenderExe { Join-Path $BL 'blender.exe' }
function BlenderPy  { Join-Path $BL "$SERIES\python\bin\python.exe" }
function Device { if (Test-Path "$CACHE\device") { Get-Content "$CACHE\device" } elseif ($env:HOUSE_DEVICE) { $env:HOUSE_DEVICE } else { 'OPTIX' } }

function Run-Blender([string]$log, [string[]]$bargs) {
    # Blender is background, python-exit-code 1 so a Python error ends the process with 1.
    # Quote each argument: paths under the user folder can contain spaces.
    $all = @('-b','--factory-startup','--python-exit-code','1') + $bargs
    $argStr = ($all | ForEach-Object { if ("$_" -match '[\s"]') { '"' + ("$_" -replace '"','\"') + '"' } else { "$_" } }) -join ' '
    $p = Start-Process -FilePath (BlenderExe) -ArgumentList $argStr `
        -NoNewWindow -PassThru -Wait -RedirectStandardOutput $log -RedirectStandardError "$log.err"
    if (Test-Path "$log.err") { Get-Content "$log.err" | Add-Content -Path $log; Remove-Item "$log.err" -Force }
    return $p.ExitCode
}

function Rtime([string]$log) {
    $m = Select-String -Path $log -Pattern '^RENDERED.*in ([0-9.]+) s' -List
    if ($m) { "in $($m.Matches.Groups[1].Value) s" } else { '' }
}

function Setup {
    Say ("setup {0}, repo {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm'), (git -C $REPO rev-parse --short HEAD 2>$null))
    # Card
    $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if ($smi) {
        nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | ForEach-Object { Say "GPU: $_" }
    } else { Say 'WARNING: nvidia-smi not found. Install the latest NVIDIA Game Ready driver.' }

    # Blender portable zip
    if (-not (Test-Path (BlenderExe))) {
        $idx = Invoke-WebRequest -UseBasicParsing "https://download.blender.org/release/Blender$SERIES/"
        $zip = ($idx.Content | Select-String -Pattern "blender-$SERIES\.[0-9]+-windows-x64\.zip" -AllMatches).Matches.Value |
               Sort-Object -Unique | Select-Object -Last 1
        if (-not $zip) { Fail 'could not find a Windows build on download.blender.org' }
        Say "downloading $zip"
        $dst = Join-Path $CACHE $zip
        Invoke-WebRequest -UseBasicParsing "https://download.blender.org/release/Blender$SERIES/$zip" -OutFile $dst
        if (Test-Path $BL) { Remove-Item -Recurse -Force $BL }
        $tmp = Join-Path $CACHE 'blender-unzip'; if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
        Expand-Archive -Path $dst -DestinationPath $tmp
        $inner = Get-ChildItem $tmp | Select-Object -First 1
        Move-Item $inner.FullName $BL
        Remove-Item -Recurse -Force $tmp
        Remove-Item -Force $dst
    }
    $ver = & (BlenderExe) -b --factory-startup --version 2>&1 | Select-Object -First 1
    Say $ver

    # Shapely into Blender's Python
    $py = BlenderPy
    if (-not (Test-Path $py)) { Fail "Blender's own Python not found at $py" }
    & $py -c 'import shapely' 2>$null
    if ($LASTEXITCODE -ne 0) {
        & $py -m ensurepip -q 2>&1 | Out-Null
        & $py -m pip install -q --disable-pip-version-check shapely 2>&1 | Tee-Object (Join-Path $LOGS 'pip.log') | Out-Null
        & $py -c 'import shapely' 2>$null
        if ($LASTEXITCODE -ne 0) { Fail 'could not add shapely to Blender''s Python (see out\logs\pip.log)' }
    }

    # Poly Haven models
    & $py (Join-Path $REPO 'tools\blender\fetch_assets.py') $ASSETS *>&1 | Tee-Object (Join-Path $LOGS 'assets.log') | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail 'could not download the Poly Haven models (see out\logs\assets.log)' }
    Say 'Blender, shapely and the Poly Haven models are ready'
}

function GpuTest {
    $tried = if ($env:HOUSE_DEVICE) { $env:HOUSE_DEVICE.Split(' ') } else { @('OPTIX','CUDA') }
    foreach ($dev in $tried) {
        $log = Join-Path $LOGS "test-$dev.log"
        Say "test render on $dev (the first GPU render can spend a few minutes preparing the card)"
        $code = Run-Blender $log @((Join-Path $REPO 'tools\blender\build_scene.py'),'--',
            '--extra',$ASSETS,'--shot','living','--res','480x270','--samples','16',
            '--device',$dev,'--out',(Join-Path $OUT 'test'),'--name',"test-$dev.png")
        $line = (Select-String -Path $log -Pattern 'render device:' -List).Line
        $img  = Join-Path $OUT "test\test-$dev.png"
        $ok = (Select-String -Path $log -Pattern '^RENDERED' -Quiet) -and
              (($dev -eq 'CPU') -or ($line -notmatch 'CPU')) -and
              -not (Select-String -Path $log -Pattern '(optix|cuda).*(error|fail)|failed to (create|load|compile)|out of memory' -Quiet) -and
              (Test-Path $img) -and ((Get-Item $img).Length -gt 20000)
        if ($ok) {
            Set-Content -Path (Join-Path $CACHE 'device') -Value $dev
            Say "OK: $line; test picture rendered $(Rtime $log)"
            return
        }
        Say "$dev did not work ($line)"
        Get-Content $log -Tail 4 | ForEach-Object { Say $_ }
    }
    Fail 'no graphics card worked, and the CPU would take weeks.'
}

function Stills {
    $dev = Device
    $res = if ($env:HOUSE_RES) { $env:HOUSE_RES } else { '1920x1080' }
    $shots = if ($env:HOUSE_SHOTS) { $env:HOUSE_SHOTS.Split(' ') } else { @('master','kitchen','living','front') }
    $dir = Join-Path $OUT 'stills'
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $n = 0
    foreach ($shot in $shots) {
        $n += 1
        $spp = if ($shot -eq 'front') { 192 } else { 128 }
        if ($env:HOUSE_SAMPLES) { $spp = [int]$env:HOUSE_SAMPLES }
        $name = "$shot-$res-${spp}spp.png"
        $dst  = Join-Path $dir $name
        if (Test-Path $dst) { Say "still $n: $name is already there, skipped"; continue }
        $log = Join-Path $LOGS "still-$shot.log"
        Write-Host "== rendering still $n: $shot at $res, $spp samples on $dev ..."
        $code = Run-Blender $log @((Join-Path $REPO 'tools\blender\build_scene.py'),'--',
            '--extra',$ASSETS,'--shot',$shot,'--res',$res,'--samples',$spp,
            '--device',$dev,'--out',$dir,'--name',$name)
        if (Select-String -Path $log -Pattern '^RENDERED' -Quiet) {
            $built = (Select-String -Path $log -Pattern 'built in [0-9.]+ s' -List).Line
            Say "still $n: $name rendered $(Rtime $log) ($built)"
        } else {
            Say "still $n: $shot FAILED. Last lines of out\logs\still-$shot.log:"
            Get-Content $log -Tail 6 | ForEach-Object { Say $_ }
        }
    }
    $zip = Join-Path $WORK 'stills.zip'
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path (Join-Path $dir '*.png') -DestinationPath $zip
    Say 'pictures zipped: stills.zip'
}

function Speed {
    $dev = Device
    $res = if ($env:HOUSE_SPEED_RES) { $env:HOUSE_SPEED_RES } else { '1920x1080' }
    $w,$h = $res.Split('x')
    $spps = if ($env:HOUSE_SPEED_SAMPLES) { $env:HOUSE_SPEED_SAMPLES.Split(' ') } else { @('32','96') }
    foreach ($spp in $spps) {
        $log = Join-Path $LOGS "speed-${spp}spp.log"
        Write-Host "== timing film frames at $res, $spp samples on $dev ..."
        $env:HOUSE_REPO = $REPO; $env:HOUSE_EXTRA_ASSETS = $ASSETS; $env:HOUSE_DEVICE = $dev
        Run-Blender $log @((Join-Path $REPO 'tools\blender\film_tests\cycles_anim.py'),'--','-',(Join-Path $OUT 'speed'),$w,$h,$spp,'1,37,72','--seed','fixed','--prefix',"speed-${spp}spp") | Out-Null
        $mean = (Select-String -Path $log -Pattern 'rest mean ([0-9.]+)' -List).Matches.Groups[1].Value
        if ($mean) {
            $hours = [math]::Round(([double]$mean) * $FILM_FRAMES / 3600, 1)
            Say "film frame at $res, $spp samples: $mean s. The ~93 s film ($FILM_FRAMES frames) would take about $hours h"
        } else {
            Say "speed test at $spp samples FAILED. Last lines:"
            Get-Content $log -Tail 6 | ForEach-Object { Say $_ }
        }
    }
}

function Shot-Ids {
    $py = BlenderPy
    (& $py (Join-Path $REPO 'tools\blender\film_shots.py') ids) -split '\s+' | Where-Object { $_ }
}

function Check-Film([string]$dev, [string]$res, [string]$spp) {
    $py = BlenderPy
    $out = Join-Path $OUT 'film'
    $bad = (& $py (Join-Path $REPO 'tools\blender\film_check.py') $out --delete 2>>(Join-Path $LOGS 'check.log')) | Select-String '^BAD'
    foreach ($line in $bad) {
        $parts = $line.Line -split '\s+',3
        if ($parts.Count -lt 3) { continue }
        $shot = $parts[1]; $frames = $parts[2]
        Say "film: broken frames in $shot ($frames), rendering them again"
        $log = Join-Path $LOGS "film-$shot.log"
        Run-Blender $log @((Join-Path $REPO 'tools\blender\film.py'),'--','--shot',$shot,'--extra',$ASSETS,
            '--out',$out,'--res',$res,'--samples',$spp,'--device',$dev,'--frames',$frames) | Out-Null
    }
}

function Join-Film {
    $py = BlenderPy
    # Set up a venv with Pillow, numpy, soundfile, imageio-ffmpeg (once)
    $venv = Join-Path $CACHE 'py'
    $vpy = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path $vpy)) {
        & $py -m venv $venv 2>&1 | Out-Null
        & $vpy -m pip install -q --disable-pip-version-check pillow numpy soundfile imageio-ffmpeg 2>&1 | Tee-Object (Join-Path $LOGS 'pip-film.log') | Out-Null
    }
    $env:FFMPEG = (& $vpy -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>$null)
    $music = $null
    $barsLine = (& $vpy (Join-Path $REPO 'tools\blender\film_shots.py') music) -split '\s+'
    $bars = $barsLine[0]; $swell = $barsLine[1]
    $out = Join-Path $OUT 'film'
    $musicPath = Join-Path $OUT 'music.wav'
    & $vpy (Join-Path $REPO 'tools\film_music.py') $musicPath --bars $bars --lift 999 --swell $swell *>&1 | Tee-Object (Join-Path $LOGS 'music.log') | Out-Null
    if (Test-Path $musicPath) { $music = $musicPath } else { Say "no music (see out\logs\music.log)" }

    $aargs = @((Join-Path $REPO 'tools\blender\film_assemble.py'),$out,(Join-Path $WORK 'film.mp4'),'--sheet',(Join-Path $WORK 'film_sheet.jpg'))
    if ($music) { $aargs += @('--music',$music) }
    & $vpy @aargs 2>&1 | Tee-Object (Join-Path $LOGS 'assemble.log') | Out-Null
    $line = (Select-String -Path (Join-Path $LOGS 'assemble.log') -Pattern '^FILM' -List).Line
    if ($line) { Say $line } else { Say 'joining the film FAILED. Last lines:'; Get-Content (Join-Path $LOGS 'assemble.log') -Tail 6 | ForEach-Object { Say $_ } }
}

function Film {
    $dev = Device
    $res = if ($env:FILM_RES) { $env:FILM_RES } else { '1920x1080' }
    $spp = if ($env:FILM_SAMPLES) { $env:FILM_SAMPLES } else { '32' }
    $steps = if ($env:FILM_STEPS) { $env:FILM_STEPS.Split(' ') } else { @('8','2','1') }
    $hours = if ($env:FILM_HOURS) { [double]$env:FILM_HOURS } else { 10.0 }
    $deadline = [int]($RUN_START.AddHours($hours) - (Get-Date '1970-01-01Z').ToUniversalTime()).TotalSeconds
    Say ("film: $res, $spp samples on $dev, passes {0}, until {1}" -f ($steps -join ' '), $RUN_START.AddHours($hours).ToString('HH:mm'))
    $out = Join-Path $OUT 'film'
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $shots = Shot-Ids
    foreach ($step in $steps) {
        foreach ($shot in $shots) {
            if ((Get-Date).Subtract($RUN_START).TotalHours -ge $hours) { break }
            $log = Join-Path $LOGS "film-$shot.log"
            Write-Host "== film: $shot, every $step frame(s) ..."
            $fargs = @((Join-Path $REPO 'tools\blender\film.py'),'--','--shot',$shot,'--extra',$ASSETS,
                '--out',$out,'--res',$res,'--samples',$spp,'--device',$dev,'--step',$step,'--deadline',$deadline)
            if ($env:FILM_ARGS) { $fargs += $env:FILM_ARGS.Split(' ') }
            $code = Run-Blender $log $fargs
            if ($code -ne 0) {
                Say "film: $shot FAILED (pass $step). Last lines of out\logs\film-$shot.log:"
                Get-Content $log -Tail 6 | ForEach-Object { Say $_ }
            }
        }
        $frames = (Get-ChildItem $out -Recurse -Filter 'f*.png' -ErrorAction SilentlyContinue).Count
        Say "film pass $step done: $frames frames on disk"
    }
    Check-Film $dev $res $spp
    Join-Film
}

$todo = if ($args.Count -eq 0) { @('all','film') } else { $args }
foreach ($step in $todo) {
    switch ($step) {
        'setup'  { Setup }
        'test'   { GpuTest }
        'stills' { Stills }
        'speed'  { Speed }
        'film'   { Film }
        'join'   { Join-Film }
        'all'    { Setup; GpuTest; Stills; Speed }
        default  { Write-Host "usage: run.ps1 [setup|test|stills|speed|film|join|all ...]"; exit 2 }
    }
}
Say ("finished '{0}'. Files are in {1}: report.txt, stills.zip, film.mp4, out\" -f ($todo -join ' '), $WORK)
