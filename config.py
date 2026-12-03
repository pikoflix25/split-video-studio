"""Split Video Studio — config: version, branding, update source."""
__version__ = "1.1.1"

APP_NAME = "Split Video Studio"
APP_TAGLINE = "Top + Bottom Video Maker  •  by Hamid Raza"

# GitHub repo that owns updates. Hamid: GitHub par is naam se EMPTY
# public repo banao (pikoflix25/split-video-studio), phir is code ko
# push karo. Uske baad har nayi Release (tag v1.0.1, v1.1.0 ...)
# tamam users ko app ke andar update notification de degi.
GITHUB_USER = "pikoflix25"
GITHUB_REPO = "split-video-studio"
GITHUB_API_LATEST = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/releases/latest"
GITHUB_REPO_URL = f"https://github.com/{GITHUB_USER}/{GITHUB_REPO}"

# Contact — har user ko app ke andar nazar aayega (footer + About).
CONTACT_NAME = "Hamid Raza"
CONTACT_PHONE = "03213420224"
CONTACT_EMAIL = "hamid786raz@gmail.com"
CONTACT_LINE = f"{CONTACT_NAME}  •  {CONTACT_PHONE}  •  {CONTACT_EMAIL}"

# Branding (Skills with Hamid — black / gold)
COLOR_BG = "#0E0E0E"
COLOR_PANEL = "#181818"
COLOR_CARD = "#1F1F1F"
COLOR_GOLD = "#D4AF37"
COLOR_GOLD_DARK = "#A8861B"
COLOR_TEXT = "#F2F2F2"
COLOR_MUTED = "#9A9A9A"
COLOR_GREEN = "#2ECC71"
COLOR_RED = "#E74C3C"

VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")

# Output sizes
ORIENTATIONS = {
    "Portrait 9:16  (Reels / TikTok / Shorts)  1080x1920": (1080, 1920),
    "Landscape 16:9  (YouTube)  1920x1080": (1920, 1080),
    "Square 1:1  (Feed)  1080x1080": (1080, 1080),
}
