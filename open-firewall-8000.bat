@echo off
rem Add a Windows Firewall inbound rule for TCP 8000 (needs admin).
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Requesting administrator rights...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
netsh advfirewall firewall add rule name="DaFeiYu Voice API 8000" dir=in action=allow protocol=TCP localport=8000
echo Done. Phone: http://^<PC-LAN-IP^>:8000
pause
