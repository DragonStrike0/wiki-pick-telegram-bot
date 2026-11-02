@echo off
title Wiki-Pick bot - lancement automatique
cd /d "%~dp0"
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Wiki-Pick bot.lnk"
set "TARGET=%~dp0demarrer-windows.bat"
set "WD=%~dp0"

if not exist "%LNK%" goto enable
del "%LNK%"
echo.
echo Lancement automatique DESACTIVE.
echo Le bot ne demarrera plus tout seul avec Windows.
echo.
pause
exit /b

:enable
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath=$env:TARGET; $s.WorkingDirectory=$env:WD; $s.WindowStyle=7; $s.Save()"
if not exist "%LNK%" goto fail
echo.
echo Lancement automatique ACTIVE.
echo A chaque ouverture de ta session Windows, le bot demarrera tout seul,
echo dans une fenetre reduite dans la barre des taches.
echo Pour le desactiver : relance ce fichier.
echo.
pause
exit /b

:fail
echo Impossible de creer le raccourci de demarrage.
pause
exit /b 1
