@echo off
setlocal
rem Pemasang APD untuk Windows (per pengguna, tanpa hak administrator)
set "SUMBER=%~dp0.."
set "APP=%LOCALAPPDATA%\Programs\APD"
where py >nul 2>&1 || (echo Python belum ada. Pasang dari https://www.python.org/downloads/ lalu jalankan lagi. & pause & exit /b 1)
py -3 -c "import tkinter" >nul 2>&1 || (echo Tkinter belum ada. Pasang ulang Python dengan opsi tcl/tk. & pause & exit /b 1)
py -3 -m pip install --user pyserial || echo pyserial gagal dipasang, monitor memakai arduino-cli.
if exist "%APP%\apd_ui" rmdir /s /q "%APP%\apd_ui"
mkdir "%APP%\apd_ui" "%APP%\locale" "%APP%\assets" 2>nul
copy /y "%SUMBER%\apd_*.py" "%APP%\" >nul || goto gagal
copy /y "%SUMBER%\apd_ui\*.py" "%APP%\apd_ui\" >nul || goto gagal
copy /y "%SUMBER%\locale\*.json" "%APP%\locale\" >nul || goto gagal
copy /y "%SUMBER%\assets\*" "%APP%\assets\" >nul || goto gagal
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs')+'\APD.lnk'); $s.TargetPath=(Get-Command pyw).Source; $s.Arguments='-3 \"'+$env:APP+'\apd_app.py\"'; $s.IconLocation=$env:APP+'\assets\apd.ico'; $s.Save()" || goto gagal
echo APD terpasang. Cari "APD" di Start Menu.
pause
exit /b 0
:gagal
echo Pemasangan gagal. Lihat pesan di atas.
pause
exit /b 1
