@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul || (
    echo Python 3.10 or newer is required: https://www.python.org/downloads/
    pause & exit /b 1
)

if not exist .venv (
    echo Creating virtual environment...
    python -m venv .venv || exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul

where nvidia-smi >nul 2>nul
if %errorlevel%==0 (
    echo NVIDIA GPU detected: installing with CUDA runtime
    python -m pip install -e ".[cuda]" || exit /b 1
) else (
    echo No NVIDIA GPU: installing with DirectML runtime ^(AMD / Intel / any DX12 GPU^)
    python -m pip install -e ".[directml]" || exit /b 1
)

where ffmpeg >nul 2>nul || echo WARNING: ffmpeg not found. Videos will have no audio. Install it with: winget install Gyan.FFmpeg

faceswap models download required
faceswap doctor
echo.
echo Done. Start Face Swap with start.bat
pause
