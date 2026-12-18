[CmdletBinding()]
param()
$ErrorActionPreference="Stop"
$aiRoot=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
$delivery=Join-Path $aiRoot "delivery\nguoi3_v5_20261217"
$proof=Get-Content -LiteralPath (Join-Path $delivery "evaluation\package_checks.json") -Raw -Encoding utf8 | ConvertFrom-Json
$model=Get-FileHash -LiteralPath (Join-Path $delivery "AI_YOLO\weights\best.pt") -Algorithm SHA256
if ($model.Hash.ToLowerInvariant() -ne $proof.model_sha256) { throw "The replacement package has not passed verification" }
foreach ($required in @("BAO_CAO_NGUOI_3_V5.docx","BAO_CAO_NGUOI_3_V5.pdf","results\checks.json","evaluation\portable_checks.json")) {
    if (!(Test-Path -LiteralPath (Join-Path $delivery $required) -PathType Leaf)) { throw "Incomplete replacement package" }
}
$history=Join-Path $aiRoot "reports\history\v4"
New-Item -ItemType Directory -Path $history -Force | Out-Null
foreach ($name in @("BAO_CAO_NGUOI_3.docx","BAO_CAO_NGUOI_3.pdf","delivery.json","requirements.txt","environment.json")) {
    $old=Join-Path $aiRoot ("delivery\nguoi3_20261217\"+$name)
    if (Test-Path -LiteralPath $old -PathType Leaf) { Copy-Item -LiteralPath $old -Destination (Join-Path $history $name) -Force }
}
$removed=@()
foreach ($relative in @("delivery/nguoi3_20261217","delivery/nguoi3_20261217.zip")) {
    $target=Join-Path $aiRoot $relative
    if (!(Test-Path -LiteralPath $target)) { continue }
    $resolved=(Resolve-Path -LiteralPath $target).Path
    $expected=[System.IO.Path]::GetFullPath($target)
    if ($resolved -ne $expected -or !$resolved.StartsWith($aiRoot+"\",[System.StringComparison]::OrdinalIgnoreCase)) { throw "Unsafe cleanup target" }
    $item=Get-Item -LiteralPath $resolved -Force
    if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { throw "Linked cleanup target" }
    if ($item.PSIsContainer) {
        $contents=Get-ChildItem -LiteralPath $resolved -Recurse -Force
        if ($contents | Where-Object {$_.Attributes -band [System.IO.FileAttributes]::ReparsePoint}) { throw "Linked member in obsolete package" }
        $bytes=($contents | Where-Object {!$_.PSIsContainer} | Measure-Object -Property Length -Sum).Sum
        Remove-Item -LiteralPath $resolved -Recurse -Force
    } else {
        $bytes=$item.Length
        Remove-Item -LiteralPath $resolved -Force
    }
    $removed+=[pscustomobject]@{relative=$relative;path=$resolved;bytes=$bytes;reason="Obsolete duplicate V4 handoff. V4 checkpoint, evaluation and historical Word/PDF retained."}
}
$log=Join-Path $aiRoot "reports\improvement_v5\cleanup_done.json"
$previous=Get-Content -LiteralPath $log -Raw -Encoding utf8 | ConvertFrom-Json
$all=@($previous.items)+@($removed)
[pscustomobject]@{scope=$aiRoot;bytes=($all | Measure-Object -Property bytes -Sum).Sum;items=$all;protected=$previous.protected} |
    ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $log -Encoding utf8
Write-Output ("Removed {0} obsolete handoff items" -f $removed.Count)
