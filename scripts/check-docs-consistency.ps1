$cli = if ($args.Count -eq 1 -and $args[0] -in @('-Help', '-h', '--help')) { '--help' } else { $args }
& (Join-Path $PSScriptRoot 'lib/run-docs.ps1') check-docs-consistency @($cli)
exit $LASTEXITCODE
