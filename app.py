"""Split Video Studio — PC app (Windows).

Top video + Bottom video = one split-screen video.
- Top folder: the main videos to show
- Bottom folder: videos that play underneath — they repeat to fill
  the top video's duration
- Drag the line in the middle with the mouse to resize top/bottom
- Logo, sticker, caption, audio (top/bottom/both), speed, orientation

To run it: double-click SplitVideoStudio.exe.
No Python needed, no ffmpeg needed — everything is inside the EXE.
"""
import os
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
import engine
import updater

VERSION = config.__version__

# ---- design tokens (professional dark + gold) ----
FONT_TITLE = ("Segoe UI", 17, "bold")
FONT_SUB = ("Segoe UI", 10)
FONT_SECTION = ("Segoe UI", 11, "bold")
FONT_LABEL = ("Segoe UI", 10)
FONT_HINT = ("Segoe UI", 9)
FONT_BTN = ("Segoe UI", 10, "bold")
FONT_BIGBTN = ("Segoe UI", 12, "bold")
BORDER = "#2C2C2C"
FIELD_BG = "#232323"
FIELD_BORDER = "#3A3A3A"
TOPBAR_BG = "#101010"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{config.APP_NAME}  v{VERSION}  —  {config.CONTACT_NAME}")
        self.geometry("1120x780")
        self.configure(bg=config.COLOR_BG)
        self.minsize(1020, 720)

        # ---- state ----
        self.top_folder = tk.StringVar()
        self.bottom_folder = tk.StringVar()
        self.out_folder = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "SplitStudio_Output"))
        self.logo_path = tk.StringVar()
        self.sticker_path = tk.StringVar()
        self.caption_text = tk.StringVar()
        self.split_ratio = 0.5
        self.orientation = tk.StringVar(value=list(config.ORIENTATIONS)[0])
        self.audio_mode = tk.StringVar(value="both")
        self.top_speed = tk.DoubleVar(value=1.0)
        self.bottom_speed = tk.DoubleVar(value=1.0)
        self.divider_on = tk.BooleanVar(value=True)
        self.divider_color = tk.StringVar(value="white")
        self.logo_pos = tk.StringVar(value="top-right")
        self.sticker_pos = tk.StringVar(value="bottom-right")
        self.caption_size = tk.IntVar(value=48)
        self.logo_width = tk.IntVar(value=140)
        self.sticker_width = tk.IntVar(value=160)
        self.top_files = []
        self.bottom_files = []
        self.rendering = False
        self._dragging = False
        self._thumb_top = None
        self._thumb_bot = None
        self._audio_seg = {}

        self._build_style()
        self._build_ui()
        self._check_ffmpeg()
        # Check for updates on startup (background — the app never waits)
        threading.Thread(target=self._startup_update_check, daemon=True).start()

    # ---------- styling ----------
    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=config.COLOR_BG)
        style.configure("Card.TFrame", background=config.COLOR_PANEL)
        style.configure("TLabel", background=config.COLOR_BG,
                        foreground=config.COLOR_TEXT, font=FONT_LABEL)
        style.configure("Card.TLabel", background=config.COLOR_PANEL,
                        foreground=config.COLOR_TEXT, font=FONT_LABEL)
        style.configure("Muted.TLabel", background=config.COLOR_BG,
                        foreground=config.COLOR_MUTED, font=FONT_HINT)
        style.configure("Heading.TLabel", background=config.COLOR_PANEL,
                        foreground=config.COLOR_GOLD, font=FONT_SECTION)
        style.configure("TButton", font=FONT_LABEL, padding=6)
        style.configure("Dark.Vertical.TScrollbar",
                        background="#2A2A2A", troughcolor="#181818",
                        bordercolor="#2A2A2A", lightcolor="#2A2A2A",
                        darkcolor="#2A2A2A", arrowcolor=config.COLOR_GOLD)
        style.configure("Gold.Horizontal.TScale",
                        background=config.COLOR_CARD,
                        troughcolor="#2E2E2E",
                        bordercolor="#2E2E2E",
                        lightcolor="#2E2E2E",
                        darkcolor="#2E2E2E",
                        sliderrelief="flat")
        style.configure("Gold.Horizontal.TProgressbar",
                        background=config.COLOR_GOLD,
                        troughcolor="#262626",
                        bordercolor="#262626",
                        lightcolor=config.COLOR_GOLD,
                        darkcolor=config.COLOR_GOLD,
                        thickness=8)

    # ---------- small builders ----------
    def _subtle_btn(self, parent, text, cmd):
        return tk.Button(parent, text=text, command=cmd,
                         bg="#222222", fg="#EEEEEE",
                         activebackground="#333333", activeforeground="#FFFFFF",
                         relief="flat", font=("Segoe UI", 9),
                         padx=10, pady=6, cursor="hand2")

    def _browse_btn(self, parent, cmd):
        return tk.Button(parent, text="Browse…", command=cmd,
                         bg="#262626", fg="#E8C766",
                         activebackground=config.COLOR_GOLD,
                         activeforeground="#111111",
                         relief="flat", font=FONT_BTN,
                         padx=12, pady=4, cursor="hand2")

    def _entry(self, parent, var):
        return tk.Entry(parent, textvariable=var,
                        bg=FIELD_BG, fg=config.COLOR_TEXT,
                        insertbackground=config.COLOR_GOLD,
                        relief="flat", font=FONT_LABEL,
                        highlightthickness=1,
                        highlightbackground=FIELD_BORDER,
                        highlightcolor=config.COLOR_GOLD)

    def _dropdown(self, parent, var, values, width=18):
        """Dark dropdown (tk.OptionMenu). ttk.Combobox renders its field
        white on some Windows setups, which hides the light text — so
        dropdowns use plain tk widgets with explicit dark colors."""
        om = tk.OptionMenu(parent, var, *values)
        om.config(bg=FIELD_BG, fg=config.COLOR_TEXT,
                  activebackground="#333333", activeforeground=config.COLOR_TEXT,
                  relief="flat", font=FONT_LABEL, highlightthickness=1,
                  highlightbackground=FIELD_BORDER,
                  highlightcolor=config.COLOR_GOLD, width=width)
        menu = om["menu"]
        menu.config(bg=FIELD_BG, fg=config.COLOR_TEXT,
                    activebackground=config.COLOR_GOLD,
                    activeforeground="#111111",
                    relief="flat", font=FONT_LABEL, borderwidth=0)
        return om

    def _card(self, parent):
        card = tk.Frame(parent, bg=config.COLOR_CARD,
                        highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", padx=12, pady=6)
        return card

    def _card_title(self, card, text):
        row = tk.Frame(card, bg=config.COLOR_CARD)
        row.pack(fill="x", padx=12, pady=(10, 6))
        tk.Frame(row, bg=config.COLOR_GOLD, width=4, height=17).pack(side="left", fill="y")
        tk.Label(row, text=text, bg=config.COLOR_CARD,
                 fg=config.COLOR_GOLD, font=FONT_SECTION).pack(side="left", padx=(8, 0))

    def _folder_row(self, card, num, label, var, cmd):
        row = tk.Frame(card, bg=config.COLOR_CARD)
        row.pack(fill="x", padx=12, pady=(4, 0))
        tk.Label(row, text=str(num), bg=config.COLOR_GOLD, fg="#111111",
                 font=FONT_BTN, width=2).pack(side="left")
        tk.Label(row, text=label, bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(side="left", padx=(8, 0))
        erow = tk.Frame(card, bg=config.COLOR_CARD)
        erow.pack(fill="x", padx=12, pady=(2, 6))
        self._entry(erow, var).pack(side="left", fill="x", expand=True)
        self._browse_btn(erow, cmd).pack(side="left", padx=(8, 0))

    def _file_row(self, card, label, var, cmd):
        tk.Label(card, text=label, bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(anchor="w", padx=12, pady=(4, 0))
        row = tk.Frame(card, bg=config.COLOR_CARD)
        row.pack(fill="x", padx=12, pady=(2, 6))
        self._entry(row, var).pack(side="left", fill="x", expand=True)
        self._browse_btn(row, cmd).pack(side="left", padx=(8, 0))

    def _combo_row(self, card, label, var, values, width=16):
        row = tk.Frame(card, bg=config.COLOR_CARD)
        row.pack(fill="x", padx=12, pady=4)
        tk.Label(row, text=label, bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(side="left")
        self._dropdown(row, var, values, width=width).pack(side="left", padx=8)

    def _slider_row(self, card, label, var, lo, hi, fmt):
        row = tk.Frame(card, bg=config.COLOR_CARD)
        row.pack(fill="x", padx=12, pady=4)
        tk.Label(row, text=label, bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(side="left")
        val_lbl = tk.Label(row, text=fmt(var.get()), bg=FIELD_BG,
                           fg=config.COLOR_GOLD, font=FONT_BTN, width=7)
        val_lbl.pack(side="right")

        def _upd(v, var=var, lbl=val_lbl, fmt=fmt):
            lbl.config(text=fmt(float(v)))

        ttk.Scale(row, variable=var, from_=lo, to=hi, orient="horizontal",
                  length=200, style="Gold.Horizontal.TScale",
                  command=_upd).pack(side="right", padx=8)

    def _set_audio(self, val):
        self.audio_mode.set(val)
        for v, b in self._audio_seg.items():
            if v == val:
                b.configure(bg=config.COLOR_GOLD, fg="#111111",
                            activebackground=config.COLOR_GOLD_DARK)
            else:
                b.configure(bg=FIELD_BG, fg=config.COLOR_TEXT,
                            activebackground="#333333")

    # ---------- UI ----------
    def _build_ui(self):
        # Top bar
        topbar = tk.Frame(self, bg=TOPBAR_BG, height=64)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)
        tk.Label(topbar, text="⬢", bg=TOPBAR_BG, fg=config.COLOR_GOLD,
                 font=("Segoe UI", 20, "bold")).pack(side="left", padx=(16, 4), pady=10)
        tk.Label(topbar, text="SPLIT VIDEO STUDIO",
                 bg=TOPBAR_BG, fg=config.COLOR_GOLD,
                 font=FONT_TITLE).pack(side="left", pady=12)
        tk.Label(topbar, text="Top + Bottom Video Maker",
                 bg=TOPBAR_BG, fg=config.COLOR_MUTED,
                 font=FONT_SUB).pack(side="left", padx=12, pady=16)
        self.update_banner = tk.Label(
            topbar, text="", bg=TOPBAR_BG, fg=config.COLOR_GOLD,
            font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.update_banner.pack(side="right", padx=10)
        self._subtle_btn(topbar, "🔄  Check Update",
                         self._manual_update_check).pack(side="right", padx=4, pady=16)
        self._subtle_btn(topbar, "ℹ️  About",
                         self._show_about).pack(side="right", padx=4, pady=16)
        tk.Label(topbar, text=f"v{VERSION}", bg="#222222", fg=config.COLOR_GOLD,
                 font=("Segoe UI", 9, "bold"), padx=8, pady=3).pack(side="right", padx=6, pady=18)
        # gold hairline under the top bar
        tk.Frame(self, bg=config.COLOR_GOLD, height=2).pack(fill="x")

        main = tk.Frame(self, bg=config.COLOR_BG)
        main.pack(fill="both", expand=True, padx=14, pady=12)

        # ---- left: preview ----
        left = tk.Frame(main, bg=config.COLOR_CARD,
                        highlightbackground=BORDER, highlightthickness=1, width=400)
        left.pack(side="left", fill="both", expand=False, padx=(0, 12))
        left.pack_propagate(False)
        head = tk.Frame(left, bg=config.COLOR_CARD)
        head.pack(fill="x", padx=12, pady=(12, 4))
        tk.Label(head, text="PREVIEW", bg=config.COLOR_CARD,
                 fg=config.COLOR_GOLD, font=FONT_SECTION).pack(side="left")
        tk.Label(head, text="drag the line with your mouse", bg=config.COLOR_CARD,
                 fg=config.COLOR_MUTED, font=FONT_HINT).pack(side="left", padx=8)
        self.canvas = tk.Canvas(left, width=360, height=540, bg="#000000",
                                highlightthickness=1,
                                highlightbackground=config.COLOR_GOLD)
        self.canvas.pack(padx=12, pady=6)
        self.canvas.bind("<Button-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.ratio_label = tk.Label(left, text="Top 50%  •  Bottom 50%",
                                    bg=FIELD_BG, fg=config.COLOR_GOLD,
                                    font=FONT_BTN, padx=12, pady=4)
        self.ratio_label.pack(pady=4)
        tk.Label(left, text="Tip: pick both folders first — the preview shows\n"
                            "the first top and first bottom video.",
                 bg=config.COLOR_CARD, fg=config.COLOR_MUTED,
                 font=FONT_HINT, justify="center").pack(padx=12, pady=4)
        self._draw_preview()

        # ---- right: controls (scrollable) ----
        right_outer = tk.Frame(main, bg=config.COLOR_PANEL,
                               highlightbackground=BORDER, highlightthickness=1)
        right_outer.pack(side="left", fill="both", expand=True)
        canvas = tk.Canvas(right_outer, bg=config.COLOR_PANEL,
                           highlightthickness=0)
        scrollbar = ttk.Scrollbar(right_outer, orient="vertical",
                                  command=canvas.yview,
                                  style="Dark.Vertical.TScrollbar")
        self.controls = tk.Frame(canvas, bg=config.COLOR_PANEL)
        self.controls.bind("<Configure>",
                           lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.controls, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

        # Folders
        card = self._card(self.controls)
        self._card_title(card, "FOLDERS")
        self._folder_row(card, 1, "TOP videos folder  (main videos)",
                         self.top_folder, self._pick_top)
        self._folder_row(card, 2, "BOTTOM videos folder  (will repeat)",
                         self.bottom_folder, self._pick_bottom)
        self._folder_row(card, 3, "OUTPUT folder  (finished videos go here)",
                         self.out_folder, self._pick_out)
        self.count_label = tk.Label(card, text="Top: 0 videos  •  Bottom: 0 videos",
                                    bg=config.COLOR_CARD, fg=config.COLOR_GOLD,
                                    font=FONT_LABEL)
        self.count_label.pack(anchor="w", padx=12, pady=(2, 10))

        # Format
        card = self._card(self.controls)
        self._card_title(card, "FORMAT")
        tk.Label(card, text="Orientation:", bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(anchor="w", padx=12, pady=(2, 0))
        self._dropdown(card, self.orientation,
                       list(config.ORIENTATIONS), width=58).pack(anchor="w", padx=12, pady=4)
        tk.Label(card, text="Audio — which sound plays?",
                 bg=config.COLOR_CARD, fg=config.COLOR_TEXT,
                 font=FONT_LABEL).pack(anchor="w", padx=12, pady=(8, 4))
        seg = tk.Frame(card, bg=FIELD_BG, highlightbackground=FIELD_BORDER,
                       highlightthickness=1)
        seg.pack(fill="x", padx=12, pady=(0, 10))
        for val, txt in [("top", "TOP sound"),
                         ("bottom", "BOTTOM sound"),
                         ("both", "BOTH (mix)")]:
            b = tk.Button(seg, text=txt, font=FONT_BTN, relief="flat",
                          padx=8, pady=8, cursor="hand2",
                          command=lambda v=val: self._set_audio(v))
            b.pack(side="left", fill="x", expand=True)
            self._audio_seg[val] = b
        self._set_audio(self.audio_mode.get())

        # Speed
        card = self._card(self.controls)
        self._card_title(card, "SPEED")
        self._slider_row(card, "Top video speed:", self.top_speed,
                         0.5, 2.0, lambda v: f"{v:.2f}×")
        self._slider_row(card, "Bottom video speed:", self.bottom_speed,
                         0.5, 2.0, lambda v: f"{v:.2f}×")
        tk.Label(card, text="0.5× slow  •  1.0× normal  •  2.0× fast",
                 bg=config.COLOR_CARD, fg=config.COLOR_MUTED,
                 font=FONT_HINT).pack(anchor="w", padx=12, pady=(0, 8))

        # Divider line
        card = self._card(self.controls)
        self._card_title(card, "DIVIDER LINE  (the middle line)")
        row = tk.Frame(card, bg=config.COLOR_CARD)
        row.pack(fill="x", padx=12, pady=(2, 10))
        tk.Checkbutton(row, text="Show line", variable=self.divider_on,
                       bg=config.COLOR_CARD, fg=config.COLOR_TEXT,
                       selectcolor=config.COLOR_GOLD,
                       activebackground=config.COLOR_CARD,
                       activeforeground=config.COLOR_TEXT,
                       font=FONT_LABEL, relief="flat").pack(side="left")
        tk.Label(row, text="Color:", bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(side="left", padx=(20, 4))
        self._dropdown(row, self.divider_color,
                       ["white", "black", "gold", "red", "yellow"],
                       width=10).pack(side="left")

        # Logo
        card = self._card(self.controls)
        self._card_title(card, "LOGO  (add your logo)")
        self._file_row(card, "Logo image (PNG works best):",
                       self.logo_path, self._pick_logo)
        self._combo_row(card, "Logo position:", self.logo_pos,
                        ["top-right", "top-left", "bottom-right", "bottom-left"])
        self._slider_row(card, "Logo size:", self.logo_width, 60, 300,
                         lambda v: f"{v:.0f}")

        # Caption
        card = self._card(self.controls)
        self._card_title(card, "CAPTION  (text on video)")
        tk.Label(card, text="Caption text:", bg=config.COLOR_CARD,
                 fg=config.COLOR_TEXT, font=FONT_LABEL).pack(anchor="w", padx=12, pady=(2, 0))
        self._entry(card, self.caption_text).pack(fill="x", padx=12, pady=4)
        tk.Label(card, text="Example: Follow me!  •  leave empty for no caption",
                 bg=config.COLOR_CARD, fg=config.COLOR_MUTED,
                 font=FONT_HINT).pack(anchor="w", padx=12)
        self._slider_row(card, "Caption size:", self.caption_size, 24, 96,
                         lambda v: f"{v:.0f}")

        # Sticker
        card = self._card(self.controls)
        self._card_title(card, "STICKER")
        self._file_row(card, "Sticker image (PNG):",
                       self.sticker_path, self._pick_sticker)
        self._combo_row(card, "Sticker position:", self.sticker_pos,
                        ["top-right", "top-left", "bottom-right", "bottom-left", "center"])
        self._slider_row(card, "Sticker size:", self.sticker_width, 60, 400,
                         lambda v: f"{v:.0f}")

        # Render button + log
        card = self._card(self.controls)
        self.render_btn = tk.Button(card, text="▶   CREATE ALL VIDEOS",
                                    command=self._start_render,
                                    bg=config.COLOR_GOLD, fg="#111111",
                                    activebackground=config.COLOR_GOLD_DARK,
                                    activeforeground="#111111",
                                    font=FONT_BIGBTN, relief="flat",
                                    padx=10, pady=12, cursor="hand2")
        self.render_btn.pack(fill="x", padx=12, pady=(12, 6))
        self.progress = ttk.Progressbar(card, mode="determinate",
                                        style="Gold.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=12, pady=2)
        self.status = tk.Label(card, text="Ready.",
                               bg=config.COLOR_CARD, fg=config.COLOR_TEXT,
                               font=FONT_LABEL)
        self.status.pack(anchor="w", padx=12, pady=2)
        self.log = tk.Text(card, height=7, bg="#111111",
                           fg="#CCCCCC", font=("Consolas", 9), wrap="word",
                           relief="flat", highlightthickness=1,
                           highlightbackground=BORDER)
        self.log.pack(fill="x", padx=12, pady=(4, 12))

        # Footer — contact (visible to every user)
        footer = tk.Frame(self, bg=TOPBAR_BG, height=36)
        footer.pack(fill="x")
        tk.Label(footer, text=f"  {config.CONTACT_LINE}",
                 bg=TOPBAR_BG, fg=config.COLOR_GOLD,
                 font=("Segoe UI", 10, "bold")).pack(side="left", pady=8)
        tk.Label(footer, text=f"Split Video Studio v{VERSION}  ",
                 bg=TOPBAR_BG, fg=config.COLOR_MUTED,
                 font=("Segoe UI", 9)).pack(side="right", pady=9)

    # ---------- preview ----------
    def _draw_preview(self):
        c = self.canvas
        c.delete("all")
        W, H = 360, 540
        split_y = int(H * self.split_ratio)
        # top / bottom areas
        c.create_rectangle(0, 0, W, split_y, fill="#241D12", outline="")
        c.create_rectangle(0, split_y, W, H, fill="#101C28", outline="")
        if self._thumb_top is not None:
            c.create_image(0, 0, anchor="nw", image=self._thumb_top)
        if self._thumb_bot is not None:
            c.create_image(0, split_y, anchor="nw", image=self._thumb_bot)
        c.create_text(W // 2, split_y // 2, text="▶  TOP VIDEO",
                      fill=config.COLOR_GOLD, font=("Segoe UI", 14, "bold"))
        c.create_text(W // 2, split_y + (H - split_y) // 2, text="▶  BOTTOM VIDEO",
                      fill="#7FB3D5", font=("Segoe UI", 14, "bold"))
        # divider — thick gold line + a handle in the middle (to drag)
        c.create_rectangle(0, split_y - 4, W, split_y + 4,
                           fill=config.COLOR_GOLD, outline="", tags="divider")
        hx0, hx1 = W // 2 - 48, W // 2 + 48
        hy0, hy1 = split_y - 13, split_y + 13
        c.create_rectangle(hx0, hy0, hx1, hy1, fill="#111111",
                           outline=config.COLOR_GOLD, width=2, tags="divider")
        c.create_text(W // 2, split_y, text="↕  drag",
                      fill=config.COLOR_GOLD, font=("Segoe UI", 9, "bold"))
        self.ratio_label.config(
            text=f"Top {int(self.split_ratio * 100)}%  •  Bottom {100 - int(self.split_ratio * 100)}%")

    def _on_canvas_press(self, event):
        split_y = int(540 * self.split_ratio)
        if abs(event.y - split_y) <= 14:
            self._dragging = True

    def _on_canvas_drag(self, event):
        if not self._dragging:
            return
        self.split_ratio = max(0.2, min(0.8, event.y / 540))
        self._draw_preview()

    def _on_canvas_release(self, event):
        self._dragging = False

    def _load_thumb(self, video_path, width, height):
        """Grab the first frame and make a thumbnail (for the preview)."""
        try:
            from PIL import Image, ImageTk
            tmp = os.path.join(tempfile.gettempdir(), "splitstudio_thumb.jpg")
            subprocess.run([engine.ffmpeg_bin(), "-y", "-i", video_path,
                            "-frames:v", "1", "-vf", f"scale={width}:{height}",
                            tmp], capture_output=True, timeout=20)
            if os.path.exists(tmp):
                img = Image.open(tmp)
                return ImageTk.PhotoImage(img)
        except Exception:
            pass
        return None

    def _refresh_preview_thumbs(self):
        if self.top_files:
            self._thumb_top = self._load_thumb(
                self.top_files[0], 360, int(540 * self.split_ratio))
        if self.bottom_files:
            self._thumb_bot = self._load_thumb(
                self.bottom_files[0], 360, int(540 * (1 - self.split_ratio)))
        self._draw_preview()

    # ---------- pickers ----------
    def _pick_top(self):
        d = filedialog.askdirectory(title="Choose the TOP videos folder")
        if d:
            self.top_folder.set(d)
            self.top_files = engine.list_videos(d)
            self._update_counts()
            self._refresh_preview_thumbs()

    def _pick_bottom(self):
        d = filedialog.askdirectory(title="Choose the BOTTOM videos folder")
        if d:
            self.bottom_folder.set(d)
            self.bottom_files = engine.list_videos(d)
            self._update_counts()
            self._refresh_preview_thumbs()

    def _pick_out(self):
        d = filedialog.askdirectory(title="Choose the output folder")
        if d:
            self.out_folder.set(d)

    def _pick_logo(self):
        f = filedialog.askopenfilename(title="Choose a logo (PNG works best)",
                                       filetypes=[("Images", "*.png *.jpg *.jpeg")])
        if f:
            self.logo_path.set(f)

    def _pick_sticker(self):
        f = filedialog.askopenfilename(title="Choose a sticker (PNG)",
                                       filetypes=[("Images", "*.png *.jpg *.jpeg")])
        if f:
            self.sticker_path.set(f)

    def _update_counts(self):
        self.count_label.config(
            text=f"Top: {len(self.top_files)} videos  •  Bottom: {len(self.bottom_files)} videos"
                 + ("  •  Bottom will repeat to fill each top video's length"
                    if self.top_files and self.bottom_files else ""))

    # ---------- ffmpeg / render ----------
    def _check_ffmpeg(self):
        ok, msg = engine.check_ffmpeg()
        if ok:
            return
        # ffmpeg not found — ask the user, the app downloads it and keeps
        # it inside itself (one time). No manual install.
        if messagebox.askyesno(
                "ffmpeg not found",
                "ffmpeg is needed to make videos, and it was not found.\n\n"
                "Download ffmpeg now and keep it inside the app?\n"
                "(One time, ~40 MB — after that it will never ask again,\n"
                "and nothing needs to be installed)"):
            self._log("Downloading ffmpeg, this will take a moment…")
            self.status.config(text="Downloading ffmpeg…")
            threading.Thread(target=self._download_ffmpeg_worker, daemon=True).start()
        else:
            messagebox.showwarning("ffmpeg not found", msg)
            self._log(msg)

    def _download_ffmpeg_worker(self):
        ok, msg = engine.ensure_ffmpeg(on_log=lambda m: self.after(0, self._log, m))
        self.after(0, self._ffmpeg_download_done, ok, msg)

    def _ffmpeg_download_done(self, ok, msg):
        if ok:
            self.status.config(text="ffmpeg is ready.")
            self._log("ffmpeg is ready — you can create videos now.")
            messagebox.showinfo(
                "Done",
                "ffmpeg has been downloaded into the app.\nEverything will work now.")
        else:
            self.status.config(text="ffmpeg download failed.")
            self._log("ffmpeg download failed: " + msg)
            messagebox.showerror("Download failed", msg)

    def _log(self, msg):
        self.log.insert("end", msg + "\n")
        self.log.see("end")

    def _opts(self):
        w, h = config.ORIENTATIONS[self.orientation.get()]
        return {
            "width": w, "height": h,
            "split_ratio": self.split_ratio,
            "top_speed": self.top_speed.get(),
            "bottom_speed": self.bottom_speed.get(),
            "audio_mode": self.audio_mode.get(),
            "divider": self.divider_on.get(),
            "divider_color": self.divider_color.get()
                               if self.divider_color.get() != "gold"
                               else "#D4AF37",
            "divider_px": 4,
            "logo": self.logo_path.get() or None,
            "logo_pos": self.logo_pos.get(),
            "logo_width": self.logo_width.get(),
            "caption": self.caption_text.get(),
            "caption_size": self.caption_size.get(),
            "caption_color": "white",
            "sticker": self.sticker_path.get() or None,
            "sticker_pos": self.sticker_pos.get(),
            "sticker_width": self.sticker_width.get(),
        }

    def _start_render(self):
        if self.rendering:
            return
        if not self.top_files:
            messagebox.showwarning("Choose a folder", "Choose the TOP videos folder first.")
            return
        if not self.bottom_files:
            messagebox.showwarning("Choose a folder", "Choose the BOTTOM videos folder.")
            return
        self.rendering = True
        self.render_btn.config(text="⏳  Creating videos…")
        self.progress["value"] = 0
        threading.Thread(target=self._render_worker, daemon=True).start()

    def _render_worker(self):
        try:
            def progress(i, total, name):
                self.after(0, self._on_progress, i, total, name)
            outs = engine.render_batch(
                self.top_files, self.bottom_files,
                self.out_folder.get(), self._opts(), progress=progress)
            self.after(0, self._on_done, outs, None)
        except Exception as exc:  # noqa: BLE001
            self.after(0, self._on_done, [], str(exc))

    def _on_progress(self, i, total, name):
        self.progress["maximum"] = max(total, 1)
        self.progress["value"] = i
        self.status.config(text=f"{i}/{total} — {name}")
        self._log(f"[{i}/{total}] {name}")

    def _on_done(self, outs, error):
        self.rendering = False
        self.render_btn.config(text="▶   CREATE ALL VIDEOS")
        if error:
            messagebox.showerror("Error", error)
            self._log("ERROR: " + error)
            self.status.config(text="Error — see the log.")
        else:
            self.status.config(text=f"Done! {len(outs)} videos — {self.out_folder.get()}")
            self._log(f"Done! {len(outs)} videos are ready.")
            messagebox.showinfo("Done!",
                                f"{len(outs)} split videos are ready.\n\n"
                                f"Folder: {self.out_folder.get()}")

    # ---------- updates ----------
    def _startup_update_check(self):
        info = updater.check_for_update()
        if info.get("available"):
            self.after(0, self._show_update_banner, info)

    def _manual_update_check(self):
        self.update_banner.config(text="Checking…")
        threading.Thread(target=self._manual_update_worker, daemon=True).start()

    def _manual_update_worker(self):
        info = updater.check_for_update()
        self.after(0, self._manual_update_result, info)

    def _manual_update_result(self, info):
        if info.get("available"):
            self._show_update_banner(info)
        elif info.get("error"):
            messagebox.showwarning("Update check",
                                   "Could not check for updates (internet or repo?).\n"
                                   f"{info['error']}")
            self.update_banner.config(text="")
        else:
            messagebox.showinfo("Update", f"You're on the latest version — v{VERSION}.")
            self.update_banner.config(text="✓ Latest")

    def _show_update_banner(self, info):
        latest = info["latest"]
        self.update_banner.config(
            text=f"⬆  Update available: {latest} — click here",
            fg=config.COLOR_GOLD)
        self.update_banner.bind(
            "<Button-1>", lambda e: self._ask_update(info))
        messagebox.showinfo(
            "Update available",
            f"A new version {latest} is available (yours: v{VERSION}).\n\n"
            "Press OK — the update will download and the app will restart itself.")

    def _ask_update(self, info):
        if messagebox.askyesno("Install update?",
                               f"Download and install version {info['latest']}?"):
            threading.Thread(target=self._apply_update, args=(info,), daemon=True).start()

    def _apply_update(self, info):
        try:
            # EXE version: download the new EXE from the release and replace.
            # Script version: update from the source zip.
            if updater.is_frozen() and info.get("exe_url"):
                updater.download_and_apply_exe(
                    info["exe_url"], on_log=lambda m: self.after(0, self._log, m))
            elif updater.is_frozen():
                # The EXE is probably still building (Actions takes ~3-4 min)
                self.after(0, messagebox.showinfo, "Update is being prepared",
                           "The new EXE is still building (GitHub Actions, ~3-4 min).\n"
                           "Press Check Update again in a bit.")
                return
            else:
                updater.download_and_apply(
                    info["url"], on_log=lambda m: self.after(0, self._log, m))
            self.after(0, self.destroy)
        except Exception as exc:  # noqa: BLE001
            self.after(0, messagebox.showerror, "Update failed", str(exc))

    def _show_about(self):
        messagebox.showinfo(
            "About — Split Video Studio",
            f"{config.APP_NAME}  v{VERSION}\n{config.APP_TAGLINE}\n\n"
            "Create Top + Bottom split videos — with logo, sticker,\n"
            "caption, audio and speed control.\n\n"
            f"Contact:\n{config.CONTACT_NAME}\n"
            f"Phone: {config.CONTACT_PHONE}\nEmail: {config.CONTACT_EMAIL}\n\n"
            f"Updates: {config.GITHUB_REPO_URL}")


if __name__ == "__main__":
    App().mainloop()
