# Split Video Studio — Top + Bottom Video Maker

**By Hamid Raza • 03213420224 • hamid786raz@gmail.com**

PC app (Windows) — 2 videos ko join karke ek split-screen video banao:
upar main video, neeche doosri video, beech mein line.

## Users ke liye — kuch install nahi karna

**ffmpeg app ke andar hai** — is zip mein `ffmpeg-bin/ffmpeg.exe` pehle se
mojood hai, app khud usay dhoond leti hai.

1. Zip ko extract karo (kahin bhi)
2. `Run_SplitStudio.bat` par double-click karo — app khul jayegi

Bas itna hi. Sirf **Python 3.11+** ek dafa chahiye hota hai (python.org se,
install karte waqt "Add to PATH" tick karo). ffmpeg ke liye kuch nahi karna —
na download, na PATH, na install.

> Agar ffmpeg kabhi missing ho (misal GitHub se sirf code download kiya ho),
> to app khulte hi khud poochti hai: "ffmpeg download kar doon?" — **Yes**
> karo, app khud download karke andar rakh deti hai. Uske baad kabhi nahi mangegi.

**EXE version (aur bhi easy):** GitHub Releases se **`SplitVideoStudio.exe`**
download karo aur double-click karo — us mein Python bhi andar hota hai,
kuch bhi install nahi karna parta. (Release publish hote hi GitHub Actions
khud EXE bana kar attach kar deta hai.)
https://github.com/pikoflix25/split-video-studio/releases

App khud GitHub se connected hai: naya version aate hi sunehri banner dikhega
— click karo to naya version download hokar app khud update + restart ho jayegi.

## Kya kya hai (v1.1.1)

- **Top folder + Bottom folder** — top ki har video ke liye ek split video banti hai
- **Bottom repeat** — top 60 sec, bottom clips 30+30 sec → bottom mein 2 clips jud kar 60 sec poori karti hain. Bottom folder mein 15 videos hon aur top mein 30, to bottom wali repeat hongi.
- **Mouse se size** — preview mein sunehri line ko khencho, top/bottom ka hissa badal jayega
- **Audio** — sirf Top ki awaz / sirf Bottom ki / dono mix
- **Speed** — top aur bottom ki alag-alag (0.5x – 2.0x)
- **Orientation** — Portrait 1080x1920 (Reels/TikTok), Landscape 1920x1080 (YouTube), Square 1080x1080
- **Logo** — PNG logo, 4 positions, size control
- **Caption** — video par likhai (neeche, kaale box ke sath)
- **Sticker** — PNG sticker, 5 positions, size control
- **Divider line** — beech wali lakeer, rang badlo ya band karo
- **Auto-update (GitHub)** — EXE khud check karta hai, click par naya EXE aa jata hai
- **Contact footer** — har screen par Hamid Raza ki details

## Use kaise karo

1. **Top folder** chuno — jo videos logon ko dikhani hain.
2. **Bottom folder** chuno — neeche chalne wali videos.
3. **Output folder** chuno — tayyar videos yahan ayengi.
4. Preview mein sunehri line khencho — top/bottom size set karo.
5. Orientation, Audio, Speed, Logo, Caption, Sticker set karo.
6. **▶ SAB VIDEOS BANAO** dabao — har top video ki ek `_split.mp4` banegi.

## Hamid ke liye — update kaise do (GitHub se)

Repo: **`pikoflix25/split-video-studio`** (public)

1. GitHub par **empty public repo** banao is naam se (pehli dafa).
2. Is project ka code us repo mein push karo.
3. Jab update dena ho:
   - `config.py` mein `__version__` badhao (misal `1.1.0` → `1.1.1`)
   - Commit + push karo
   - GitHub par **Releases → Draft a new release** → tag `v1.1.1` likho → **Publish** karo
4. Bas! GitHub Actions khud chalega (~3-4 min) aur `SplitVideoStudio.exe`
   usi release mein attach kar dega. Tamam users ki app khulte hi sunehri
   banner dikhayegi: **"Update available v1.1.1 — click karo"**. Click karte
   hi naya EXE download hokar app khud restart ho jayegi.

Repo ka naam badalna ho to `config.py` mein `GITHUB_USER` / `GITHUB_REPO` badlo.

### Apne PC par EXE banana ho to (optional)

`scripts\build_exe.bat` par double-click karo — Python + ffmpeg download karke
`dist\SplitVideoStudio.exe` bana dega. Recommended tareeqa phir bhi GitHub
Actions hai (release par auto-build).

### Developer mode (source se chalana)

Python 3.11+ + ffmpeg (PATH mein) chahiye, phir `Run_SplitStudio.bat`.
Source-zip update bhi supported hai (EXE na ho to updater source zip se update karta hai).

## Files

| File | Kaam |
|---|---|
| `app.py` | Poori GUI (preview, controls, render, update banner) |
| `engine.py` | ffmpeg pipeline — loop, split, audio, logo, caption, sticker; bundled ffmpeg dhoondta hai |
| `updater.py` | GitHub Releases check + EXE update / source update |
| `config.py` | Version, repo, contact, branding |
| `split-video-studio.spec` | PyInstaller spec — single EXE + ffmpeg bundle |
| `.github/workflows/build-windows-exe.yml` | Release par EXE auto-build + attach |
| `scripts/build_exe.bat` | Local Windows EXE build |
| `Run_SplitStudio.bat` | Source mode launcher (Python + ffmpeg chahiye) |

## Note

Ye tool sirf apni / licensed videos ke liye hai — doosron ki videos ko edit karke dobara upload karna unke copyright rules ke under aata hai.
