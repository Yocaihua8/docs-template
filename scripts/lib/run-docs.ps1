# Shared launcher. Keep the caller's current directory and forward the CLI exit code.
param([string]$Entry, [string[]]$Arguments)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$scriptPath = Join-Path $PSScriptRoot "../$Entry.py"
$names = if ($IsWindows -or $env:OS -eq 'Windows_NT') { 'py', 'python', 'python3' } else { 'python3', 'python' }
foreach ($name in $names) {
    $python = $ExecutionContext.InvokeCommand.GetCommand($name, [System.Management.Automation.CommandTypes]::Application)
    if ($python) {
        $flags = @(if ($name -eq 'py') { '-3' })
        & $python.Source @flags -BEsS -X utf8 $scriptPath @Arguments
        exit $LASTEXITCODE
    }
}
[Console]::Error.WriteLine('需要 Python 3.8+。请确认 py -3 或 python3 可用。')
exit 2
