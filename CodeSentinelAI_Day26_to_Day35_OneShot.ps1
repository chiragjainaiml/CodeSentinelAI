# CodeSentinelAI Days 26-35 - One-shot live server + workflow verification
$ErrorActionPreference = "Stop"
$Root = "C:\CodeSentinelAI"
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path (Join-Path $Root "app\main.py"))) { throw "Project path invalid: $Root" }
if (-not (Test-Path $Python)) { throw "Project virtualenv missing: $Python" }
Set-Location $Root

$LogDir = Join-Path $env:LOCALAPPDATA "CodeSentinelAI\logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutLog = Join-Path $LogDir "uvicorn_$Stamp.out.log"
$ErrLog = Join-Path $LogDir "uvicorn_$Stamp.err.log"
$LaunchLog = Join-Path $LogDir "uvicorn_$Stamp.launch.log"

Write-Host "`n[1/5] Running complete regression suite..." -ForegroundColor Cyan
& $Python -m pytest -q .\tests
if ($LASTEXITCODE -ne 0) { throw "Tests failed. See output above." }
Write-Host "47+ project tests passed (see exact count above)." -ForegroundColor Green

Write-Host "`n[2/5] Checking port 8000..." -ForegroundColor Cyan
$listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if (-not $listener) {
    $inner = @"
Set-Location -LiteralPath '$Root'
`$ErrorActionPreference = 'Continue'
& '$Python' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level info 1>>'$OutLog' 2>>'$ErrLog'
"@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($inner))
    $launcher = Start-Process -FilePath "$PSHOME\powershell.exe" -ArgumentList @("-NoProfile","-ExecutionPolicy","Bypass","-EncodedCommand",$encoded) -WindowStyle Hidden -PassThru
    "Launcher PID: $($launcher.Id)" | Set-Content $LaunchLog
    Write-Host "Started dedicated server host. Launcher PID: $($launcher.Id)"
} else {
    Write-Host "Port 8000 already has a listener; checking existing API."
}

Write-Host "`n[3/5] Waiting for API (up to 30 seconds)..." -ForegroundColor Cyan
$ready = $false
for ($i=0; $i -lt 30; $i++) {
    try {
        $h = Invoke-WebRequest "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 2
        if ($h.StatusCode -eq 200) { $ready = $true; break }
    } catch {}
    Start-Sleep -Seconds 1
}
if (-not $ready) {
    Write-Host "`n--- SERVER STDOUT ---" -ForegroundColor Yellow
    if (Test-Path $OutLog) { Get-Content $OutLog -Tail 60 }
    Write-Host "`n--- SERVER STDERR ---" -ForegroundColor Yellow
    if (Test-Path $ErrLog) { Get-Content $ErrLog -Tail 60 }
    throw "API failed to become ready. Logs saved in $LogDir"
}
Write-Host "HEALTH API: PASS" -ForegroundColor Green

Write-Host "`n[4/5] Verifying dashboard and Swagger..." -ForegroundColor Cyan
$d = Invoke-WebRequest "http://127.0.0.1:8000/api/v1/workflows/dashboard" -UseBasicParsing -TimeoutSec 10
$s = Invoke-WebRequest "http://127.0.0.1:8000/docs" -UseBasicParsing -TimeoutSec 10
if ($d.StatusCode -ne 200 -or $d.Content -notmatch "CodeSentinel AI") { throw "Dashboard route did not return expected HTML." }
if ($s.StatusCode -ne 200) { throw "Swagger docs did not return HTTP 200." }
Write-Host "DASHBOARD: PASS | SWAGGER: PASS" -ForegroundColor Green

Write-Host "`n[5/5] Running an actual workflow through HTTP API..." -ForegroundColor Cyan
$folder = "_day26_35_live_" + $Stamp
$repo = Join-Path (Join-Path $Root "workspace") $folder
New-Item -ItemType Directory -Path (Join-Path $repo "tests") -Force | Out-Null
@'
def add(a, b):
    return a + b
'@ | Set-Content (Join-Path $repo "sample.py") -Encoding utf8
@'
def test_example():
    assert 1 + 1 == 2
'@ | Set-Content (Join-Path $repo "tests\test_sample.py") -Encoding utf8

$body = @{ folder = $folder } | ConvertTo-Json
$run = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/workflows/run" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 30
if ($run.status -ne "completed") { throw "Workflow did not complete: $($run.status) $($run.error)" }
if ($run.source_modified -ne $false -or $run.approval_required -ne $true) { throw "Safety policy verification failed." }
$job = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/workflows/$folder/jobs/$($run.job_id)" -TimeoutSec 10
if ($job.job_id -ne $run.job_id) { throw "Persisted job could not be retrieved." }
$history = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/workflows/$folder/jobs" -TimeoutSec 10
if (@($history.items).Count -lt 1) { throw "Workflow history is empty." }

Write-Host "WORKFLOW RUN: PASS | JOB DETAIL: PASS | JOB HISTORY: PASS" -ForegroundColor Green
Write-Host "HUMAN APPROVAL REQUIRED: VERIFIED | SOURCE AUTO-MODIFICATION: DISABLED" -ForegroundColor Green
Write-Host ("Workflow summary: " + ($run.summary | ConvertTo-Json -Compress))
Write-Host "`n============================================" -ForegroundColor Green
Write-Host "DAYS 26-35 LIVE VERIFICATION: SUCCESS" -ForegroundColor Green
Write-Host "Dashboard: http://127.0.0.1:8000/api/v1/workflows/dashboard"
Write-Host "Swagger:   http://127.0.0.1:8000/docs"
Write-Host "Server logs: $LogDir"
Write-Host "Server should remain running in its dedicated hidden PowerShell process."
Write-Host "============================================" -ForegroundColor Green
