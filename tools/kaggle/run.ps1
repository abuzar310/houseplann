# Render the house on a Windows PC with an NVIDIA RTX card. Mirror of run.sh for Windows (no restart, no admin).
#
#   powershell -ExecutionPolicy Bypass -File tools\kaggle\run.ps1 [setup|test|stills|speed|film|join|all ...]
#
# Default: all film. Output goes to .\kaggle-out\ (same layout as run.sh): report.txt, stills.zip, film.mp4,
# film_sheet.jpg, out\ (with out\logs per Blender run).
#
# Overrides (environment variables): HOUSE_DEVICE (OPTIX|CUDA|CPU), HOUSE_RES, HOUSE_SAMPLES, HOUSE_SHOTS,
# HOUSE_SPEED_RES, HOUSE_SPEED_SAMPLES, HOUSE_CACHE, BLENDER_SERIES, FILM_RES, FILM_SAMPLES, FILM_STEPS,
# FILM_HOURS, FILM_ARGS, HOUSE_CPUS (a hexadecimal mask of the processor cores to use, e.g. FFFF0000).

$ErrorActionPreference = 'Continue'   # native tools write to stderr; exit codes are checked by hand
$ProgressPreference = 'SilentlyContinue'   # much faster Invoke-WebRequest downloads

$REPO = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$WORK = Join-Path $REPO 'kaggle-out'
$OUT  = Join-Path $WORK 'out'
$LOGS = Join-Path $OUT 'logs'
$REPORT = Join-Path $WORK 'report.txt'
# The cache: %LOCALAPPDATA%\house-cache, or %USERPROFILE%\house-cache once setup had to move it there (see Setup).
$HOME_CACHE = Join-Path $env:USERPROFILE 'house-cache'
$CACHE = if ($env:HOUSE_CACHE) { $env:HOUSE_CACHE } elseif (Test-Path $HOME_CACHE) { $HOME_CACHE } else { Join-Path $env:LOCALAPPDATA 'house-cache' }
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
function Blender-Version {
    # the first line of "blender --version", or nothing if Blender does not start
    try { & (BlenderExe) -b --factory-startup --version 2>$null | Select-Object -First 1 } catch { }
}
function Device { if (Test-Path "$CACHE\device") { Get-Content "$CACHE\device" } elseif ($env:HOUSE_DEVICE) { $env:HOUSE_DEVICE } else { 'OPTIX' } }

function Run-Blender([string]$log, [string[]]$bargs, [switch]$Append) {
    # Blender in the background running one script (-P), python-exit-code 1 so a Python error ends the process with 1.
    # Quote each argument: paths under the user folder can contain spaces.
    # The run writes to <log>.run (readable while it renders); at the end that becomes the log, or is added to it
    # with -Append (the film: one log per shot over all passes, as run.sh's >> does).
    $all = @('-b','--factory-startup','--python-exit-code','1','-P') + $bargs
    $argStr = ($all | ForEach-Object { if ("$_" -match '[\s"]') { '"' + ("$_" -replace '"','\"') + '"' } else { "$_" } }) -join ' '
    $p = Start-Process -FilePath (BlenderExe) -ArgumentList $argStr `
        -NoNewWindow -PassThru -Wait -RedirectStandardOutput "$log.run" -RedirectStandardError "$log.err"
    if (-not $Append) { Set-Content -Path $log -Value $null }
    foreach ($part in @("$log.run", "$log.err")) {
        if (Test-Path $part) { Get-Content $part | Add-Content -Path $log; Remove-Item $part -Force }
    }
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
        New-Item -ItemType Directory -Force -Path $tmp | Out-Null
        # Windows' own tar.exe unpacks the 7,000 files in a minute; Expand-Archive in PowerShell 5.1 takes many.
        $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
        if (Test-Path $tar) { & $tar -xf $dst -C $tmp; if ($LASTEXITCODE -ne 0) { Fail "could not unpack $zip" } }
        else { Expand-Archive -Path $dst -DestinationPath $tmp }
        $inner = Get-ChildItem $tmp | Select-Object -First 1
        Move-Item $inner.FullName $BL
        Remove-Item -Recurse -Force $tmp
        Remove-Item -Force $dst
    }
    $ver = Blender-Version
    if (-not $ver -and -not $env:HOUSE_CACHE -and $CACHE -ne $HOME_CACHE) {
        # Started from a packaged (Microsoft Store style) app, such as the Claude desktop app, Windows redirects what
        # is written under %LOCALAPPDATA% into that app's own folder. Blender then cannot find its runtime folders
        # blender.crt and blender.shared: "side-by-side configuration is incorrect". The user folder is not redirected.
        Say "Blender does not start from $CACHE (redirected by a packaged app?). Moving the cache to $HOME_CACHE"
        Move-Item $CACHE $HOME_CACHE
        $script:CACHE = $HOME_CACHE
        $script:BL = Join-Path $CACHE 'blender'
        $script:ASSETS = Join-Path $CACHE 'blender-assets'
        $ver = Blender-Version
    }
    if (-not $ver) { Fail "Blender does not start: run `"$(BlenderExe)`" -b --version in a Command Prompt to see why" }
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
        if ((Test-Path $dst) -and ((Get-Item $dst).Length -gt 0)) { Say "still ${n}: $name is already there, skipped"; continue }
        $log = Join-Path $LOGS "still-$shot.log"
        Write-Host "== rendering still ${n}: $shot at $res, $spp samples on $dev ..."
        $code = Run-Blender $log @((Join-Path $REPO 'tools\blender\build_scene.py'),'--',
            '--extra',$ASSETS,'--shot',$shot,'--res',$res,'--samples',$spp,
            '--device',$dev,'--out',$dir,'--name',$name)
        if (Select-String -Path $log -Pattern '^RENDERED' -Quiet) {
            $built = (Select-String -Path $log -Pattern 'built in [0-9.]+ s' -List).Line
            Say "still ${n}: $name rendered $(Rtime $log) (scene $built)"
        } else {
            Say "still ${n}: $shot FAILED. Last lines of out\logs\still-$shot.log:"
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

# The Python that checks and joins the film (Pillow, numpy, soundfile, ffmpeg), set up once: a venv made by Blender's
# Python; if that does not work, the packages go into Blender's own Python (our copy in the cache).
function Film-Py {
    $py = BlenderPy
    $vpy = Join-Path $CACHE 'py\Scripts\python.exe'
    $pkgs = @('pillow','numpy','soundfile','imageio-ffmpeg')
    $piplog = Join-Path $LOGS 'pip-film.log'
    if (-not (Test-Path $vpy)) {
        & $py -m venv (Join-Path $CACHE 'py') *>&1 | Out-File $piplog
        if (Test-Path $vpy) { & $vpy -m pip install -q --disable-pip-version-check @pkgs *>&1 | Out-File $piplog -Append }
    }
    if (Test-Path $vpy) {
        & $vpy -c 'import PIL, numpy, soundfile, imageio_ffmpeg' 2>$null
        if ($LASTEXITCODE -eq 0) { return $vpy }
    }
    & $py -c 'import PIL, numpy, soundfile, imageio_ffmpeg' 2>$null
    if ($LASTEXITCODE -ne 0) {
        & $py -m ensurepip -q *>&1 | Out-File $piplog -Append
        & $py -m pip install -q --disable-pip-version-check @pkgs *>&1 | Out-File $piplog -Append
    }
    return $py
}

# Broken frames (black walls, lamps off: tools\blender\film_check.py) are deleted and rendered again, once.
function Check-Film([string]$dev, [string]$res, [string]$spp) {
    $py = Film-Py
    # $fdir, not $out: PowerShell names ignore case, so a function called from here would read it as $OUT
    $fdir = Join-Path $OUT 'film'
    $check = Join-Path $REPO 'tools\blender\film_check.py'
    $bad = @(& $py $check $fdir --delete 2>>(Join-Path $LOGS 'check.log') | Where-Object { "$_" -match '^BAD' })
    if ($LASTEXITCODE -ne 0) { Say 'film: the check for broken frames FAILED (see out\logs\check.log)'; return }
    foreach ($line in $bad) {
        $parts = "$line" -split '\s+',3
        if ($parts.Count -lt 3) { continue }
        $shot = $parts[1]; $frames = $parts[2]
        Say "film: broken frames in $shot ($frames), rendering them again"
        $log = Join-Path $LOGS "film-$shot.log"
        $fargs = @((Join-Path $REPO 'tools\blender\film.py'),'--','--shot',$shot,'--extra',$ASSETS,
            '--out',$fdir,'--res',$res,'--samples',$spp,'--device',$dev,'--frames',$frames)
        if ($env:FILM_ARGS) { $fargs += $env:FILM_ARGS.Split(' ') }
        foreach ($try in 1..4) { $code = Run-Blender $log $fargs -Append; if ($code -eq 0) { break } }
        if ($code -ne 0) { Say "film: $shot FAILED (broken frames, Blender exit code $code). See out\logs\film-$shot.log" }
    }
    if ($bad.Count -eq 0) { Say 'film: no broken frames found'; return }
    $still = @(& $py $check $fdir 2>>(Join-Path $LOGS 'check.log') | Where-Object { "$_" -match '^BAD' })
    if ($still.Count -gt 0) { Say ("film: frames still broken after a second render: {0}" -f ($still -join '; ')) }
    else { Say 'film: the broken frames are good after the second render' }
}

function Join-Film {
    $vpy = Film-Py
    $env:FFMPEG = (& $vpy -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>$null)
    $music = $null
    $barsLine = (& $vpy (Join-Path $REPO 'tools\blender\film_shots.py') music) -split '\s+'
    $bars = $barsLine[0]; $swell = $barsLine[1]
    $fdir = Join-Path $OUT 'film'
    $musicPath = Join-Path $OUT 'music.wav'
    & $vpy (Join-Path $REPO 'tools\film_music.py') $musicPath --bars $bars --lift 999 --swell $swell *>&1 | Tee-Object (Join-Path $LOGS 'music.log') | Out-Null
    if (Test-Path $musicPath) { $music = $musicPath } else { Say "no music (see out\logs\music.log)" }

    $aargs = @((Join-Path $REPO 'tools\blender\film_assemble.py'),$fdir,(Join-Path $WORK 'film.mp4'),'--sheet',(Join-Path $WORK 'film_sheet.jpg'))
    if ($music) { $aargs += @('--music',$music) }
    & $vpy @aargs 2>&1 | Tee-Object (Join-Path $LOGS 'assemble.log') | Out-Null
    $line = (Select-String -Path (Join-Path $LOGS 'assemble.log') -Pattern '^FILM' -List).Line
    if ($line) { Say $line } else { Say 'joining the film FAILED. Last lines:'; Get-Content (Join-Path $LOGS 'assemble.log') -Tail 6 | ForEach-Object { Say $_ } }
    # ffmpeg says so when it cannot read a frame; the film then has damaged frames. Seen on a PC whose frames on disk
    # were all good: an unstable processor (the count changed from run to run; none with HOUSE_CPUS set to its
    # efficiency cores).
    $errs = @(Select-String -Path (Join-Path $LOGS 'assemble.log') -Pattern 'inflate returned|Error submitting packet').Count
    if ($errs -gt 0) { Say "WARNING: the film has damaged frames (ffmpeg reported $errs read errors, see out\logs\assemble.log). Run 'join' again; if the number changes, the processor is unstable: set HOUSE_CPUS (see the top of run.ps1)" }
}

function Film {
    $dev = Device
    $res = if ($env:FILM_RES) { $env:FILM_RES } else { '1920x1080' }
    $spp = if ($env:FILM_SAMPLES) { $env:FILM_SAMPLES } else { '32' }
    $steps = if ($env:FILM_STEPS) { $env:FILM_STEPS.Split(' ') } else { @('8','2','1') }
    $hours = if ($env:FILM_HOURS) { [double]$env:FILM_HOURS } else { 10.0 }
    # epoch seconds (UTC), as film.py's --deadline expects: both sides in UTC, or the time zone shifts the deadline
    $epoch = New-Object DateTime 1970,1,1,0,0,0,([DateTimeKind]::Utc)
    $deadline = [long]($RUN_START.ToUniversalTime().AddHours($hours) - $epoch).TotalSeconds
    Say ("film: $res, $spp samples on $dev, passes {0}, until {1}" -f ($steps -join ' '), $RUN_START.AddHours($hours).ToString('HH:mm'))
    $fdir = Join-Path $OUT 'film'
    New-Item -ItemType Directory -Force -Path $fdir | Out-Null
    $shots = Shot-Ids
    foreach ($step in $steps) {
        foreach ($shot in $shots) {
            if ((Get-Date).Subtract($RUN_START).TotalHours -ge $hours) { break }
            $log = Join-Path $LOGS "film-$shot.log"
            Write-Host "== film: $shot, every $step frame(s) ..."
            $fargs = @((Join-Path $REPO 'tools\blender\film.py'),'--','--shot',$shot,'--extra',$ASSETS,
                '--out',$fdir,'--res',$res,'--samples',$spp,'--device',$dev,'--step',$step,'--deadline',$deadline)
            if ($env:FILM_ARGS) { $fargs += $env:FILM_ARGS.Split(' ') }
            # Blender can crash as it starts a shot (seen on Windows: an access violation in OpenColorIO at the first
            # frame's save, about one start in four). The frames on disk are kept, so start the shot again.
            foreach ($try in 1..4) {
                $code = Run-Blender $log $fargs -Append
                if ($code -eq 0) { break }
                Say "film: $shot stopped (pass $step, try $try of 4, Blender exit code $code)"
            }
            if ($code -ne 0) {
                Say "film: $shot FAILED (pass $step). Last lines of out\logs\film-$shot.log:"
                Get-Content $log -Tail 6 | ForEach-Object { Say $_ }
            }
        }
        $frames = @(Get-ChildItem $fdir -Recurse -Filter 'f*.png' -ErrorAction SilentlyContinue).Count
        $rate = Get-ChildItem $LOGS -Filter 'film-*.log' | Sort-Object LastWriteTime | Select-String -Pattern 'DONE' |
                Select-Object -Last 1 | ForEach-Object { if ($_.Line -match '[0-9.]+ s a frame') { $Matches[0] } }
        if (-not $rate) { $rate = '?' }
        Say "film pass $step done: $frames frames on disk, $rate (last shot)"
    }
    Check-Film $dev $res $spp
    Join-Film
}

$todo = if ($args.Count -eq 0) { @('all','film') } else { $args }
foreach ($step in $todo) {
    if (@('setup','test','stills','speed','film','join','all') -notcontains $step) {
        Write-Host "usage: run.ps1 [setup|test|stills|speed|film|join|all ...]"; exit 2
    }
}
# Keep the PC awake while this script runs: an idle PC goes to sleep in the middle of a two-hour render. This is a
# request by this process only (no setting is changed) and ends when the script ends.
try {
    Add-Type -Namespace House -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
    [House.Power]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
} catch { Write-Host "== could not ask Windows to stay awake: $($_.Exception.Message)" }
# HOUSE_CPUS: a hexadecimal mask of the processor cores this script and what it starts may use, e.g. FFFF0000 for
# the 16 efficiency cores of an i9-13900K (logical processors 16-31). For a PC whose fast cores give wrong results.
if ($env:HOUSE_CPUS) {
    try { (Get-Process -Id $PID).ProcessorAffinity = [IntPtr][Convert]::ToInt64($env:HOUSE_CPUS, 16); Write-Host "== using processor cores $($env:HOUSE_CPUS)" }
    catch { Write-Host "== could not set HOUSE_CPUS: $($_.Exception.Message)" }
}
# Python run through a pipe on Windows writes in the ANSI code page and fails on other characters: use UTF-8.
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'
foreach ($step in $todo) {
    $t0 = Get-Date
    switch ($step) {
        'setup'  { Setup }
        'test'   { GpuTest }
        'stills' { Stills }
        'speed'  { Speed }
        'film'   { Film }
        'join'   { Join-Film }
        'all'    { Setup; GpuTest; Stills; Speed }
    }
    $took = (Get-Date) - $t0
    Say ("step '{0}' took {1} min {2} s" -f $step, [int][math]::Floor($took.TotalMinutes), $took.Seconds)
}
Say ("finished '{0}'. Files are in {1}: report.txt, stills.zip, film.mp4, out\" -f ($todo -join ' '), $WORK)
