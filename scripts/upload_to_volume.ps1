<#
.SYNOPSIS
Upload downloaded TLC month files to the raw Volume, into either the landing folder
(read by the pipeline) or the replay folder (held back for the retraining job). Phase 2, D-17, D-24.

.DESCRIPTION
Uses the Databricks CLI (`databricks fs cp`, profile nyc-free). Run scripts\download_tlc.ps1 first.

- Refuses to upload a month that is already in the *other* folder: one month lives in exactly one place (D-17).
- Skips a month already in the target folder (use -Force to overwrite).
- Always uploads data\tlc\manifest.csv to manifest/ so the inventory job can check sizes and SHA-256.
- -IncludeReference also uploads the taxi zone lookup to reference/.
- Works in Windows PowerShell 5.1 and PowerShell 7.

.EXAMPLE
.\scripts\upload_to_volume.ps1 -Months "2026-01","2026-02","2026-03" -Target landing -IncludeReference
.\scripts\upload_to_volume.ps1 -Months "2026-04","2026-05","2026-06" -Target replay
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string[]]$Months,

    [Parameter(Mandatory = $true)]
    [ValidateSet("landing", "replay")]
    [string]$Target,

    [string]$Service = "yellow",
    [string]$Catalog = "nyc_taxi",
    [string]$DbProfile = "nyc-free",
    [string]$LocalDir = (Join-Path (Split-Path -Parent $PSScriptRoot) "data\tlc"),
    [switch]$IncludeReference,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command databricks -ErrorAction SilentlyContinue)) {
    throw "databricks CLI not found. Open a new PowerShell window after installing it."
}

$VolumeRoot = "dbfs:/Volumes/$Catalog/raw/tlc"
$Other = if ($Target -eq "landing") { "replay" } else { "landing" }
$TargetDir = "$VolumeRoot/$Target/$Service"
$OtherDir = "$VolumeRoot/$Other/$Service"

$MonthList = @()
foreach ($m in $Months) { $MonthList += ($m -split ",") | ForEach-Object { $_.Trim() } | Where-Object { $_ } }
foreach ($m in $MonthList) {
    if ($m -notmatch '^\d{4}-(0[1-9]|1[0-2])$') { throw "Month '$m' must look like YYYY-MM" }
}

# Run the CLI without letting PowerShell 5.1 turn its stderr into a terminating error.
function Invoke-Db([string[]]$CliArgs) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & databricks @CliArgs -p $DbProfile 2>&1
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $old }
    return [pscustomobject]@{ Code = $code; Output = ($out | ForEach-Object { "$_" }) }
}

function Get-VolumeNames([string]$Dir) {
    $r = Invoke-Db @("fs", "ls", $Dir)
    if ($r.Code -ne 0) { return @() }   # folder does not exist yet
    return @($r.Output | ForEach-Object { $_.Trim() } | Where-Object { $_ })
}

function Copy-ToVolume([string]$Local, [string]$Remote, [bool]$Overwrite) {
    $cliArgs = @("fs", "cp", $Local, $Remote)
    if ($Overwrite) { $cliArgs += "--overwrite" }
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $r = Invoke-Db $cliArgs
    $sw.Stop()
    if ($r.Code -ne 0) { throw "upload failed: $Local -> $Remote`n$($r.Output -join "`n")" }
    Write-Host ("  uploaded {0} ({1:N1} MB) in {2:N0} s" -f (Split-Path -Leaf $Local), ((Get-Item $Local).Length / 1MB), $sw.Elapsed.TotalSeconds)
}

$inTarget = Get-VolumeNames $TargetDir
$inOther = Get-VolumeNames $OtherDir

# Check everything first, then upload, so a bad month list changes nothing.
$plan = @()
foreach ($m in $MonthList) {
    $name = "${Service}_tripdata_$m.parquet"
    $local = Join-Path (Join-Path $LocalDir $Service) $name
    if (-not (Test-Path $local)) { throw "$local not found. Run scripts\download_tlc.ps1 -Months $m first." }
    if ($inOther -contains $name) {
        throw "$name is already in $OtherDir. A month must be in only one folder (D-17). Remove it there first."
    }
    if (($inTarget -contains $name) -and -not $Force) {
        Write-Host "skip (already in $Target): $name"
        continue
    }
    $plan += [pscustomobject]@{ Local = $local; Remote = "$TargetDir/$name" }
}

$mk = Invoke-Db @("fs", "mkdir", $TargetDir)
if ($mk.Code -ne 0) { throw "could not create $TargetDir`n$($mk.Output -join "`n")" }

foreach ($p in $plan) { Copy-ToVolume $p.Local $p.Remote ([bool]$Force) }

$manifest = Join-Path $LocalDir "manifest.csv"
if (-not (Test-Path $manifest)) { throw "$manifest not found. Run scripts\download_tlc.ps1 first." }
[void](Invoke-Db @("fs", "mkdir", "$VolumeRoot/manifest"))
Copy-ToVolume $manifest "$VolumeRoot/manifest/manifest.csv" $true

if ($IncludeReference) {
    $zone = Join-Path (Join-Path $LocalDir "reference") "taxi_zone_lookup.csv"
    if (-not (Test-Path $zone)) { throw "$zone not found. Run scripts\download_tlc.ps1 first." }
    [void](Invoke-Db @("fs", "mkdir", "$VolumeRoot/reference"))
    Copy-ToVolume $zone "$VolumeRoot/reference/taxi_zone_lookup.csv" $true
}

Write-Host ""
Write-Host "Now in ${TargetDir}:"
(Invoke-Db @("fs", "ls", $TargetDir)).Output | ForEach-Object { Write-Host "  $_" }
