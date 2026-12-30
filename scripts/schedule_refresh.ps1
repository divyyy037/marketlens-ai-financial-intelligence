[CmdletBinding(SupportsShouldProcess)]
param([string]$At = "10:30")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = (Resolve-Path -LiteralPath (Join-Path $root ".venv\Scripts\pythonw.exe")).Path
$when = [datetime]::ParseExact($At, "HH:mm", [cultureinfo]::InvariantCulture)
$name = "MarketLens daily refresh"
if ($PSCmdlet.ShouldProcess($name, "Register daily local MySQL refresh at $At while signed in")) {
    $action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $root -Argument 'scripts\daily_refresh.py'
    $trigger = New-ScheduledTaskTrigger -Daily -At $when
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 30)
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Description "MarketLens SEC and quote refresh. Starts Docker and MySQL when necessary."
}
