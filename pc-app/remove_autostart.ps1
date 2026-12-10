Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "KubikLimitov.lnk") -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*kubik_sender.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Write-Host "[ok] Autostart removed, program stopped"
