[CmdletBinding()]
param(
    [ValidateSet("check","infer","train","import","resume","test")]
    [string]$Action="check",
    [string]$Source,
    [string]$DatasetName,
    [string]$PythonPath,
    [string]$Weights,
    [int]$ImageSize=0,
    [int]$Epochs=20,
    [string[]]$RepeatSource
)
$ErrorActionPreference="Stop"
$aiRoot=$PSScriptRoot
$segment=Join-Path $aiRoot "scripts\segment"
if (!$PSBoundParameters.ContainsKey("RepeatSource")) {
    $RepeatSource=@()
    foreach ($sourceName in @("tif_lawn","tif_roads")) {
        if (Test-Path -LiteralPath (Join-Path $aiRoot ("dataset\segment\sources\"+$sourceName))) { $RepeatSource+=($sourceName+"=4") }
    }
}
if (!$PythonPath) {
    $venvPython=Join-Path $aiRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPython) { $PythonPath=$venvPython }
    else { $PythonPath=(Get-Command python -ErrorAction Stop).Source }
}
if (!$Weights) { $Weights=Join-Path $aiRoot "weights\best.pt" }
if ($ImageSize -eq 0) {
    $weightInfo=[System.IO.Path]::ChangeExtension($Weights,"json")
    $ImageSize=512
    if (Test-Path -LiteralPath $weightInfo) {
        $config=Get-Content -LiteralPath $weightInfo -Raw -Encoding utf8 | ConvertFrom-Json
        if ($config.imgsz) { $ImageSize=[int]$config.imgsz }
    }
}
function Invoke-ProjectPython {
    param([string[]]$PythonArguments)
    & $PythonPath -B -X utf8 @PythonArguments
    if ($LASTEXITCODE -ne 0) { throw "Python failed with exit code $LASTEXITCODE" }
}
switch ($Action) {
    "check" { Invoke-ProjectPython -PythonArguments @((Join-Path $segment "train.py"),"--check") }
    "test" { Invoke-ProjectPython -PythonArguments @((Join-Path $segment "test_pipeline.py")) }
    "infer" {
        if (!$Source -or !(Test-Path -LiteralPath $Source -PathType Leaf)) {
            throw "Supply -Source with the original GeoTIFF path."
        }
        if (!(Test-Path -LiteralPath $Weights -PathType Leaf)) { throw "Checkpoint missing. Supply -Weights." }
        Invoke-ProjectPython -PythonArguments @((Join-Path $segment "export_tif.py"),"--source",$Source,"--weights",$Weights,"--imgsz","$ImageSize","--viewer")
    }
    "train" {
        $trainArguments=@((Join-Path $segment "train.py"),"--epochs","$Epochs","--imgsz","$ImageSize","--lr","0.0003")
        if (Test-Path -LiteralPath $Weights -PathType Leaf) { $trainArguments+=@("--init",$Weights) }
        foreach ($repeat in $RepeatSource) { $trainArguments+=@("--repeat-source",$repeat) }
        Invoke-ProjectPython -PythonArguments $trainArguments
    }
    "import" {
        if (!$DatasetName -or !$Source) { throw "Supply -DatasetName and -Source with a labeled dataset." }
        Invoke-ProjectPython -PythonArguments @((Join-Path $segment "add_data.py"),$DatasetName,$Source)
        Invoke-ProjectPython -PythonArguments @((Join-Path $segment "review.py"))
    }
    "resume" {
        if (!$Weights -or (Split-Path $Weights -Leaf) -ne "last.pt") { throw "Supply -Weights pointing to an interrupted last.pt." }
        Invoke-ProjectPython -PythonArguments @((Join-Path $segment "train.py"),"--resume",$Weights)
    }
}
