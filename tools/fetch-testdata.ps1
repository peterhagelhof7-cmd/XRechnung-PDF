# Lädt die Testdaten nach tests\data (nicht im Git, siehe .gitignore):
#   kosit\    offizielle XRechnung-Testsuite der KoSIT (UBL + CII), Apache-2.0
#   zugferd\  ZUGFeRD-2.5.2-Beispiel-PDFs + Negativfälle aus dem Mustang-Projekt, Apache-2.0
# Versionen sind festgenagelt, damit Testläufe reproduzierbar bleiben.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$KositUrl = 'https://github.com/itplr-kosit/xrechnung-testsuite/releases/download/v2026-08-31/xrechnung-3.0.2-testsuite-2026-08-31.zip'
$MustangSha = 'f9678ecef593a970b76cf0622b64825a45f17b8d'
$MustangPattern = '(ZF252_Beispiele/.*_fx\.pdf$|MustangGnuaccountingBeispielRE-20170509_505\.pdf$|ORDER-X_EX01.*\.pdf$|EmptyPDFA1\.pdf$|EXTENDED_Fremdwaehrung.*\.pdf$)'

$root = Split-Path -Parent $PSScriptRoot
$data = Join-Path $root 'tests\data'
$kosit = Join-Path $data 'kosit'
$zf = Join-Path $data 'zugferd'
New-Item -ItemType Directory -Force $kosit, $zf | Out-Null

# --- KoSIT
$zip = Join-Path $env:TEMP 'xrechnung-testsuite.zip'
$tmp = Join-Path $env:TEMP ('xr-testsuite-' + [guid]::NewGuid())
Write-Host "KoSIT-Testsuite laden ..."
Invoke-WebRequest -Uri $KositUrl -OutFile $zip -UseBasicParsing
Expand-Archive -Path $zip -DestinationPath $tmp -Force
Get-ChildItem -Path (Join-Path $tmp 'instances') -Recurse -Filter *.xml | ForEach-Object {
    Copy-Item $_.FullName -Destination (Join-Path $kosit $_.Name) -Force
}
Remove-Item $zip, $tmp -Recurse -Force
Write-Host ("  {0} XML-Dateien" -f (Get-ChildItem $kosit -Filter *.xml).Count)

# --- Mustang / ZUGFeRD
Write-Host "ZUGFeRD-Beispiele laden ..."
$tree = Invoke-RestMethod -Uri "https://api.github.com/repos/ZUGFeRD/mustangproject/git/trees/$($MustangSha)?recursive=1" -UseBasicParsing
$files = $tree.tree | Where-Object { $_.type -eq 'blob' -and $_.path -match $MustangPattern }
foreach ($f in $files) {
    $enc = ($f.path -split '/' | ForEach-Object { [uri]::EscapeDataString($_) }) -join '/'
    $target = Join-Path $zf (Split-Path -Leaf $f.path)
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/ZUGFeRD/mustangproject/$MustangSha/$enc" -OutFile $target -UseBasicParsing
}
Write-Host ("  {0} PDF-Dateien" -f (Get-ChildItem $zf -Filter *.pdf).Count)
