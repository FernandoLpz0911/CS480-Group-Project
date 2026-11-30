# Gets the D5 demo running: starts MySQL, reloads the sample data, runs the smoke test, starts the app.
# Run from the repo folder:   powershell -ExecutionPolicy Bypass -File .\run_demo.ps1
# It RELOADS schema.sql, data.sql and queries.sql, so events added in the app are wiped (back to the 40 samples).
Set-Location $PSScriptRoot
function Stop-Demo($message) { Write-Host $message -ForegroundColor Red; exit 1 }

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Stop-Demo 'Created .env from .env.example. Put your MySQL password in it, then run this again.'
}
$cfg = @{}
foreach ($line in Get-Content .env) { if ($line -match '^\s*([A-Z_]+)\s*=\s*(.*)$') { $cfg[$Matches[1]] = $Matches[2].Trim() } }

if (-not (Test-Path .venv)) {
    Write-Host 'Creating .venv and installing requirements...'
    py -m venv .venv
    .venv\Scripts\python -m pip install -q -r requirements.txt
    if ($LASTEXITCODE) { Stop-Demo 'pip install failed; see the error above.' }
}
if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) {
    Stop-Demo 'Port 5000 is already in use. Is the app already running in another window?'
}

# 1. MySQL: the Docker container used during development if this laptop has it, else the installed MySQL service.
$container = 'shpe-cmt-mysql'
$quiet = [IO.Path]::GetTempFileName()   # queries.sql prints result tables; keep them off the screen
$useDocker = (Get-Command docker -ErrorAction SilentlyContinue) -and (docker ps -a -q --filter "name=^$container$" 2>$null)
if ($useDocker) {
    docker start $container | Out-Null
    if ($LASTEXITCODE) { Stop-Demo 'Could not start the MySQL container. Is Docker Desktop running?' }
    $pwd_env = "MYSQL_PWD=$($cfg.DB_PASSWORD)"
    $load = { param($file) Start-Process docker -ArgumentList 'exec', '-i', '-e', $pwd_env, $container, 'mysql', '-u', $cfg.DB_USER -RedirectStandardInput $file -RedirectStandardOutput $quiet -NoNewWindow -Wait -PassThru }
    $ping = { docker exec -e $pwd_env $container mysql -u $cfg.DB_USER -e 'SELECT 1' *> $null; $LASTEXITCODE -eq 0 }
} else {
    $svc = Get-Service -Name 'MySQL*' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $svc) { Stop-Demo 'No MySQL service found. Install MySQL 8.0.16+ (see README).' }
    if ($svc.Status -ne 'Running') {
        Start-Service $svc.Name -ErrorAction SilentlyContinue
        if ((Get-Service $svc.Name).Status -ne 'Running') { Stop-Demo "Start the $($svc.Name) service in the Services app, or run this window as administrator." }
    }
    $mysql = (Get-Command mysql -ErrorAction SilentlyContinue).Source
    if (-not $mysql) { $mysql = Get-ChildItem 'C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe' -ErrorAction SilentlyContinue | Select-Object -Last 1 -ExpandProperty FullName }
    if (-not $mysql) { Stop-Demo 'mysql.exe not found under C:\Program Files\MySQL.' }
    # An option file keeps the password off the command line; it is deleted before the app starts.
    $opt = [IO.Path]::GetTempFileName()
    [IO.File]::WriteAllText($opt, "[client]`nuser=$($cfg.DB_USER)`npassword=`"$($cfg.DB_PASSWORD)`"`nhost=$($cfg.DB_HOST)`nport=$($cfg.DB_PORT)`n")
    $load = { param($file) Start-Process $mysql -ArgumentList "--defaults-extra-file=`"$opt`"" -RedirectStandardInput $file -RedirectStandardOutput $quiet -NoNewWindow -Wait -PassThru }
    $ping = { & $mysql "--defaults-extra-file=$opt" -e 'SELECT 1' *> $null; $LASTEXITCODE -eq 0 }
}

Write-Host 'Waiting for MySQL...'
$ready = $false
for ($i = 0; $i -lt 30 -and -not $ready; $i++) { $ready = & $ping; if (-not $ready) { Start-Sleep -Seconds 2 } }
if (-not $ready) { Stop-Demo 'MySQL did not answer. Check DB_USER and DB_PASSWORD in .env.' }

# 2. A fresh copy of the database: 40 sample events, the view the app reads.
foreach ($file in 'schema.sql', 'data.sql', 'queries.sql') {
    Write-Host "Loading $file..."
    if ((& $load (Resolve-Path $file).Path).ExitCode) { Stop-Demo "Loading $file failed; see the error above." }
}
Remove-Item $quiet
if ($opt) { Remove-Item $opt }

# 3. The smoke test: all four pages, the form's failure paths, one insert that it deletes again.
.venv\Scripts\python tests\smoke_frontend.py
if ($LASTEXITCODE) { Stop-Demo 'Smoke test failed; see the error above.' }

# 4. The app. The browser opens a few seconds later, once Flask is listening.
Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile', '-Command', 'Start-Sleep 3; Start-Process http://127.0.0.1:5000'
Write-Host 'Starting the app at http://127.0.0.1:5000  (Ctrl+C to stop)' -ForegroundColor Green
.venv\Scripts\python -m flask --app app/app.py run
