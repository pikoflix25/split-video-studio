"""Split Video Studio — ffmpeg engine.

Ek top video + loop ki hui bottom videos = ek split-screen video.
- Bottom folder ki videos repeat hoti hain jab tak top video ki
  (speed ke baad wali) duration cover na ho jaye.
  Misal: top 60s, bottom clips 30s+30s -> bottom mein 2 clips jud jati hain.
- Audio: Top only / Bottom only / Dono (mix).
- Speed: top aur bottom alag-alag (0.5x - 2.0x).
- Logo, sticker, caption, beech wali divider line — sab ffmpeg overlay.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def _find_bin(name):
    """ffmpeg / ffprobe dhoondo — is order mein:
    1. EXE ke andar bundled (PyInstaller _MEIPASS)
    2. EXE ke saath wala folder / ffmpeg/bin / bin
    3. System PATH
    EXE version mein user ko kuch install nahi karna parta — ffmpeg
    app ke andar hi bundled hota hai."""
    exe_name = name + (".exe" if os.name == "nt" else "")
    candidates = []
    if getattr(sys, "frozen", False):
        # PyInstaller onefile: binaries temp folder mein extract hote hain
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, exe_name))
        # EXE jahan para hai, uske saath wala folder
        candidates.append(os.path.join(os.path.dirname(sys.executable), exe_name))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates += [
        os.path.join(here, exe_name),
        # v1.1.1: ffmpeg app ke andar bundled hai (ffmpeg-bin/ffmpeg.exe)
        # — user ko kuch install nahi karna parta.
        os.path.join(here, "ffmpeg-bin", exe_name),
        os.path.join(here, "ffmpeg", "bin", exe_name),
        os.path.join(here, "bin", exe_name),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return shutil.which(name) or name


def ffmpeg_bin():
    return _find_bin("ffmpeg")


def ffprobe_bin():
    return _find_bin("ffprobe")


def check_ffmpeg():
    """Return (ok, message)."""
    try:
        r = _run([ffmpeg_bin(), "-version"])
        if r.returncode == 0:
            return True, "ffmpeg mil gaya"
    except (FileNotFoundError, OSError):
        pass
    if getattr(sys, "frozen", False):
        return False, (
            "EXE ke andar ffmpeg nahi mila — ye EXE corrupt lagta hai. "
            "GitHub Releases se dobara download karo."
        )
    return False, (
        "ffmpeg nahi mila. App khud download kar legi — 'OK' dabao aur "
        "download ka sawal aaye to 'Yes' karo. Ya ffmpeg.exe ko app ke "
        "ffmpeg-bin folder mein rakh do."
    )


FFMPEG_DOWNLOAD_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"


def _download_with_resume(url, dest, on_log=None, chunk=10 * 1024 * 1024):
    """Bara file tukdon (Range requests) mein download karo — beech mein
    net toot jaye to wahi tukda dobara, poora file dobara nahi."""
    import urllib.request
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers={**headers, "Range": "bytes=0-1023"})
    with urllib.request.urlopen(req, timeout=60) as r:
        cr = r.headers.get("Content-Range")
        total = int(cr.split("/")[-1]) if cr and "/" in cr else int(
            r.headers.get("Content-Length") or 0)
    if total <= 0:
        raise IOError("Download size maloom nahi ho saka.")
    have = os.path.getsize(dest) if os.path.exists(dest) else 0
    with open(dest, "ab") as f:
        pos = have
        while pos < total:
            end = min(pos + chunk - 1, total - 1)
            last_err = None
            for _ in range(5):
                try:
                    req = urllib.request.Request(
                        url, headers={**headers, "Range": f"bytes={pos}-{end}"})
                    with urllib.request.urlopen(req, timeout=180) as r:
                        data = r.read()
                    if len(data) != end - pos + 1:
                        raise IOError(f"tukda chhota mila ({len(data)} bytes)")
                    f.write(data)
                    f.flush()
                    pos += len(data)
                    if on_log:
                        on_log(f"ffmpeg download: {pos // (1024 * 1024)} / "
                               f"{total // (1024 * 1024)} MB")
                    break
                except Exception as exc:  # noqa: BLE001 - retry karo
                    last_err = exc
                    time.sleep(2)
            else:
                raise IOError(f"Download ruk gaya: {last_err}")
    if os.path.getsize(dest) != total:
        raise IOError("Download poori nahi hui.")


def ensure_ffmpeg(on_log=None):
    """ffmpeg nahi mila to gyan.dev se essentials zip download karke
    sirf ffmpeg.exe ko app ke ffmpeg-bin/ folder mein extract karo.
    Returns (ok, message). Ek dafa ho jaye to dobara kabhi nahi mangega."""
    ok, _ = check_ffmpeg()
    if ok:
        return True, "ffmpeg pehle se mojood hai"
    app_dir = os.path.dirname(os.path.abspath(__file__))
    bin_dir = os.path.join(app_dir, "ffmpeg-bin")
    os.makedirs(bin_dir, exist_ok=True)
    target = os.path.join(bin_dir, "ffmpeg.exe")
    if os.path.isfile(target):
        return True, "ffmpeg mil gaya"
    try:
        import urllib.request  # noqa: F401 - (kept for clarity)
        import zipfile
        if on_log:
            on_log("ffmpeg download ho raha hai (ek dafa, ~40 MB)…")
        tmpdir = tempfile.mkdtemp(prefix="splitstudio_ffmpeg_")
        zip_path = os.path.join(tmpdir, "ffmpeg.zip")
        _download_with_resume(FFMPEG_DOWNLOAD_URL, zip_path, on_log)
        if on_log:
            on_log("ffmpeg extract ho raha hai…")
        with zipfile.ZipFile(zip_path) as zf:
            member = next(
                (n for n in zf.namelist() if n.endswith("/bin/ffmpeg.exe")), None)
            if not member:
                return False, "Downloaded file mein ffmpeg.exe nahi mila."
            with zf.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
        shutil.rmtree(tmpdir, ignore_errors=True)
    except Exception as exc:  # noqa: BLE001
        return False, f"ffmpeg download nahi ho saka: {exc}"
    ok2, _ = check_ffmpeg()
    if ok2:
        return True, "ffmpeg download ho gaya aur app ke andar rakh diya gaya."
    return False, "ffmpeg download to ho gaya lekin chal nahi raha."


def probe(path):
    """Duration (sec) aur audio hai ya nahi.
    Pehle ffprobe se; na mile to ffmpeg -i ki output parse karo —
    is liye app ke sath sirf ffmpeg.exe bundle karna hi kaafi hai,
    ffprobe.exe alag se nahi chahiye."""
    duration = 0.0
    has_audio = False
    try:
        r = _run([
            ffprobe_bin(), "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", path,
        ])
        try:
            data = json.loads(r.stdout or "{}")
        except json.JSONDecodeError:
            data = {}
        try:
            duration = float(data.get("format", {}).get("duration") or 0)
        except (TypeError, ValueError):
            duration = 0.0
        has_audio = any(s.get("codec_type") == "audio"
                        for s in data.get("streams", []))
    except (FileNotFoundError, OSError):
        pass
    if duration > 0 or has_audio:
        return {"duration": duration, "has_audio": has_audio}
    # Fallback: ffmpeg -i parse karo
    try:
        r2 = _run([ffmpeg_bin(), "-i", path])
    except (FileNotFoundError, OSError):
        return {"duration": 0.0, "has_audio": False}
    text = (r2.stderr or "") + (r2.stdout or "")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", text)
    if m:
        duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    has_audio = "Audio:" in text
    return {"duration": duration, "has_audio": has_audio}


def list_videos(folder):
    from config import VIDEO_EXTS
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(VIDEO_EXTS):
            out.append(os.path.join(folder, name))
    return out


def _fontfile():
    """drawtext ke liye font — Windows pehle, phir Linux fallback."""
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def _escape_drawtext(text):
    # ffmpeg drawtext escaping: : ' \ % aur newline
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def build_bottom_loop(bottom_files, target_duration, tmpdir):
    """Bottom clips ko repeat karke ek file banao jo target_duration
    jitni lambi ho (ya us se thodi lambi — aage -t se kaat li jayegi)."""
    if not bottom_files:
        raise ValueError("Bottom folder mein koi video nahi hai.")
    total = 0.0
    seq = []
    infos = {f: probe(f) for f in bottom_files}
    # kam se kam ek dafa har file, phir repeat jab tak duration poori na ho
    guard = 0
    while total < target_duration and guard < 200:
        for f in bottom_files:
            seq.append(f)
            total += infos[f]["duration"] or 5.0
            if total >= target_duration:
                break
        guard += 1
    list_path = os.path.join(tmpdir, "bottom_list.txt")
    with open(list_path, "w", encoding="utf-8") as fh:
        for f in seq:
            # absolute path zaroori hai — list file tmpdir mein hoti hai,
            # relative path wahan se resolve hota hai
            af = os.path.abspath(f)
            fh.write("file '{}'\n".format(af.replace("'", "'\\''")))
    out_path = os.path.join(tmpdir, "bottom_loop.mp4")
    cmd = [
        ffmpeg_bin(), "-y", "-f", "concat", "-safe", "0",
        "-i", list_path, "-t", str(target_duration + 1),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out_path,
    ]
    r = _run(cmd)
    if r.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError("Bottom loop banane mein error:\n" + (r.stderr or "")[-1500:])
    return out_path


def render_pair(top_path, bottom_loop_path, out_path, opts):
    """Ek top + ek (pehle se loop ki hui) bottom video ko split karo.

    opts: width, height, split_ratio (0.2-0.8, top ka hissa),
          top_speed, bottom_speed, audio_mode ('top'|'bottom'|'both'),
          divider (bool), divider_color, divider_px,
          logo (path|None), logo_pos ('top-right'|'top-left'|'bottom-right'|'bottom-left'),
          logo_width, caption (str), caption_size, caption_color,
          sticker (path|None), sticker_pos, sticker_width
    """
    W, H = opts["width"], opts["height"]
    ratio = max(0.2, min(0.8, float(opts.get("split_ratio", 0.5))))
    top_h = int(H * ratio)
    bot_h = H - top_h
    top_speed = float(opts.get("top_speed", 1.0))
    bot_speed = float(opts.get("bottom_speed", 1.0))

    top_info = probe(top_path)
    top_dur = (top_info["duration"] or 0) / top_speed
    if top_dur <= 0:
        top_dur = 5.0

    inputs = ["-i", top_path, "-i", bottom_loop_path]
    extra_inputs = []
    logo_idx = sticker_idx = None
    if opts.get("logo"):
        logo_idx = len(inputs) // 2 + len(extra_inputs)
        extra_inputs += ["-i", opts["logo"]]
    if opts.get("sticker"):
        sticker_idx = len(inputs) // 2 + len(extra_inputs)
        extra_inputs += ["-i", opts["sticker"]]
    inputs += extra_inputs

    def vchain(idx, w, h, speed):
        # scale+crop (bhar ke kaato), speed, 30fps
        return (
            f"[{idx}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},setpts=PTS/{speed},fps=30,format=yuv420p[v{idx}]"
        )

    filters = [vchain(0, W, top_h, top_speed), vchain(1, W, bot_h, bot_speed),
               f"[v0][v1]vstack=inputs=2[stacked]"]
    last = "stacked"

    # Divider line — dono videos ke beech
    if opts.get("divider", True):
        px = int(opts.get("divider_px", 4))
        color = opts.get("divider_color", "white")
        filters.append(
            f"[{last}]drawbox=y={top_h - px // 2}:w={W}:h={px}:color={color}:t=fill[div]"
        )
        last = "div"

    # Caption — neeche wale hisse ke neeche, centre mein
    caption = (opts.get("caption") or "").strip()
    font = _fontfile()
    if caption and font:
        size = int(opts.get("caption_size", 48))
        color = opts.get("caption_color", "white")
        # box ke sath taake har background par parha jaye
        filters.append(
            f"[{last}]drawtext=fontfile='{font}':text='{_escape_drawtext(caption)}':"
            f"fontsize={size}:fontcolor={color}:x=(w-text_w)/2:y=h-{size + 30}:"
            f"box=1:boxcolor=black@0.6:boxborderw=18[cap]"
        )
        last = "cap"

    # Logo overlay
    if logo_idx is not None:
        lw = int(opts.get("logo_width", 140))
        pos = opts.get("logo_pos", "top-right")
        xy = {
            "top-right": f"x=W-{lw}-20:y=20",
            "top-left": "x=20:y=20",
            "bottom-right": f"x=W-{lw}-20:y=H-{lw}-20",
            "bottom-left": f"x=20:y=H-{lw}-20",
        }[pos]
        filters.append(f"[{logo_idx}:v]scale={lw}:-1[logo]")
        filters.append(f"[{last}][logo]overlay={xy}[logoed]")
        last = "logoed"

    # Sticker overlay (PNG image)
    if sticker_idx is not None:
        sw = int(opts.get("sticker_width", 160))
        pos = opts.get("sticker_pos", "bottom-right")
        xy = {
            "top-right": f"x=W-{sw}-20:y={top_h + 20}",
            "top-left": f"x=20:y={top_h + 20}",
            "bottom-right": f"x=W-{sw}-20:y=H-{sw}-20",
            "bottom-left": f"x=20:y=H-{sw}-20",
            "center": f"x=(W-{sw})/2:y=(H-{sw})/2",
        }[pos]
        filters.append(f"[{sticker_idx}:v]scale={sw}:-1[stk]")
        filters.append(f"[{last}][stk]overlay={xy}[stked]")
        last = "stked"

    # --- Audio ---
    mode = opts.get("audio_mode", "both")
    top_has = top_info["has_audio"]
    bot_info = probe(bottom_loop_path)
    bot_has = bot_info["has_audio"]

    def achain(idx, speed, has_audio):
        if has_audio:
            return f"[{idx}:a]atempo={speed},atrim=0:{top_dur:.3f},asetpts=PTS-STARTPTS[a{idx}]"
        return f"anullsrc=r=44100:cl=stereo,atrim=0:{top_dur:.3f},asetpts=PTS-STARTPTS[a{idx}]"

    # Sirf woh audio chain banao jo use hogi — warna ffmpeg kehta hai
    # "unconnected output" aur render fail ho jata hai.
    if mode == "top":
        filters.append(achain(0, top_speed, top_has))
        audio_map = ["-map", "[a0]"]
    elif mode == "bottom":
        filters.append(achain(1, bot_speed, bot_has))
        audio_map = ["-map", "[a1]"]
    else:
        filters.append(achain(0, top_speed, top_has))
        filters.append(achain(1, bot_speed, bot_has))
        filters.append("[a0][a1]amix=inputs=2:duration=first:dropout_transition=0[aout]")
        audio_map = ["-map", "[aout]"]

    cmd = [
        ffmpeg_bin(), "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", f"[{last}]", *audio_map,
        "-t", f"{top_dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", out_path,
    ]
    r = _run(cmd)
    if r.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError("Video banane mein error:\n" + (r.stderr or "")[-2000:])
    return out_path


def render_batch(top_files, bottom_files, out_folder, opts, progress=None):
    """Har top video ke liye ek split video banao. Bottom loop har
    top video ki duration ke hisab se dobara banta hai.
    Returns list of output paths."""
    os.makedirs(out_folder, exist_ok=True)
    outputs = []
    with tempfile.TemporaryDirectory(prefix="splitstudio_") as tmpdir:
        for i, top in enumerate(top_files):
            if progress:
                progress(i, len(top_files), os.path.basename(top))
            top_info = probe(top)
            top_dur = (top_info["duration"] or 5.0) / float(opts.get("top_speed", 1.0))
            bottom_loop = build_bottom_loop(bottom_files, top_dur, tmpdir)
            name = os.path.splitext(os.path.basename(top))[0]
            out_path = os.path.join(out_folder, f"{name}_split.mp4")
            render_pair(top, bottom_loop, out_path, opts)
            outputs.append(out_path)
            # loop file dobara use na ho — agli top video ke liye naya bane
            try:
                os.remove(bottom_loop)
            except OSError:
                pass
    if progress:
        progress(len(top_files), len(top_files), "Mukammal!")
    return outputs
