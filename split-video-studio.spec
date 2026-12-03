# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec — Split Video Studio ko ek single Windows EXE banata hai.

ffmpeg.exe + ffprobe.exe EXE ke andar bundled hote hain, is liye user ko
Python ya ffmpeg kuch bhi install nahi karna parta — sirf EXE download
karo aur double-click karo.

Build (GitHub Actions karta hai, ya apne PC par scripts/build_exe.bat):
    1. ffmpeg-bin/ folder mein ffmpeg.exe aur ffprobe.exe rakho
       (gyan.dev ffmpeg-release-essentials.zip se — bin/ folder)
    2. pyinstaller split-video-studio.spec
    3. dist/SplitVideoStudio.exe tayyar
"""
import glob
import os

block_cipher = None

# ffmpeg binaries — agar folder mein hon to bundle karo
ffmpeg_bins = []
for exe in glob.glob(os.path.join("ffmpeg-bin", "*.exe")):
    ffmpeg_bins.append((exe, "."))

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=ffmpeg_bins,
    datas=[("assets/logo.png", "assets")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="SplitVideoStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # windowed app — kaala console nahi dikhega
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/logo.ico",
)
