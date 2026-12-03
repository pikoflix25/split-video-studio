@echo off
title Split Video Studio
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo Python nahi mila! python.org se Python 3.11+ install karo aur "Add to PATH" tick karo.
  echo ffmpeg install karne ki zaroorat NAHI hai - wo app ke andar hai.
  pause
  exit /b 1
)
if exist ffmpeg-bin\ffmpeg.exe (
  echo ffmpeg app ke andar mil gaya - kuch install nahi karna.
) else (
  echo ffmpeg app ke andar nahi mila - app khulte hi khud download kar legi.
)
python app.py
if errorlevel 1 pause
