"""Split Video Studio — GitHub auto-update.

Kaam karne ka tareeqa (Hamid ke liye):
1. GitHub par `pikoflix25/split-video-studio` naam se EMPTY public repo banao.
2. Is project ka code us repo mein push karo (pehli dafa).
3. Jab bhi update dena ho: code badlo -> commit -> GitHub par
   **Releases > Draft a new release** -> tag `v1.0.1` (version hamesha
   `config.py` wale __version__ se milni chahiye) -> source code .zip
   attach ho jata hai (GitHub khud deta hai).
4. Users ki app khulte hi GitHub API se latest release check karegi.
   Naya version mile to sunehri (gold) banner dikhega:
   "Update available v1.0.1 — Update karo". Click karte hi zip
   download hoga, extract hoga aur app khud update ho kar restart
   ho jayegi. User ko kuch manual nahi karna.

Note: update ke liye repo PUBLIC hona chahiye (ya release public).
Koi login / token user ke PC par nahi mangta — sirf public API call.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from config import GITHUB_API_LATEST, __version__


def _parse_version(tag):
    tag = str(tag).strip().lstrip("vV")
    parts = []
    for p in tag.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


EXE_ASSET_NAME = "SplitVideoStudio.exe"


def _exe_asset_url(data):
    """Release ke assets mein se Windows EXE dhoondo (GitHub Actions
    har release par ye EXE banakar attach karta hai)."""
    for asset in data.get("assets") or []:
        if asset.get("name") == EXE_ASSET_NAME:
            return asset.get("browser_download_url")
    return None


def check_for_update(timeout=10):
    """Return dict: {available, latest, url, exe_url, notes} ya
    {available: False} / {error: ...} jab internet/repo na mile
    (app phir bhi chalegi)."""
    try:
        req = urllib.request.Request(
            GITHUB_API_LATEST, headers={"User-Agent": "SplitVideoStudio"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - offline/repo-missing is normal
        return {"available": False, "error": str(exc)}
    latest = str(data.get("tag_name") or "").strip()
    if not latest:
        return {"available": False, "error": "Release nahi mili"}
    if _parse_version(latest) > _parse_version(__version__):
        return {
            "available": True,
            "latest": latest,
            # script mode: source zip | EXE mode: release asset
            "url": data.get("zipball_url") or data.get("html_url"),
            "exe_url": _exe_asset_url(data),
            "notes": data.get("body") or "",
            "page": data.get("html_url") or "",
        }
    return {"available": False, "latest": latest}


def is_frozen():
    """Kya app EXE (PyInstaller) ke tor par chal rahi hai?"""
    return bool(getattr(sys, "frozen", False))


def download_and_apply_exe(asset_url, on_log=None):
    """Naya EXE download karo aur purane EXE se replace karke restart karo.
    Windows chalte hue EXE ko overwrite nahi karne deta, is liye ek chhoti
    batch file banayi jati hai jo: 2 sec ruke -> naya EXE purani jagah
    move kare -> app dobara khole. User ko kuch manual nahi karna."""
    def log(msg):
        if on_log:
            on_log(msg)

    if not is_frozen():
        raise RuntimeError("EXE update sirf EXE version mein chalti hai.")
    current_exe = sys.executable
    tmpdir = tempfile.mkdtemp(prefix="splitstudio_update_")
    new_exe = os.path.join(tmpdir, EXE_ASSET_NAME)
    log("Naya version download ho raha hai...")
    req = urllib.request.Request(asset_url, headers={"User-Agent": "SplitVideoStudio"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(new_exe, "wb") as fh:
        shutil.copyfileobj(resp, fh)
    if os.path.getsize(new_exe) < 1_000_000:
        raise RuntimeError("Download poora nahi hua — dobara try karo.")
    bat_path = os.path.join(tmpdir, "apply_update.bat")
    with open(bat_path, "w", encoding="utf-8") as fh:
        fh.write(
            "@echo off\n"
            "timeout /t 2 /nobreak >nul\n"
            f'move /Y "{new_exe}" "{current_exe}"\n'
            f'start "" "{current_exe}"\n'
            "exit\n"
        )
    log("Update tayyar — app restart ho rahi hai...")
    subprocess.Popen(["cmd", "/c", bat_path],
                     creationflags=subprocess.DETACHED_PROCESS)
    return True


def download_and_apply(zip_url, on_log=None):
    """Zip download karo, extract karo, update.bat banao jo app band
    hone ke baad files replace karke app dobara khol de."""
    def log(msg):
        if on_log:
            on_log(msg)

    app_dir = os.path.dirname(os.path.abspath(__file__))
    tmpdir = tempfile.mkdtemp(prefix="splitstudio_update_")
    zip_path = os.path.join(tmpdir, "update.zip")
    log("Update download ho raha hai...")
    req = urllib.request.Request(zip_url, headers={"User-Agent": "SplitVideoStudio"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(zip_path, "wb") as fh:
        shutil.copyfileobj(resp, fh)
    log("Extract ho raha hai...")
    extract_dir = os.path.join(tmpdir, "extracted")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(extract_dir)
    # GitHub zipball mein top folder hota hai: user-repo-<sha>/
    roots = [os.path.join(extract_dir, d) for d in os.listdir(extract_dir)]
    src = roots[0] if roots and os.path.isdir(roots[0]) else extract_dir
    # Windows batch: 2 sec ruko (app band ho), files copy karo, app kholo.
    bat_path = os.path.join(tmpdir, "apply_update.bat")
    main_py = os.path.join(app_dir, "app.py")
    with open(bat_path, "w", encoding="utf-8") as fh:
        fh.write(
            "@echo off\n"
            "timeout /t 2 /nobreak >nul\n"
            f'xcopy "{src}" "{app_dir}" /E /Y /Q\n'
            f'start "" "{sys.executable}" "{main_py}"\n'
            "exit\n"
        )
    # Source zip mein ffmpeg nahi hota (repo mein binary nahi rakhi jati)
    # — update ke baad agar ffmpeg missing ho to abhi download kar lo,
    # taake user ko dobara kabhi ffmpeg ka sawal na aaye.
    try:
        import engine as _engine
        _engine.ensure_ffmpeg(on_log=log)
    except Exception:  # noqa: BLE001 - update phir bhi chalega
        pass
    log("Update tayyar — app restart ho rahi hai...")
    if os.name == "nt":
        subprocess.Popen(["cmd", "/c", bat_path],
                         creationflags=subprocess.DETACHED_PROCESS)
    else:
        # Linux/Mac: seedha copy kar do, restart user khud kare
        for item in os.listdir(src):
            s = os.path.join(src, item)
            d = os.path.join(app_dir, item)
            if os.path.isdir(s):
                shutil.copytree(s, d, dirs_exist_ok=True)
            else:
                shutil.copy2(s, d)
        log("Files copy ho gayi hain — app band karke dobara kholo.")
        return False
    return True
