# CodeSentinel AI Days 26-35 - Final repair, regression and live integration verification
$ErrorActionPreference = "Stop"
$Root = "C:\CodeSentinelAI"
if (-not (Test-Path "$Root\app\main.py")) { throw "Project not found at $Root" }
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Virtual environment Python not found: $Python" }

$BackupRoot = Join-Path $env:LOCALAPPDATA "CodeSentinelAI\backups"
New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Backup = Join-Path $BackupRoot "Day26_35_Final_$Stamp"
New-Item -ItemType Directory -Path $Backup -Force | Out-Null
foreach ($rel in @("app\main.py","app\api\workflow_routes.py","app\services\workflow_engine.py","tests\test_workflow_day26_to_day35.py","docs\DAY26_TO_DAY35.md")) {
    $src = Join-Path $Root $rel
    if (Test-Path $src) {
        $dest = Join-Path $Backup $rel
        New-Item -ItemType Directory -Path (Split-Path $dest -Parent) -Force | Out-Null
        Copy-Item $src $dest -Force
    }
}
Write-Host "Backup: $Backup" -ForegroundColor Green

# Pytest must only collect the real tests folder, never backup snapshots under project root.
Write-Host "`n[1/5] Python import check" -ForegroundColor Cyan
& $Python -c "import app; import app.services.workflow_engine; import app.api.workflow_routes; print('IMPORTS: PASS')"
if ($LASTEXITCODE -ne 0) { throw "Import check failed." }

Write-Host "`n[2/5] Full regression suite (tests folder only)" -ForegroundColor Cyan
& $Python -m pytest -q .\tests
if ($LASTEXITCODE -ne 0) { throw "Regression tests failed. Backup: $Backup" }

Write-Host "`n[3/5] Start local API server (separate process)" -ForegroundColor Cyan
$existing = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if (-not $existing) {
    $proc = Start-Process -FilePath $Python -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000") -WorkingDirectory $Root -WindowStyle Hidden -PassThru
    Write-Host "Started Uvicorn process ID: $($proc.Id)"
} else {
    Write-Host "Port 8000 already has a listener; reusing it."
}

Write-Host "`n[4/5] Wait for API and verify dashboard" -ForegroundColor Cyan
$ready = $false
for ($i = 0; $i -lt 25; $i++) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2
        $ready = $true
        break
    } catch { Start-Sleep -Seconds 1 }
}
if (-not $ready) { throw "API did not become ready on port 8000. Check whether another process is using the port." }
$dash = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/v1/workflows/dashboard" -UseBasicParsing -TimeoutSec 10
if ($dash.StatusCode -ne 200 -or $dash.Content -notmatch "CodeSentinel AI") { throw "Dashboard endpoint verification failed." }
$docs = Invoke-WebRequest -Uri "http://127.0.0.1:8000/docs" -UseBasicParsing -TimeoutSec 10
if ($docs.StatusCode -ne 200) { throw "Swagger docs endpoint verification failed." }
Write-Host "HEALTH: PASS | DASHBOARD: PASS | API DOCS: PASS" -ForegroundColor Green

Write-Host "`n[5/5] End-to-end workflow API test" -ForegroundColor Cyan
$Workspace = Join-Path $Root "workspace"
New-Item -ItemType Directory -Path $Workspace -Force | Out-Null
$Sample = Join-Path $Workspace "day26_35_smoke_test"
New-Item -ItemType Directory -Path $Sample -Force | Out-Null
Set-Content -Path (Join-Path $Sample "sample.py") -Value "def add(a, b):`n    return a + b" -Encoding utf8
New-Item -ItemType Directory -Path (Join-Path $Sample "tests") -Force | Out-Null
Set-Content -Path (Join-Path $Sample "tests\test_sample.py") -Value "def test_example():`n    assert 1 + 1 == 2" -Encoding utf8

try {
    $body = @{ folder = "day26_35_smoke_test" } | ConvertTo-Json
    $run = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/workflows/run" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 30
    if ($run.status -ne "completed") { throw "Workflow status was $($run.status): $($run.error)" }
    if ($run.source_modified -ne $false) { throw "Safety check failed: source_modified is not false." }
    if ($run.approval_required -ne $true) { throw "Safety check failed: approval_required is not true." }
    $jobUrl = "http://127.0.0.1:8000/api/v1/workflows/day26_35_smoke_test/jobs/$($run.job_id)"
    $job = Invoke-RestMethod -Uri $jobUrl -TimeoutSec 10
    if ($job.job_id -ne $run.job_id) { throw "Persisted job retrieval failed." }
    Write-Host "WORKFLOW API: PASS | JOB PERSISTENCE: PASS | HUMAN APPROVAL: REQUIRED | SOURCE AUTO-EDIT: NO" -ForegroundColor Green
    Write-Host ("Summary: " + ($run.summary | ConvertTo-Json -Compress))
} finally {
    # Keep the smoke-test folder and persisted job as a reproducible demo artifact.
}

Write-Host "`n============================================" -ForegroundColor Green
Write-Host "DAYS 26-35 FINAL VERIFICATION: SUCCESS" -ForegroundColor Green
Write-Host "Regression suite passed; API, dashboard, docs and end-to-end workflow verified."
Write-Host "Dashboard: http://127.0.0.1:8000/api/v1/workflows/dashboard"
Write-Host "API docs:  http://127.0.0.1:8000/docs"
Write-Host "Backup:    $Backup"
Write-Host "Server is launched separately and should remain available after this script exits."
Write-Host "============================================" -ForegroundColor Green
