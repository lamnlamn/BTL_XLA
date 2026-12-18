[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$DocumentPath)
$ErrorActionPreference="Stop"
$documentFile=Get-Item -LiteralPath $DocumentPath
if ($documentFile.Extension -ne ".docx") { throw "A DOCX document is required." }
$pdfPath=[System.IO.Path]::ChangeExtension($documentFile.FullName,"pdf")
$word=$null
$doc=$null
try {
    # Native file conversion fallback when the bundled renderer has no LibreOffice on Windows.
    $word=New-Object -ComObject Word.Application
    $word.Visible=$false
    $word.DisplayAlerts=0
    $doc=$word.Documents.Open($documentFile.FullName,$false,$true)
    $doc.ExportAsFixedFormat($pdfPath,17)
    $pages=$doc.ComputeStatistics(2)
    Write-Output "$pages pages"
    Write-Output $pdfPath
} finally {
    if ($null -ne $doc) { $doc.Close(0); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
    if ($null -ne $word) { $word.Quit(); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) }
}
