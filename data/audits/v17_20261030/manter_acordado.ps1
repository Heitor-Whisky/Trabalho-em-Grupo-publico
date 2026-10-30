# Mantém o Windows acordado (sem mudar o plano de energia) até o log indicado terminar ou falhar, no máximo as horas indicadas.
# Uso: pwsh -File manter_acordado.ps1 <log> <padrão de fim> [horas]
param([string]$Log, [string]$Fim, [double]$Horas = 16)
$sig = '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
$k = Add-Type -MemberDefinition $sig -Name Exec -Namespace Acordado -PassThru
$limite = (Get-Date).AddHours($Horas)
while ((Get-Date) -lt $limite) {
    [void]$k::SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    if ((Test-Path -LiteralPath $Log) -and (Select-String -LiteralPath $Log -Pattern $Fim -Quiet)) { break }
    Start-Sleep -Seconds 60
}
[void]$k::SetThreadExecutionState(0x80000000)
"acordado até $(Get-Date -Format HH:mm)"
