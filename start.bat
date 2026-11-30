@echo off
cd /d "%~dp0"
if not exist .venv call install.bat
call .venv\Scripts\activate.bat
faceswap serve %*
