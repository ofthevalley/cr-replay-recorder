$p=Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'replay_server\.py' -and $_.Name -match 'python' }
$p | % { "$($_.ProcessId) $($_.CommandLine)"; Stop-Process -Id $_.ProcessId -Force }
