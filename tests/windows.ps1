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

& "$app\python\python.exe" -I tests\short_script.py; Check "short script test"
"--- stand-in services, opened from the desktop icon"
$mock = Start-Process "$app\python\python.exe" "-I", "tests\mock.py", "8901", "0.4" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$shots\mock.txt"
$env:SVM_IMG_URL = $env:SVM_TXT_URL = $env:SVM_CF_URL = 'http://127.0.0.1:8901'; $env:SVM_GAP = '0.5'
Start-Process $lnk; Start-Sleep 15; Shot 'window'
if (-not (Running)) { Get-Content "$env:D\log.txt"; throw 'app did not start' }
node tests/ui.js; Check 'window test'
& "$app\python\python.exe" -I tests\flow.py; Check 'flow test'
Start-Sleep 2; Shot 'window-after'; CloseWindow
Remove-Item Env:SVM_IMG_URL, Env:SVM_TXT_URL, Env:SVM_CF_URL, Env:SVM_GAP

"--- folder names with accents"
$acc = "$env:PUBLIC\José Büro"; New-Item -ItemType Directory -Force $acc | Out-Null; Copy-Item -Recurse $app "$acc\app"
$ov, $od = $env:V, $env:D; $env:SVM_DATA = "$acc\data"; $env:SVM_VIDEOS = "$acc\videos"; $env:SVM_NOWINDOW = '1'; $env:SVM_IMG_URL = $env:SVM_TXT_URL = $env:SVM_CF_URL = 'http://127.0.0.1:8901'; $env:SVM_GAP = '0.5'
$p = Start-Process "$acc\app\python\pythonw.exe" "-I -X utf8 `"$acc\app\app\main.py`"" -PassThru; Start-Sleep 5; $env:D = "$acc\data"
node tests/ui.js; Check 'accent test'; Stop-Process $p
Remove-Item Env:SVM_*; $env:D = $od; Stop-Process $mock

"--- live free services, no key (informational)"
Start-Process $lnk; Start-Sleep 8; & "$app\python\python.exe" -I tests\live.py; Start-Sleep 4; Shot 'window-live'
Get-Content "$env:D\log.txt" -Tail 25 | ForEach-Object { $_.Substring(0, [Math]::Min(220, $_.Length)) }
Copy-Item "$env:V\*.mp4" $shots; CloseWindow

"--- uninstall"
Start-Process -Wait "$app\Uninstall.exe" /S; Start-Sleep 12
if ((Test-Path "$app\python") -or (Test-Path $lnk) -or (Test-Path $env:D)) { throw 'uninstall left files behind' }
if (-not (Get-ChildItem "$env:V\*.mp4")) { throw 'uninstall removed the videos' }
"PASSED"
