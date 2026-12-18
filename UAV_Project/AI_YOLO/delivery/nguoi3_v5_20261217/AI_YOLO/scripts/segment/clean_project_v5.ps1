[CmdletBinding()]
param([switch]$IncludeCaches)
$ErrorActionPreference="Stop"
$aiRoot=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
$planPath=Join-Path $aiRoot "reports\improvement_v5\cleanup_plan.json"
$plan=Get-Content -LiteralPath $planPath -Raw -Encoding utf8 | ConvertFrom-Json
if ($plan.scope -ne $aiRoot) { throw "Cleanup scope changed" }
$usedPhotoIds=Import-Csv -LiteralPath (Join-Path $aiRoot "dataset\segment\sources\floodnet\windows.csv") | Select-Object -ExpandProperty photo -Unique
$allowedDirectories=@(
 "dataset/external/floodnet/draft_052d4e7268a3","dataset/target_candidates",
 "dataset/segment/versions/052d4e7268a3","dataset/segment/versions/dba4bbd472ac",
 "reports/docx_render","reports/original_render","reports/qa/package_smoke_predictions"
)
$allowedFiles=@("reports/package_smoke.tif","reports/viewer_check.js","reports/qa/a08_x3740_y1450.png","reports/qa/target_candidates.jpg")
$done=@()
foreach ($entry in $plan.items) {
    if (!$IncludeCaches -and $entry.relative.EndsWith(".cache")) { continue }
    if (!(Test-Path -LiteralPath $entry.path)) { continue }
    $resolved=(Resolve-Path -LiteralPath $entry.path).Path
    $expected=[System.IO.Path]::GetFullPath((Join-Path $aiRoot $entry.relative))
    if ($resolved -ne $expected -or !$resolved.StartsWith($aiRoot+[System.IO.Path]::DirectorySeparatorChar,[System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Unexpected resolved cleanup path"
    }
    $item=Get-Item -LiteralPath $resolved -Force
    if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { throw "Reparse points are excluded" }
    $allowed=$entry.relative -in $allowedDirectories -or $entry.relative -in $allowedFiles
    if ($entry.relative -match '^dataset/external/floodnet/image/([0-9]+)\.jpg$') {
        if ($Matches[1] -in $usedPhotoIds) { throw "Photograph still used" }
        $allowed=$true
    }
    if ($entry.relative -match '^dataset/.+\.cache$' -and !$item.PSIsContainer) { $allowed=$true }
    if (!$allowed) { throw "Path outside explicit cleanup allowlist" }
    if ($item.PSIsContainer) {
        $links=Get-ChildItem -LiteralPath $resolved -Recurse -Force | Where-Object { $_.Attributes -band [System.IO.FileAttributes]::ReparsePoint }
        if ($links) { throw "A cleanup directory contains reparse points" }
        Remove-Item -LiteralPath $resolved -Recurse -Force
    } else { Remove-Item -LiteralPath $resolved -Force }
    $done+=$entry
}
$donePath=Join-Path $aiRoot "reports\improvement_v5\cleanup_done.json"
$previous=@()
if (Test-Path -LiteralPath $donePath) { $previous=@((Get-Content -LiteralPath $donePath -Raw -Encoding utf8 | ConvertFrom-Json).items) }
$all=@($previous)+@($done)
$total=($all | Measure-Object -Property bytes -Sum).Sum
[pscustomobject]@{scope=$aiRoot;bytes=$total;items=$all;protected=$plan.protected} |
    ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $donePath -Encoding utf8
Write-Output ("Removed {0} items, reclaimed {1:N1} MiB" -f $done.Count, ($total/1MB))
