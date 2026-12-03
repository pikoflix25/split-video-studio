@echo off
REM Split Video Studio — apne Windows PC par EXE banao (local build).
REM GitHub Actions wala tareeqa recommended hai (release par auto-build),
REM ye sirf tab jab apne PC par foran EXE chahiye ho.
title Split Video Studio - Build EXE
cd /d "%~dp0.."
python --version >nul 2>&1
if errorlevel 1 (
  echo Python nahi mila! python.org se Python 3.11+ install karo (Add to PATH tick karo).
  pause
  exit /b 1
)
echo PyInstaller install ho raha hai...
pip install pyinstaller pillow
if not exist ffmpeg-bin\ffmpeg.exe (
  echo ffmpeg download ho raha hai (gyan.dev)...
  powershell -Command "Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile ffmpeg.zip; Expand-Archive ffmpeg.zip -DestinationPath ffmpeg-dl; New-Item -ItemType Directory -Force -Path ffmpeg-bin | Out-Null; Copy-Item ffmpeg-dl\ffmpeg-*\bin\ffmpeg.exe ffmpeg-bin\; Copy-Item ffmpeg-dl\ffmpeg-*\bin\ffprobe.exe ffmpeg-bin\"
)
echo EXE ban raha hai...
pyinstaller split-video-studio.spec --noconfirm
echo.
echo Ho gaya! EXE yahan hai: dist\SplitVideoStudio.exe
pause
