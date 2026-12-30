# Installs the real installer on real Windows and uses the app the way a person would.
$ErrorActionPreference = 'Stop'
$shots = "$PWD\out"; New-Item -ItemType Directory -Force $shots | Out-Null; $env:SHOTS = $shots
$app = "$env:LOCALAPPDATA\Programs\ShortVideoMaker"; $lnk = "$([Environment]::GetFolderPath('Desktop'))\Short Video Maker.lnk"
$env:D = "$env:LOCALAPPDATA\ShortVideoMakerData"; $env:V = "$([Environment]::GetFolderPath('MyVideos'))\Short Video Maker"; $env:F = "$app\ffmpeg\ffmpeg.exe"
$env:PYTHONUTF8 = '1'; $env:CHANNEL = 'msedge'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
function Shot($n) { $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $i = New-Object Drawing.Bitmap $b.Width, $b.Height; [Drawing.Graphics]::FromImage($i).CopyFromScreen(0, 0, 0, 0, $i.Size); $i.Save("$shots\$n.png"); $i.Dispose() }
function Running { @(Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$app*" }).Count }
function CloseWindow { Get-Process msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*Short Video Maker*' } | ForEach-Object { "closing window: $($_.MainWindowTitle)"; $_.CloseMainWindow() | Out-Null }
  foreach ($k in 1..60) { if (-not (Running)) { "app left $k s after its window closed"; return }; Start-Sleep 1 }; throw 'app still running after its window closed' }
function Check($what) { if ($LASTEXITCODE) { Get-Content "$env:D\log.txt" -Tail 60; throw "$what failed" } }

"Windows: $((Get-CimInstance Win32_OperatingSystem).Caption), $((Get-CimInstance Win32_Processor).Name), $env:NUMBER_OF_PROCESSORS threads"
$t = Get-Date; Start-Process -Wait "dist\Short Video Maker Setup.exe" /S; "installed in $([int]((Get-Date) - $t).TotalSeconds) s"
if (-not (Test-Path $lnk)) { throw 'no desktop icon' }

& "$app\python\python.exe" -I tests\short_script.py; Check "script test"
"--- stand-in services, opened from the desktop icon"
$mock = Start-Process "$app\python\python.exe" "-I", "tests\mock.py", "8901", "0.4", "`"$env:F`"" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$shots\mock.txt"
function Fake { $m = 'http://127.0.0.1:8901'; $env:SVM_IMG_URL = $env:SVM_TXT_URL = $env:SVM_CF_URL = $env:SVM_AGNES_URL = $m; $env:SVM_UPDATE_URL = "$m/release"; $env:SVM_UPDATE_HOST = "$m/"
  $env:SVM_GAP = '0.5'; $env:SVM_GAP_IMAGE = '0.1'; $env:SVM_GAP_FILM = '0.6'; $env:SVM_GAP_FILM_SLOW = '1.2'; $env:SVM_POLL = '0.5'; $env:SVM_KNOCK = '0.5' }
Fake
Start-Process $lnk; Start-Sleep 12; Shot 'window'
if (-not (Running)) { Get-Content "$env:D\log.txt"; throw 'app did not start' }
node tests/ui.js; Check 'window test'
& "$app\python\python.exe" -I tests\flow.py; Check 'flow test'
Start-Sleep 2; Shot 'window-after'; CloseWindow

"--- folder names with accents"
$acc = "$env:PUBLIC\José Büro"; New-Item -ItemType Directory -Force $acc | Out-Null; Copy-Item -Recurse $app "$acc\app"
$od, $ov = $env:D, $env:V; $env:SVM_DATA = "$acc\data"; $env:SVM_VIDEOS = "$acc\videos"; $env:SVM_NOWINDOW = '1'; $env:D = "$acc\data"; $env:V = "$acc\videos"
$p = Start-Process "$acc\app\python\pythonw.exe" "-I -X utf8 `"$acc\app\app\main.py`"" -PassThru; Start-Sleep 6
& "$app\python\python.exe" -I tests\flow.py film; Check 'accent test'; Stop-Process $p
Remove-Item Env:SVM_*; $env:D = $od; $env:V = $ov

"--- update from inside the app"
Set-Content "$app\app\old-version-marker.txt" 'x'
$up = "$PWD\up"; New-Item -ItemType Directory -Force $up | Out-Null; Copy-Item "dist\Short Video Maker Setup.exe" "$up\setup.exe"
$env:SETUP = "$up\setup.exe"; Stop-Process $mock
# the stand-in must not run from the app's own Python, because the update replaces that
Copy-Item -Recurse "$app\python" "$up\python"; $mock = Start-Process "$up\python\python.exe" "-I", "tests\mock.py", "8901", "0.4", "`"$env:F`"" -PassThru -WindowStyle Hidden; Start-Sleep 2; Invoke-WebRequest 'http://127.0.0.1:8901/mode/newer' -UseBasicParsing | Out-Null
Fake; Start-Process $lnk; Start-Sleep 10; $old = (Get-Content "$env:D\running.json" | ConvertFrom-Json).token
Shot 'update-offer'; node tests/update.js; Check 'update test'; Start-Sleep 5; Shot 'update-running'
foreach ($k in 1..180) { Start-Sleep 1; if (-not (Test-Path "$app\app\old-version-marker.txt") -and (Test-Path "$env:D\running.json") -and ((Get-Content "$env:D\running.json" | ConvertFrom-Json).token -ne $old)) { break } }
if ($k -ge 180) { Get-Content "$env:D\log.txt" -Tail 30; Shot 'update-stuck'; throw 'the update did not finish' }
"updated and opened again after $k s"; Start-Sleep 5; Shot 'update-done'; CloseWindow; Stop-Process $mock; Remove-Item Env:SVM_*

if ($env:AGNES) {
  "--- one real film with the real service (informational)"
  Start-Process $lnk; Start-Sleep 8; & "$app\python\python.exe" -I tests\live.py; Start-Sleep 3; Shot 'window-live'
  Get-Content "$env:D\log.txt" -Tail 40 | ForEach-Object { $_.Substring(0, [Math]::Min(220, $_.Length)) }; CloseWindow
}
Copy-Item "$env:V\*.mp4" $shots

"--- uninstall"
Start-Process -Wait "$app\Uninstall.exe" /S; Start-Sleep 12
if ((Test-Path "$app\python") -or (Test-Path $lnk) -or (Test-Path $env:D)) { throw 'uninstall left files behind' }
if (-not (Get-ChildItem "$env:V\*.mp4")) { throw 'uninstall removed the videos' }
"PASSED"
