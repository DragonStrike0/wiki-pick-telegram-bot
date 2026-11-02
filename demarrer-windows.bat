@echo off
title Wiki-Pick bot
cd /d "%~dp0"

rem ---------- 1. Trouver Python 3.10+ ----------
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul && set "PY=py -3"
if defined PY goto env
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul && set "PY=python"
if defined PY goto env
goto nopython

rem ---------- 2. Premier lancement : demander le token ----------
:env
if exist ".env" goto venv
echo.
echo ==================================================
echo   PREMIERE INSTALLATION
echo ==================================================
echo.
echo Colle le token de ton bot Telegram, donne par @BotFather,
echo puis appuie sur Entree.  Pour coller : clic droit ou Ctrl+V.
echo.
:asktoken
set "TOKEN="
set /p "TOKEN=Token : "
echo %TOKEN%| findstr /r "^[0-9][0-9]*:[A-Za-z0-9_-][A-Za-z0-9_-]*$" >nul || goto badtoken
> ".env" echo TELEGRAM_TOKEN=%TOKEN%
>> ".env" echo TZ=Europe/Paris
echo Token enregistre.
goto venv
:badtoken
echo Ce token ne semble pas valide. Il ressemble a 7712345678:AAHk3... - recommence.
goto asktoken

rem ---------- 3. Installer les dependances (une seule fois) ----------
:venv
if exist ".venv\Scripts\python.exe" goto deps
echo.
echo Installation des composants, une seule fois, environ 1 minute...
%PY% -m venv .venv || goto fail
:deps
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto fail

rem ---------- 4. Lancer le bot ----------
cls
echo ==================================================
echo   Wiki-Pick bot
echo   Laisse cette fenetre ouverte, tu peux la reduire.
echo   La fermer arrete le bot.
echo ==================================================
echo.
".venv\Scripts\python.exe" -m wikipick_bot
echo.
echo Le bot s'est arrete. Lis le message juste au-dessus.
pause
exit /b

:nopython
echo.
echo Python 3.10 ou plus recent est introuvable sur ce PC.
echo Installe-le depuis python.org en cochant "Add python.exe to PATH",
echo puis relance ce fichier. J'ouvre la page de telechargement...
start "" https://www.python.org/downloads/
pause
exit /b 1

:fail
echo.
echo L'installation a echoue. Verifie ta connexion Internet et relance ce fichier.
pause
exit /b 1
