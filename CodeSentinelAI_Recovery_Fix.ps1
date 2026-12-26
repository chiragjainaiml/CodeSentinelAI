# CodeSentinelAI recovery fix: correct folder overlay + scoped test run
$ErrorActionPreference = "Stop"
$Root = "C:\CodeSentinelAI"
$Zip = Join-Path $env:TEMP "CodeSentinelAI_Current.zip"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Backup = "C:\CodeSentinelAI_recoveryfix_backup_$Stamp"
$Stage = Join-Path $env:TEMP "CodeSentinelAI_recoveryfix_$Stamp"

function Add-Entry($Archive, [string]$Name, [string]$Relative) {
    $entry = $Archive.GetEntry($Name)
    if ($null -eq $entry) { throw "ZIP entry missing: $Name" }
    $dest = Join-Path $Stage $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
    $src = $entry.Open()
    try {
        $out = [IO.File]::Open($dest,[IO.FileMode]::Create,[IO.FileAccess]::Write)
        try { $src.CopyTo($out) } finally { $out.Dispose() }
    } finally { $src.Dispose() }
}
try {
    if (!(Test-Path $Root -PathType Container)) { throw "Project folder missing: $Root" }
    if (!(Test-Path $Zip -PathType Leaf)) { throw "Uploaded ZIP not found in TEMP: $Zip" }

    Write-Host "`n[1/5] Creating safety backup..." -ForegroundColor Cyan
    Copy-Item $Root $Backup -Recurse -Force
    Write-Host "Backup: $Backup" -ForegroundColor Green

    Add-Type -AssemblyName System.IO.Compression
    New-Item -ItemType Directory -Force -Path $Stage | Out-Null
    $a = [IO.Compression.ZipFile]::OpenRead($Zip)
    try {
        foreach ($n in @(".gitignore","README.md","requirements.txt","Dockerfile",
            "CodeSentinelAI_Day26_to_Day35.ps1","CodeSentinelAI_Day26_to_Day35_Final_Verify.ps1",
            "CodeSentinelAI_Day26_to_Day35_OneShot.ps1","day25_final_inspection.py",
            "day25_runner_integration.py","fix_day25_workdir.py","patch_day25_sandbox.py")) {
            Add-Entry $a $n $n
        }
        Add-Entry $a "main.py" "app\main.py"
        $inits = @($a.Entries | Where-Object { $_.FullName -eq "__init__.py" })
        if ($inits.Count -lt 5) { throw "Expected at least 5 __init__.py entries; found $($inits.Count)" }
        $initTargets = @("app\agents\__init__.py","app\api\__init__.py","app\core\__init__.py","app\services\__init__.py","tests\__init__.py")
        for ($i=0; $i -lt 5; $i++) {
            $dest = Join-Path $Stage $initTargets[$i]
            New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
            $src = $inits[$i].Open()
            try { $out=[IO.File]::Open($dest,[IO.FileMode]::Create,[IO.FileAccess]::Write); try{$src.CopyTo($out)}finally{$out.Dispose()} } finally{$src.Dispose()}
        }
        foreach ($n in @("advanced_analyzer.py","analyzer.py","coder.py","coder_agent.py","contracts.py","multilang_analyzer.py","orchestrator.py","tester.py","tester_agent.py")) { Add-Entry $a $n "app\agents\$n" }
        foreach ($n in @("advanced_analysis_routes.py","coder_tester_routes.py","governance_routes.py","intelligence_routes.py","repository_routes.py","workflow_routes.py")) { Add-Entry $a $n "app\api\$n" }
        foreach ($n in @("config.py","pipeline_models.py")) { Add-Entry $a $n "app\core\$n" }
        foreach ($n in @("advanced_analysis.py","code_intelligence.py","docker_sandbox.py","governance.py","intelligence_report.py","patch_engine.py","repository_ingestion.py","test_planner.py","workflow_engine.py")) { Add-Entry $a $n "app\services\$n" }
        foreach ($n in @("ARCHITECTURE.md","DAY11_TO_DAY15.md","DAY16_TO_DAY25.md","DAY26_TO_DAY35.md","DAY2_TO_DAY5.md","DAY6_TO_DAY10.md","SECURITY_MODEL.md")) { Add-Entry $a $n "docs\$n" }
        foreach ($n in @("test_advanced_analyzer_day11_to_day15.py","test_agents.py","test_analyzer_day3.py","test_api.py","test_coder_sandbox_day16_to_day25.py","test_coder_tester_day4_day5.py","test_code_intelligence_day6_to_day10.py","test_governance_day36_to_day45.py","test_repository_api_day5.py","test_repository_ingestion_day2.py","test_workflow_day26_to_day35.py")) { Add-Entry $a $n "tests\$n" }
        Add-Entry $a ".gitkeep" "workspace\.gitkeep"
        Add-Entry $a "sample.py" "workspace\sample-repository\sample.py"
        Add-Entry $a "test_sample.py" "workspace\sample-repository\test_sample.py"
        Add-Entry $a "042c9eaa6c8c451b8b21a2297689721b.json" "workspace\sample-repository\.codesentinel\workflows\042c9eaa6c8c451b8b21a2297689721b.json"
    } finally { $a.Dispose() }

    Write-Host "`n[2/5] Merging files at correct folder level..." -ForegroundColor Cyan
    # Robocopy merges the contents of staging into project root without nesting app\app.
    & robocopy $Stage $Root /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Robocopy failed with exit code $LASTEXITCODE" }

    Write-Host "`n[3/5] Checking critical source files..." -ForegroundColor Cyan
    $required = @("app\main.py","app\services\workflow_engine.py","app\services\governance.py",
        "app\api\workflow_routes.py","app\api\governance_routes.py","tests\test_governance_day36_to_day45.py")
    foreach ($r in $required) { if (!(Test-Path (Join-Path $Root $r))) { throw "Required file still missing: $r" } }
    Write-Host "Critical source files present." -ForegroundColor Green

    Write-Host "`n[4/5] Running scoped test suite (backup folders excluded)..." -ForegroundColor Cyan
    $Python = Join-Path $Root ".venv-stable\Scripts\python.exe"
    if (!(Test-Path $Python)) { $Python = Join-Path $Root ".venv\Scripts\python.exe" }
    if (!(Test-Path $Python)) { throw "Project virtualenv not found." }
    Push-Location $Root
    try {
        & $Python -m compileall -q app
        if ($LASTEXITCODE -ne 0) { throw "compileall failed" }
        & $Python -m pytest -q tests --ignore=tests/tests
        if ($LASTEXITCODE -ne 0) { throw "Scoped tests failed; inspect failures above. Backup: $Backup" }
        & $Python -c "from app.main import app; print('APP IMPORT PASS'); print('ROUTES:',len(app.routes))"
        if ($LASTEXITCODE -ne 0) { throw "FastAPI import failed" }
    } finally { Pop-Location }

    Write-Host "`n[5/5] RECOVERY FIX PASSED" -ForegroundColor Green
    Write-Host "Project: $Root"
    Write-Host "Backup: $Backup"
    Write-Host "This repairs the Days 1-45 source layout and verifies it; it does not implement Days 46-60."
} catch {
    Write-Host "`nSTOPPED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Backup (if created): $Backup" -ForegroundColor Yellow
    exit 1
} finally {
    if (Test-Path $Stage) { Remove-Item $Stage -Recurse -Force -ErrorAction SilentlyContinue }
}
