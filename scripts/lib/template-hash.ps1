# Compatible with callers that dot-source the original PowerShell helper.
function Get-TemplateTextHash {
    param([string]$Path, [switch]$LegacyCrlf)

    $ending = if ($LegacyCrlf) { 'crlf' } else { 'lf' }
    & (Join-Path $PSScriptRoot 'run-docs.ps1') 'lib/doclib' @($Path, $ending)
    if ($LASTEXITCODE -ne 0) { throw "Cannot hash template: $Path" }
}
