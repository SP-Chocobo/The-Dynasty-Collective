# Pulls the latest code, installs any new/changed dependencies, and starts the app.
# Double-click `start.bat` instead of running this by hand if you would rather not
# think about PowerShell's execution policy.
#
# IT STARTS THE WEB SERVER, which is the app. This script used to end in
# `streamlit run app.py`, and kept ending there for a month after the web front end
# became the thing actually in use -- so the one launcher a returning user would reach
# for started the wrong program. Pass -Streamlit for the old interface, which still
# holds the surfaces the web server has not been given: key entry, The Prytaneum, and
# changing a previous pick. NOT rooms -- all seven rooms have been served since `#444`, and
# this line said "rooms" until `#420`. It then named "draft history, the Decision Log and parts
# of League Controls" and said "all five rooms" until `#449` -- the same sentence as its `.sh`
# twin, stale in the same two ways, which is what one fact in two files does (`#126`).
#
# Your own data (data/, .env) is never touched by this - it is all gitignored, so
# pulling new code never overwrites your leagues, your identity file, or your keys.

param(
    [switch]$Streamlit,   # start the old Streamlit interface instead of the web server
    [switch]$NoBrowser,   # do not open a browser window
    [switch]$Lan          # listen on every interface, not just this machine -- see below
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host "Pulling latest changes..." -ForegroundColor Cyan
# NON-FATAL. Being offline, or on a plane, is not a reason to refuse to start an app whose
# whole point is that it runs locally against data already on this machine.
try { git pull } catch {
    Write-Host "  (could not pull - carrying on with the version already here)" -ForegroundColor Yellow
}

if (-not (Test-Path ".venv")) {
    Write-Host "No virtual environment found - creating one..." -ForegroundColor Yellow
    python -m venv .venv
}

Write-Host "Activating virtual environment..." -ForegroundColor Cyan
. .venv\Scripts\Activate.ps1

Write-Host "Installing/updating dependencies..." -ForegroundColor Cyan
pip install -r requirements.txt --quiet

# #113 / §19.5 -- see update_and_run.sh for the reasoning, which is identical. Warns rather than
# blocks: this is somebody's own copy of their own app, and refusing to start it mid-draft is a
# worse failure than starting it with a problem they were told about.
# No figure here, deliberately -- see update_and_run.sh for the reasoning (`#462`).
Write-Host "Running the fast test tier. This takes SEVERAL MINUTES -- it has not frozen." -ForegroundColor Cyan
$fastTier = python suite_taxonomy.py --tier fast
python -m unittest $fastTier.Split(" ") 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "  !! The fast test tier FAILED on this version. The app will still start, but" -ForegroundColor Red
    Write-Host "  !! something this pull changed is broken. Run this to see what:" -ForegroundColor Red
    Write-Host "  !!     python -m unittest (python suite_taxonomy.py --tier fast).Split(' ')" -ForegroundColor Red
    Write-Host ""
}

if ($Streamlit) {
    Write-Host "Starting the old Streamlit interface..." -ForegroundColor Cyan
    streamlit run app.py
    return
}

# LOOPBACK BY DEFAULT, and -Lan is a deliberate, stated exception. This app has no login of
# any kind and it writes files: /add, /resync and /archive all act without asking who is
# calling. On 127.0.0.1 that is fine, because only this machine can reach it. On 0.0.0.0
# anything on the same network can add, resync or archive your leagues. That is a reasonable
# trade for testing on a phone over your own wifi; it is not one to leave switched on.
if ($Lan) {
    $env:GOLDWYRM_HOST = "0.0.0.0"
    Write-Host ""
    Write-Host "  LAN MODE: anything on this network can reach this app, and it has no login." -ForegroundColor Yellow
    Write-Host ""
}
$port = if ($env:GOLDWYRM_PORT) { $env:GOLDWYRM_PORT } else { "8765" }
$url  = "http://127.0.0.1:$port"

# A PORT ALREADY IN USE IS THE ONE FAILURE THAT LOOKS LIKE NOTHING. uvicorn exits with a
# message that scrolls past, and the browser then shows the OLD server still running, so the
# code you just pulled appears to have changed nothing at all.
$busy = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    Write-Host ""
    Write-Host "  Port $port is already in use - a copy of this app is probably still running." -ForegroundColor Red
    Write-Host "  Close that window (Ctrl+C in it) and run this again, or it will keep serving" -ForegroundColor Red
    Write-Host "  the OLD code and nothing you pulled will appear." -ForegroundColor Red
    Write-Host ""
    return
}

if (-not $NoBrowser) {
    # Opened on a delay, from a detached job, because the server needs a moment to bind and a
    # browser that arrives first shows a connection error the user then has to think about.
    Start-Job -ScriptBlock { Start-Sleep -Seconds 4; Start-Process $using:url } | Out-Null
}

Write-Host ""
Write-Host "  Gold Wyrm is starting at $url" -ForegroundColor Green
Write-Host "  First visit warms the engine and takes a second or two. Ctrl+C here to stop." -ForegroundColor Green
Write-Host ""
python server.py
