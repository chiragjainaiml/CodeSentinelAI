# CodeSentinelAI one-shot recovery + verification
# Restores the uploaded flattened archive into the intended package layout.
# Does NOT claim to implement Days 46-60; it safely restores the verified Days 1-45 baseline.
$ErrorActionPreference = "Stop"
$Root = "C:\CodeSentinelAI"
$Zip = Join-Path $env:TEMP "CodeSentinelAI_Current.zip"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Backup = "C:\CodeSentinelAI_backup_$Stamp"
$Stage = Join-Path $env:TEMP "CodeSentinelAI_restore_$Stamp"

function Write-Step($Message) { Write-Host "`n=== $Message ===" -ForegroundColor Cyan }
function Put-ZipEntry($Archive, [string]$EntryName, [string]$Destination) {
    $entry = $Archive.GetEntry($EntryName)
    if ($null -eq $entry) { throw "Missing ZIP entry: $EntryName" }
    $full = Join-Path $Stage $Destination
    $parent = Split-Path $full -Parent
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    $input = $entry.Open()
    try {
        $output = [System.IO.File]::Open($full, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write)
        try { $input.CopyTo($output) } finally { $output.Dispose() }
    } finally { $input.Dispose() }
}
try {
    Write-Step "Preflight"
    if (!(Test-Path $Root -PathType Container)) { throw "Project folder not found: $Root" }
    if (!(Test-Path $Zip -PathType Leaf)) { throw "ZIP not found: $Zip" }
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem

    Write-Step "Backup existing project"
    Copy-Item $Root $Backup -Recurse -Force
    Write-Host "Backup: $Backup" -ForegroundColor Green

    Write-Step "Restore ZIP into staging with original package paths"
    New-Item -ItemType Directory -Force -Path $Stage | Out-Null
    $archive = [System.IO.Compression.ZipFile]::OpenRead($Zip)
    try {
        # Root-level project files
        foreach ($name in @(".gitignore","README.md","requirements.txt","Dockerfile",
            "CodeSentinelAI_Day26_to_Day35.ps1","CodeSentinelAI_Day26_to_Day35_Final_Verify.ps1",
            "CodeSentinelAI_Day26_to_Day35_OneShot.ps1","day25_final_inspection.py",
            "day25_runner_integration.py","fix_day25_workdir.py","patch_day25_sandbox.py")) {
            Put-ZipEntry $archive $name $name
        }
        # Application package
        Put-ZipEntry $archive "main.py" "app\main.py"
        Put-ZipEntry $archive "__init__.py" "app\agents\__init__.py"
        foreach ($name in @("advanced_analyzer.py","analyzer.py","coder.py","coder_agent.py","contracts.py",
            "multilang_analyzer.py","orchestrator.py","tester.py","tester_agent.py")) {
            Put-ZipEntry $archive $name "app\agents\$name"
        }
        # Duplicate __init__.py entries are distinguished by their ZIP order.
        $inits = @($archive.Entries | Where-Object { $_.FullName -eq "__init__.py" })
        if ($inits.Count -ne 5) { throw "Expected 5 __init__.py entries, found $($inits.Count)." }
        $initTargets = @("app\agents\__init__.py","app\api\__init__.py","app\core\__init__.py","app\services\__init__.py","tests\__init__.py")
        for ($i=0; $i -lt $inits.Count; $i++) {
            $dest = Join-Path $Stage $initTargets[$i]
            New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
            $src = $inits[$i].Open()
            try {
                $dst = [System.IO.File]::Open($dest,[System.IO.FileMode]::Create,[System.IO.FileAccess]::Write)
                try { $src.CopyTo($dst) } finally { $dst.Dispose() }
            } finally { $src.Dispose() }
        }
        foreach ($name in @("advanced_analysis_routes.py","coder_tester_routes.py","governance_routes.py",
            "intelligence_routes.py","repository_routes.py","workflow_routes.py")) {
            Put-ZipEntry $archive $name "app\api\$name"
        }
        foreach ($name in @("config.py","pipeline_models.py")) { Put-ZipEntry $archive $name "app\core\$name" }
        foreach ($name in @("advanced_analysis.py","code_intelligence.py","docker_sandbox.py","governance.py",
            "intelligence_report.py","patch_engine.py","repository_ingestion.py","test_planner.py","workflow_engine.py")) {
            Put-ZipEntry $archive $name "app\services\$name"
        }
        foreach ($name in @("ARCHITECTURE.md","DAY11_TO_DAY15.md","DAY16_TO_DAY25.md","DAY26_TO_DAY35.md",
            "DAY2_TO_DAY5.md","DAY6_TO_DAY10.md","SECURITY_MODEL.md")) {
            Put-ZipEntry $archive $name "docs\$name"
        }
        foreach ($name in @("test_advanced_analyzer_day11_to_day15.py","test_agents.py","test_analyzer_day3.py",
            "test_api.py","test_coder_sandbox_day16_to_day25.py","test_coder_tester_day4_day5.py",
            "test_code_intelligence_day6_to_day10.py","test_governance_day36_to_day45.py",
            "test_repository_api_day5.py","test_repository_ingestion_day2.py","test_workflow_day26_to_day35.py")) {
            Put-ZipEntry $archive $name "tests\$name"
        }
        Put-ZipEntry $archive ".gitkeep" "workspace\.gitkeep"
        Put-ZipEntry $archive "sample.py" "workspace\sample-repository\sample.py"
        Put-ZipEntry $archive "test_sample.py" "workspace\sample-repository\test_sample.py"
        Put-ZipEntry $archive "042c9eaa6c8c451b8b21a2297689721b.json" "workspace\sample-repository\.codesentinel\workflows\042c9eaa6c8c451b8b21a2297689721b.json"
    } finally { $archive.Dispose() }

    # Keep the user's existing virtual environments, local workspace data and secrets out of replacement.
    Write-Step "Merge recovered source files"
    $protected = @(".venv",".venv-stable",".git","workspace")
    Get-ChildItem $Stage -Force | ForEach-Object {
        $target = Join-Path $Root $_.Name
        if ($protected -contains $_.Name -and (Test-Path $target)) {
            if ($_.Name -eq "workspace") {
                Get-ChildItem $_.FullName -Recurse -File | ForEach-Object {
                    $rel = $_.FullName.Substring($_.FullName.IndexOf("workspace") + 10)
                    $dest = Join-Path $target $rel
                    if (!(Test-Path $dest)) {
                        New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
                        Copy-Item $_.FullName $dest
                    }
                }
            }
        } else {
            Copy-Item $_.FullName $target -Recurse -Force
        }
    }

    Write-Step "Run verification"
    $Python = Join-Path $Root ".venv-stable\Scripts\python.exe"
    if (!(Test-Path $Python)) { $Python = Join-Path $Root ".venv\Scripts\python.exe" }
    if (!(Test-Path $Python)) { throw "No existing project virtualenv found (.venv-stable or .venv). No dependencies were installed automatically." }
    Push-Location $Root
    try {
        & $Python -m compileall -q app tests
        if ($LASTEXITCODE -ne 0) { throw "Python compile check failed." }
        & $Python -m pytest -q
        if ($LASTEXITCODE -ne 0) { throw "Pytest failed. Review output above; backup is available." }
        & $Python -c "from app.main import app; print('APP IMPORT PASS'); print('ROUTES:', len(app.routes))"
        if ($LASTEXITCODE -ne 0) { throw "Application import check failed." }
    } finally { Pop-Location }

    Write-Step "Recovery completed"
    Write-Host "Source restored and checks passed." -ForegroundColor Green
    Write-Host "Project: $Root"
    Write-Host "Backup:  $Backup"
    Write-Host "Note: This restores the Days 1-45 source baseline. It does NOT implement Days 46-60 or establish production readiness."
} catch {
    Write-Host "`nRECOVERY STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Existing project backup (if created): $Backup" -ForegroundColor Yellow
    exit 1
} finally {
    if (Test-Path $Stage) { Remove-Item $Stage -Recurse -Force -ErrorAction SilentlyContinue }
}
