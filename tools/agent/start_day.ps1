# Morning start (Sun-Thu): VPN (Hiddify), Telegram, the agent, then the approval reminder. Sends no email.
$d = $PSScriptRoot
$log = Join-Path $d 'start_day.log'
function Write-Day($m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $m" | Add-Content $log -Encoding utf8 }
# the agent starts every day; only the approval reminder below is Sun-Thu

if (-not (Get-Process Hiddify -ErrorAction SilentlyContinue)) { Start-Process 'C:\Program Files\Hiddify\Hiddify.exe'; Write-Day 'Hiddify started' }

$ok = $false
foreach ($i in 1..18) {
    & curl.exe -s -o NUL --max-time 8 -x http://127.0.0.1:12334 https://api.telegram.org
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Start-Sleep -Seconds 10
}
if (-not $ok) {
    Write-Day 'VPN not connected'
    (New-Object -ComObject WScript.Shell).Popup('Hiddify is not connected. Press Connect, then the bot will start Telegram.', 600, 'FAII outreach', 48) | Out-Null
}

$tg = "$env:APPDATA\Telegram Desktop\Telegram.exe"
if (-not (Get-Process Telegram -ErrorAction SilentlyContinue) -and (Test-Path $tg)) { Start-Process $tg }

# one agent only: two pollers on the same bot token conflict
if (-not (Get-CimInstance Win32_Process -Filter "Name='python.exe' AND CommandLine LIKE '%agent.py%'")) {
    Start-Process (Join-Path $d 'run.bat') -WorkingDirectory $d -WindowStyle Minimized
    Write-Day 'agent started'
}

$h = (Get-Date).Hour
if ($h -ge 8 -and $h -lt 11 -and (Get-Date).DayOfWeek -notin 'Friday', 'Saturday') {
    Start-Sleep -Seconds 20
    Set-Location $d
    $env:PYTHONIOENCODING = 'utf-8'
    & (Join-Path $d '.venv\Scripts\python.exe') daily_auto.py remind | ForEach-Object { Write-Day $_ }
}
