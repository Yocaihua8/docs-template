param(
    [Parameter(Position = 0)][string]$Target = '.',
    [switch]$Help,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$RemainingArguments
)
if ($RemainingArguments) {
    [Console]::Error.WriteLine('Only one target may be provided.')
    exit 2
}
$cli = if ($Help -or $Target -in @('-h', '--help')) { '--help' } else { "--target=$Target" }
& (Join-Path $PSScriptRoot 'lib/run-docs.ps1') check-doc-links @($cli)
exit $LASTEXITCODE
