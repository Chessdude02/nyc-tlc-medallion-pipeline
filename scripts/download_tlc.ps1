<#
.SYNOPSIS
Download NYC TLC trip files and the taxi zone lookup to a local folder, and record each file
(size + SHA-256) in data\tlc\manifest.csv. Phase 2, decisions D-24 and D-25.

.DESCRIPTION
The Databricks workspace cannot reach the TLC download host (measured in Phase 0), so files are
downloaded here and uploaded with scripts\upload_to_volume.ps1.

- Skips a file that already exists locally with the same size as the server copy (unless -Force).
- Checks every Parquet file starts and ends with the "PAR1" marker and matches the server size.
- Works in Windows PowerShell 5.1 and PowerShell 7.

.EXAMPLE
.\scripts\download_tlc.ps1 -Months "2026-01","2026-02","2026-03","2026-04","2026-05","2026-06"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string[]]$Months,

    [string]$Service = "yellow",

    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) "data\tlc"),

    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # the progress bar makes Invoke-WebRequest very slow in PowerShell 5.1
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$BaseUrl = "https://d37ci6vzurychx.cloudfront.net"
$TripDir = Join-Path $OutDir $Service
$RefDir = Join-Path $OutDir "reference"
$ManifestPath = Join-Path $OutDir "manifest.csv"

# Accept -Months "2026-01,2026-02" as well as -Months "2026-01","2026-02".
$MonthList = @()
foreach ($m in $Months) { $MonthList += ($m -split ",") | ForEach-Object { $_.Trim() } | Where-Object { $_ } }
foreach ($m in $MonthList) {
    if ($m -notmatch '^\d{4}-(0[1-9]|1[0-2])$') { throw "Month '$m' must look like YYYY-MM" }
}

New-Item -ItemType Directory -Force -Path $TripDir, $RefDir | Out-Null

function Get-RemoteSize([string]$Url) {
    $resp = Invoke-WebRequest -Uri $Url -Method Head -UseBasicParsing
    return [int64]($resp.Headers["Content-Length"] | Select-Object -First 1)
}

function Test-ParquetMarker([string]$Path) {
    $fs = [IO.File]::OpenRead($Path)
    try {
        if ($fs.Length -lt 12) { return $false }
        $head = New-Object byte[] 4; [void]$fs.Read($head, 0, 4)
        [void]$fs.Seek(-4, [IO.SeekOrigin]::End)
        $tail = New-Object byte[] 4; [void]$fs.Read($tail, 0, 4)
        $marker = [Text.Encoding]::ASCII.GetString($head) + [Text.Encoding]::ASCII.GetString($tail)
        return $marker -eq "PAR1PAR1"
    } finally { $fs.Dispose() }
}

function Save-TlcFile([string]$Url, [string]$Dest, [bool]$IsParquet) {
    $remote = Get-RemoteSize $Url
    if ((Test-Path $Dest) -and -not $Force -and ((Get-Item $Dest).Length -eq $remote)) {
        Write-Host "skip (already downloaded, same size): $(Split-Path -Leaf $Dest)"
    } else {
        $tmp = "$Dest.part"
        Write-Host "download: $Url"
        $sw = [Diagnostics.Stopwatch]::StartNew()
        Invoke-WebRequest -Uri $Url -OutFile $tmp -UseBasicParsing
        $sw.Stop()
        $got = (Get-Item $tmp).Length
        if ($got -ne $remote) { Remove-Item $tmp; throw "size mismatch for $Url : got $got, server says $remote" }
        Move-Item -Force $tmp $Dest
        Write-Host ("  {0:N1} MB in {1:N0} s" -f ($got / 1MB), $sw.Elapsed.TotalSeconds)
    }
    if ($IsParquet -and -not (Test-ParquetMarker $Dest)) { throw "$Dest is not a valid Parquet file (PAR1 marker missing)" }
    $hash = (Get-FileHash -Algorithm SHA256 -Path $Dest).Hash.ToLower()
    return [pscustomobject]@{
        file_name         = (Split-Path -Leaf $Dest)
        bytes             = (Get-Item $Dest).Length
        sha256            = $hash
        source_url        = $Url
        downloaded_at_utc = (Get-Item $Dest).LastWriteTimeUtc.ToString("yyyy-MM-ddTHH:mm:ssZ")
    }
}

# Keep earlier manifest rows for files not touched in this run.
$rows = @{}
if (Test-Path $ManifestPath) {
    foreach ($r in (Import-Csv $ManifestPath)) { $rows[$r.file_name] = $r }
}

foreach ($m in $MonthList) {
    $name = "${Service}_tripdata_$m.parquet"
    $row = Save-TlcFile "$BaseUrl/trip-data/$name" (Join-Path $TripDir $name) $true
    $rows[$row.file_name] = $row
}
$zone = Save-TlcFile "$BaseUrl/misc/taxi_zone_lookup.csv" (Join-Path $RefDir "taxi_zone_lookup.csv") $false
$rows[$zone.file_name] = $zone

$rows.Values | Sort-Object file_name |
    Select-Object file_name, bytes, sha256, source_url, downloaded_at_utc |
    Export-Csv -Path $ManifestPath -NoTypeInformation -Encoding UTF8

Write-Host ""
Write-Host "Manifest: $ManifestPath"
$rows.Values | Sort-Object file_name | Format-Table file_name, bytes, sha256 -AutoSize
