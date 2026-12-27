[CmdletBinding()]
param(
    [string]$Target,
    [string]$ProjectName,
    [string]$Owner,
    [string]$Date,
    [string[]]$Profile,
    [string[]]$IncludePack,
    [string[]]$ExcludePack,
    [string[]]$SetValue,
    [string]$ValuesFile,
    [switch]$DryRun,
    [switch]$RequireComplete,
    [switch]$KeepExamples,
    [switch]$ListProfiles,
    [switch]$ListPacks,
    [switch]$ListPlaceholders,
    [switch]$ListValues,
    [switch]$Tsv,
    [switch]$Json,
    [switch]$Help
)

if ($Help) {
    Write-Output @"
用法
  pwsh scripts/init-docs.ps1 -ListProfiles
  pwsh scripts/init-docs.ps1 -ListPacks [-Tsv]
  pwsh scripts/init-docs.ps1 -ListPlaceholders -Profile personal [-Tsv]
  pwsh scripts/init-docs.ps1 -ListValues -Profile personal > fields.txt
  pwsh scripts/init-docs.ps1 -Target ../demo -ProjectName demo -Owner alice -Profile personal -DryRun

可叠加 -IncludePack api,tooling、-ExcludePack、-Date YYYY-MM-DD、-ValuesFile fields.txt。
直接调用脚本时可用 -SetValue @('KEY=VALUE', '路径::KEY=VALUE') 传多项。
-RequireComplete 拒绝未填字段，-KeepExamples 保留填写示例，-Json 输出机器可读结果。
退出码 0 成功，2 参数或路径，3 冲突，4 模板清单，5 读写，6 未填字段。
"@
    exit 0
}

$cli = foreach ($paramName in $PSBoundParameters.Keys) {
    if ($paramName -in [System.Management.Automation.PSCmdlet]::CommonParameters) { continue }
    $option = if ($paramName -eq 'SetValue') { 'set' } else {
        ($paramName -creplace '([a-z])([A-Z])', '$1-$2').ToLowerInvariant()
    }
    foreach ($value in $PSBoundParameters[$paramName]) {
        if ($value -is [switch]) {
            if ($value) { "--$option" }
        } else {
            "--$option=$value"
        }
    }
}
& (Join-Path $PSScriptRoot 'lib/run-docs.ps1') init-docs @($cli)
exit $LASTEXITCODE
