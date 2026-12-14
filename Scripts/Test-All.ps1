#requires -Version 7.2
<#
Windows contributor handoff: restore, format, lint, test, build, GUI smoke,
performance samples, app logs and a single local report ZIP. No uploads or real model downloads.
#>
[CmdletBinding()]
param(
    [switch]$Offline,
    [switch]$SkipGui,
    [switch]$CompatibleNetwork,
    [switch]$BackendOnly,
    [string]$ModelEndpoint,
    [string]$ModelName = 'deskmatey',
    [int]$ModelProcessId = 0,
    [switch]$ProbeBetterRecall,
    [ValidateRange(1,64)][int]$BuildJobs = 2,
    [ValidateRange(60,14400)][int]$StageTimeoutSeconds = 3600,
    [string]$ReportRoot
)
$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if (-not $IsWindows) { throw 'This full native validation runner requires Windows.' }
if (-not $ReportRoot) { $ReportRoot = Join-Path $repo 'outputs/qa' }
$report = Join-Path ([IO.Path]::GetFullPath($ReportRoot)) (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$null = New-Item -ItemType Directory -Path $report -Force
$results = [Collections.Generic.List[object]]::new()
$samples = [Collections.Generic.List[object]]::new()
$privateRoot = [Environment]::GetFolderPath('UserProfile')
$previousLocation = Get-Location
$previousToolchain = $env:RUSTUP_TOOLCHAIN
$previousBuildJobs = $env:CARGO_BUILD_JOBS
$env:CARGO_BUILD_JOBS = $BuildJobs.ToString()
$previousMultiplexing=$env:CARGO_HTTP_MULTIPLEXING
$previousHttpTimeout=$env:CARGO_HTTP_TIMEOUT
if ($CompatibleNetwork) {
    $env:CARGO_HTTP_MULTIPLEXING='false'
    $env:CARGO_HTTP_TIMEOUT='60'
}
# Offline mode uses the already installed default toolchain, without rustup installing the pin.
if ($Offline) { $env:RUSTUP_TOOLCHAIN = 'stable' }
function Scrub([string]$text) {
    if ($privateRoot) { $text = $text.Replace($privateRoot,'<user>') }
    return $text.Replace($repo,'<checkout>')
}
function Record([string]$name,[string]$status,[string]$note,[double]$seconds=0) {
    $results.Add([pscustomobject]@{stage=$name;status=$status;seconds=[math]::Round($seconds,2);note=$note})
    Write-Host "[$status] $name - $note"
}
function Collect-Log($copy,$stream,[string]$path) {
    if ($copy) { $null=$copy.GetAwaiter().GetResult() }
    if ($stream) { $stream.Dispose() }
    if (Test-Path -LiteralPath $path) {
        $value=[IO.File]::ReadAllText($path)
        [IO.File]::WriteAllText($path,(Scrub $value))
        return $value
    }
    return ''
}
function Run([string]$name,[string]$program,[string[]]$arguments,[int]$timeout=$StageTimeoutSeconds,[switch]$Measure,[int]$ExpectedExitCode=0,[string]$ExpectedError,[switch]$WithoutProductionRoots) {
    Write-Host "Running $name..."
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $process = $null
    $started = $false
    $stdout = $null
    $stderr = $null
    $outStream = $null
    $errStream = $null
    $outPath=Join-Path $report "$name.stdout.log"
    $errPath=Join-Path $report "$name.stderr.log"
    try {
        $info = [Diagnostics.ProcessStartInfo]::new()
        $info.FileName = $program
        $info.WorkingDirectory = $repo
        $info.UseShellExecute = $false
        $info.CreateNoWindow = $true
        $info.RedirectStandardOutput = $true
        $info.RedirectStandardError = $true
        if($WithoutProductionRoots) {
            $null=$info.Environment.Remove('DESKMATEY_TRUST_ROOT')
            $null=$info.Environment.Remove('DESKMATEY_TRUST_ROOT_SIG')
        }
        foreach ($argument in $arguments) { $info.ArgumentList.Add($argument) }
        $process = [Diagnostics.Process]::new()
        $process.StartInfo = $info
        $started=$process.Start()
        if (-not $started) { throw 'Process did not start.' }
        # Stream to readable local files so interrupted downloads/builds retain their progress.
        $outStream=[IO.FileStream]::new($outPath,[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite,1,[IO.FileOptions]::Asynchronous)
        $errStream=[IO.FileStream]::new($errPath,[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite,1,[IO.FileOptions]::Asynchronous)
        $stdout = $process.StandardOutput.BaseStream.CopyToAsync($outStream)
        $stderr = $process.StandardError.BaseStream.CopyToAsync($errStream)
        while (-not $process.WaitForExit(500)) {
            if ($Measure) {
                $process.Refresh()
                $samples.Add([pscustomobject]@{stage=$name;source='app';elapsed_ms=$watch.ElapsedMilliseconds;working_set_bytes=$process.WorkingSet64;private_bytes=$process.PrivateMemorySize64;cpu_seconds=$process.TotalProcessorTime.TotalSeconds})
                if ($ModelProcessId -gt 0) {
                    $modelProcess=Get-Process -Id $ModelProcessId -ErrorAction SilentlyContinue
                    if ($modelProcess) { $samples.Add([pscustomobject]@{stage=$name;source='model';elapsed_ms=$watch.ElapsedMilliseconds;working_set_bytes=$modelProcess.WorkingSet64;private_bytes=$modelProcess.PrivateMemorySize64;cpu_seconds=$modelProcess.TotalProcessorTime.TotalSeconds}) }
                }
            }
            if ($watch.Elapsed.TotalSeconds -gt $timeout) {
                $process.Kill($true)
                $process.WaitForExit()
                throw "Timed out after $timeout seconds; this process and its children were stopped."
            }
        }
        $outText = Collect-Log $stdout $outStream $outPath
        $errText = Collect-Log $stderr $errStream $errPath
        if ($process.ExitCode -ne $ExpectedExitCode) { throw "Exit code $($process.ExitCode), expected $ExpectedExitCode; see stage logs." }
        if ($ExpectedError -and -not $errText.Contains($ExpectedError)) { throw 'Expected rejection reason was absent; see stage logs.' }
        if ($name -eq 'gui-smoke') {
            $marker = $outText.Split("`n") | Where-Object { $_.Contains('"smoke":"complete"') } | Select-Object -Last 1
            if (-not $marker) { throw 'GUI did not confirm smoke completion.' }
            $smokeResult=$marker | ConvertFrom-Json
            if (-not $smokeResult.reply_received -or -not $smokeResult.popout_opened) { throw 'GUI did not confirm its demo reply and rendered pop-out.' }
        }
        $successNote=if($ExpectedExitCode -eq 0){'Completed'}else{'Expected rejection verified'}
        Record $name 'PASS' $successNote $watch.Elapsed.TotalSeconds
        return $true
    } catch {
        if ($started -and -not $process.HasExited) { $process.Kill($true); $process.WaitForExit() }
        $null = Collect-Log $stdout $outStream $outPath
        $null = Collect-Log $stderr $errStream $errPath
        Record $name 'FAIL' (Scrub $_.Exception.Message) $watch.Elapsed.TotalSeconds
        return $false
    } finally { if ($process) { $process.Dispose() } }
}
function Prepare-Backend {
    $backend=Join-Path $report 'backend-workspace'
    $null=New-Item -ItemType Directory -Path $backend -Force
    foreach($relative in @('crates/matey-core','crates/matey-runtime','crates/matey-security','crates/matey-sign','vendor/br-trust','vendor/betterrecall-ipc','assets/characters/placeholder')) {
        $destination=Join-Path $backend $relative
        $null=New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force
        Copy-Item -LiteralPath (Join-Path $repo $relative) -Destination $destination -Recurse -Force
    }
    $null=New-Item -ItemType Directory -Path (Join-Path $backend 'Scripts/deskmatey') -Force
    Copy-Item -LiteralPath (Join-Path $repo 'Scripts/deskmatey/contract.py') -Destination (Join-Path $backend 'Scripts/deskmatey/contract.py')
    $manifest=Get-Content -Raw -LiteralPath (Join-Path $repo 'Cargo.toml')
    $manifest=$manifest -replace '(?m)^members = .*$', 'members = ["crates/matey-core", "crates/matey-runtime", "crates/matey-security", "crates/matey-sign", "vendor/br-trust", "vendor/betterrecall-ipc"]'
    $manifest=$manifest -replace '(?m)^exclude = .*$', 'exclude = []'
    $manifest=$manifest -replace '(?ms)\[patch\.crates-io\]\r?\ngpui-ce = [^\r\n]*\r?\n', ''
    $manifest=$manifest -replace '(?m)^gpui = [^\r\n]*\r?\n', ''
    [IO.File]::WriteAllText((Join-Path $backend 'Cargo.toml'),$manifest)
    return Join-Path $backend 'Cargo.toml'
}
try {
    Set-Location -LiteralPath $repo
    $cargo = (Get-Command cargo -ErrorAction Stop).Source
    $null = Run 'toolchain' $cargo @('--version')
    $snapshot = Get-Content -Raw -LiteralPath (Join-Path $repo 'vendor/SNAPSHOT.sha256.json') | ConvertFrom-Json
    $bad = @()
    foreach ($file in $snapshot.files) {
        $path = [IO.Path]::GetFullPath((Join-Path $repo $file.path))
        if (-not $path.StartsWith($repo + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { throw 'Vendor snapshot path escaped the checkout.' }
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $file.sha256) { $bad += $file.path }
    }
    if ($bad.Count) { Record 'vendor-source' 'FAIL' "$($bad.Count) vendored files are missing or changed" }
    else { Record 'vendor-source' 'PASS' 'Pinned GPUI, Fluent, trust and IPC snapshot matched' }
    $own = @('-p','matey-core','-p','matey-runtime','-p','matey-security','-p','matey-app','-p','matey-sign')
    $null = Run 'format' $cargo (@('fmt') + $own + @('--','--check'))
    if ($BackendOnly) {
        $backendManifest=Prepare-Backend
        $backendArgs=@('test','--manifest-path',$backendManifest,'--target-dir',(Join-Path $repo 'target'),'--workspace','--all-targets')
        if($Offline){$backendArgs+='--offline'}
        $null=Run 'backend-tests' $cargo $backendArgs
        $guardArgs=@('check','--manifest-path',$backendManifest,'--target-dir',(Join-Path $repo 'target'),'-p','matey-security','--features','production')
        if($Offline){$guardArgs+='--offline'}
        $null=Run 'production-root-guard' $cargo $guardArgs -ExpectedExitCode 101 -ExpectedError 'Production requires DESKMATEY_TRUST_ROOT' -WithoutProductionRoots
        Record 'gui-build-and-smoke' 'SKIP' 'BackendOnly requested; native UI compilation and rendering are unverified'
    } else {
    $fetch = @('fetch','--target','x86_64-pc-windows-msvc')
    if ($Offline) { $fetch += '--offline' }
    if (Test-Path -LiteralPath (Join-Path $repo 'Cargo.lock')) { $fetch += '--locked' }
    $restored = Run 'restore' $cargo $fetch
    if ($restored) {
        $mode = @('--locked')
        if ($Offline) { $mode += '--offline' }
        $null = Run 'lint' $cargo (@('clippy','--workspace','--all-targets') + $mode)
        $null = Run 'tests' $cargo (@('test','--workspace','--all-targets') + $mode)
        $null = Run 'production-root-guard' $cargo (@('check','-p','matey-security','--features','production') + $mode) -ExpectedExitCode 101 -ExpectedError 'Production requires DESKMATEY_TRUST_ROOT' -WithoutProductionRoots
        $built = Run 'build' $cargo (@('build','--workspace','--release') + $mode)
        if ($built) {
            $exe = Join-Path $repo 'target/release/deskmatey.exe'
            $null = Run 'headless-smoke' $exe @('--self-test') 30
            if ($ModelEndpoint) {
                $null = Run 'local-model-smoke' $exe @('--self-test','--model-endpoint',$ModelEndpoint,'--model-name',$ModelName) 90 -Measure
            } else { Record 'local-model-smoke' 'PENDING' 'Pass -ModelEndpoint when the contributor has the local model running' }
            if ($ProbeBetterRecall) { $null = Run 'betterrecall-probe' $exe @('--probe-betterrecall') 10 }
            else { Record 'betterrecall-probe' 'PENDING' 'Pass -ProbeBetterRecall after enabling the public pipe; this probes status only' }
            if (-not $SkipGui) {
                $appData = Join-Path $report 'isolated-app-data'
                if ($ModelEndpoint) {
                    $null = New-Item -ItemType Directory -Path $appData -Force
                    @{schema=1;demo=$false;endpoint=$ModelEndpoint;model=$ModelName} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $appData 'settings.json') -Encoding utf8
                }
                $null = Run 'gui-smoke' $exe @('--smoke','--data-dir',$appData) 90 -Measure
            } else { Record 'gui-smoke' 'SKIP' 'Requested by contributor; GPU/window behaviour remains unverified' }
        } else { Record 'smoke' 'BLOCKED' 'Build failed' }
    } else { Record 'compile-and-runtime' 'BLOCKED' 'Dependency restore failed; retry this same command when connectivity is available' }
    }
    Record 'real-model-and-memory' 'PENDING' 'Needs contributor model weights and BetterRecall enabled/unlocked; no weights downloaded or private history queried'
    Record 'polish-and-release' 'PENDING' 'Artist assets, UI/accessibility review, signed packaging, updater and final V1 approval remain; public V1 releases are on hold'
} catch { Record 'harness' 'FAIL' (Scrub $_.Exception.Message) }
finally {
    Set-Location -LiteralPath $previousLocation
    $env:RUSTUP_TOOLCHAIN = $previousToolchain
    $env:CARGO_BUILD_JOBS = $previousBuildJobs
    $env:CARGO_HTTP_MULTIPLEXING=$previousMultiplexing
    $env:CARGO_HTTP_TIMEOUT=$previousHttpTimeout
    if ($samples.Count) { $samples | Export-Csv -LiteralPath (Join-Path $report 'app-smoke-performance.csv') }
    $failed = @($results | Where-Object status -In @('FAIL','BLOCKED')).Count -gt 0
    $summary = [ordered]@{schema=1;suite=$(if($BackendOnly){'backend'}else{'full'});status=$(if ($failed) {'FAIL'} elseif($BackendOnly){'BACKEND_CHECKS_COMPLETE'}else {'AUTOMATED_CHECKS_COMPLETE'});source_sharing='ALLOWED';publication='RELEASE_HOLD';stages=@($results.ToArray());notes=@('No model downloads, production key generation, production signing, telemetry or uploads performed. Crypto tests use temporary test keys.','Performance samples are short smoke samples and do not establish the sustained model-plus-app memory gate.','PENDING and SKIP stages are not passes.');}
    $summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $report 'results.json') -Encoding utf8
    $lines = [Collections.Generic.List[string]]::new()
    $lines.Add('# DeskMatey contributor validation')
    $lines.Add('')
    $lines.Add("Automated status: **$($summary.status)**. App source sharing: **ALLOWED**. Public V1 releases: **HOLD**.")
    $lines.Add('')
    $lines.Add('| Stage | Result | Seconds | Notes |')
    $lines.Add('|---|---|---:|---|')
    foreach ($item in $results) { $lines.Add("| $($item.stage) | $($item.status) | $($item.seconds) | $($item.note.Replace('|','/')) |") }
    $lines.Add('')
    $lines.Add('Logs are local. Inspect the archive before privately sharing it. Test fixtures use generated data; app diagnostics contain status events and timings. Manual interaction, real-model latency, BetterRecall live compatibility, audio, artist review, installer/updater, security review and V1 polish are not certified by this run.')
    $lines | Set-Content -LiteralPath (Join-Path $report 'RESULTS.md') -Encoding utf8
    $archive = "$report.zip"
    Compress-Archive -LiteralPath $report -DestinationPath $archive -CompressionLevel Optimal
    Write-Host "Local report and logs: $archive"
}
if ($failed) { exit 1 }
exit 0
