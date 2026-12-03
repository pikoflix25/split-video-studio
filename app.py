"""Split Video Studio — PC app (Windows).

Top video + Bottom video = ek split-screen video.
- Top folder: dikhane wali (main) videos
- Bottom folder: neeche chalne wali videos — repeat ho kar top ki
  duration poori karti hain
- Beech wali line ko mouse se khench kar top/bottom ka size badlo
- Logo, sticker, caption, audio (top/bottom/dono), speed, orientation

Chalane ke liye: Run_SplitStudio.bat par double-click karo.
Sirf Python + ffmpeg chahiye (installer bat khud check karta hai).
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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{config.APP_NAME}  v{VERSION}  —  {config.CONTACT_NAME}")
        self.geometry("1080x760")
        self.configure(bg=config.COLOR_BG)
        self.minsize(980, 700)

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

        self._build_style()
        self._build_ui()
        self._check_ffmpeg()
        # Khulte hi update check (background — app rukti nahi)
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
                        foreground=config.COLOR_TEXT, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=config.COLOR_PANEL,
                        foreground=config.COLOR_TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=config.COLOR_BG,
                        foreground=config.COLOR_MUTED, font=("Segoe UI", 9))
        style.configure("Heading.TLabel", background=config.COLOR_PANEL,
                        foreground=config.COLOR_GOLD, font=("Segoe UI", 11, "bold"))
        style.configure("Gold.TButton", background=config.COLOR_GOLD,
                        foreground="#111111", font=("Segoe UI", 11, "bold"),
                        borderwidth=0, padding=10)
        style.map("Gold.TButton", background=[("active", config.COLOR_GOLD_DARK)])
        style.configure("TButton", font=("Segoe UI", 10), padding=6)
        style.configure("TEntry", fieldbackground="#262626",
                        foreground=config.COLOR_TEXT)
        style.configure("Horizontal.TScale", background=config.COLOR_PANEL)
        style.configure("TRadiobutton", background=config.COLOR_PANEL,
                        foreground=config.COLOR_TEXT, font=("Segoe UI", 10))
        style.configure("TCheckbutton", background=config.COLOR_PANEL,
                        foreground=config.COLOR_TEXT, font=("Segoe UI", 10))

    # ---------- UI ----------
    def _build_ui(self):
        # Top bar
        topbar = tk.Frame(self, bg="#111111", height=58)
        topbar.pack(fill="x")
        tk.Label(topbar, text="⬢  SPLIT VIDEO STUDIO",
                 bg="#111111", fg=config.COLOR_GOLD,
                 font=("Segoe UI", 16, "bold")).pack(side="left", padx=16, pady=10)
        tk.Label(topbar, text="Top + Bottom Video Maker",
                 bg="#111111", fg=config.COLOR_MUTED,
                 font=("Segoe UI", 10)).pack(side="left", pady=14)
        self.update_banner = tk.Label(
            topbar, text="", bg="#111111", fg=config.COLOR_GOLD,
            font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.update_banner.pack(side="right", padx=12)
        tk.Button(topbar, text="🔄  Check Update", bg="#222222", fg="#EEEEEE",
                  relief="flat", font=("Segoe UI", 9),
                  command=self._manual_update_check).pack(side="right", padx=6, pady=14)
        tk.Button(topbar, text="ℹ️  About", bg="#222222", fg="#EEEEEE",
                  relief="flat", font=("Segoe UI", 9),
                  command=self._show_about).pack(side="right", padx=6, pady=14)

        main = tk.Frame(self, bg=config.COLOR_BG)
        main.pack(fill="both", expand=True, padx=12, pady=10)

        # ---- left: preview ----
        left = ttk.Frame(main, style="Card.TFrame")
        left.pack(side="left", fill="both", expand=False, padx=(0, 10))
        left.configure(width=400)
        ttk.Label(left, text="PREVIEW  —  line ko mouse se khencho",
                  style="Heading.TLabel").pack(anchor="w", padx=12, pady=(10, 4))
        self.canvas = tk.Canvas(left, width=360, height=540, bg="#000000",
                                highlightthickness=1,
                                highlightbackground=config.COLOR_GOLD)
        self.canvas.pack(padx=12, pady=6)
        self.canvas.bind("<Button-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.ratio_label = ttk.Label(left, text="Top 50%  •  Bottom 50%",
                                     style="Card.TLabel")
        self.ratio_label.pack(padx=12, pady=2)
        ttk.Label(left, text="Tip: pehle dono folders chuno — preview mein\n"
                             "pehli top aur pehli bottom video dikhegi.",
                  style="Card.TLabel", foreground=config.COLOR_MUTED,
                  font=("Segoe UI", 9)).pack(padx=12, pady=4)
        self._draw_preview()

        # ---- right: controls (scrollable) ----
        right_outer = ttk.Frame(main, style="Card.TFrame")
        right_outer.pack(side="left", fill="both", expand=True)
        canvas = tk.Canvas(right_outer, bg=config.COLOR_PANEL,
                           highlightthickness=0)
        scrollbar = ttk.Scrollbar(right_outer, orient="vertical",
                                  command=canvas.yview)
        self.controls = ttk.Frame(canvas, style="Card.TFrame")
        self.controls.bind("<Configure>",
                           lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.controls, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

        self._folder_row("1  •  TOP videos ka folder  (main videos)",
                         self.top_folder, self._pick_top)
        self._folder_row("2  •  BOTTOM videos ka folder  (repeat hongi)",
                         self.bottom_folder, self._pick_bottom)
        self._folder_row("3  •  OUTPUT folder  (tayyar videos yahan ayengi)",
                         self.out_folder, self._pick_out)
        self.count_label = ttk.Label(self.controls,
                                     text="Top: 0 videos  •  Bottom: 0 videos",
                                     style="Card.TLabel",
                                     foreground=config.COLOR_GOLD)
        self.count_label.pack(anchor="w", padx=12, pady=2)

        self._section("FORMAT")
        ttk.Label(self.controls, text="Orientation:", style="Card.TLabel").pack(anchor="w", padx=12)
        ttk.Combobox(self.controls, textvariable=self.orientation,
                     values=list(config.ORIENTATIONS), width=58,
                     state="readonly").pack(anchor="w", padx=12, pady=2)

        ttk.Label(self.controls, text="Audio — kis ki awaz chale?",
                  style="Card.TLabel").pack(anchor="w", padx=12, pady=(8, 0))
        for val, txt in [("top", "Sirf TOP video ki awaz"),
                         ("bottom", "Sirf BOTTOM video ki awaz"),
                         ("both", "DONO ki awaz (mix)")]:
            ttk.Radiobutton(self.controls, text=txt, variable=self.audio_mode,
                            value=val).pack(anchor="w", padx=24)

        self._section("SPEED")
        self._speed_row("Top video speed:", self.top_speed)
        self._speed_row("Bottom video speed:", self.bottom_speed)

        self._section("DIVIDER LINE  (beech wali lakeer)")
        row = ttk.Frame(self.controls, style="Card.TFrame")
        row.pack(fill="x", padx=12, pady=2)
        ttk.Checkbutton(row, text="Line dikhao", variable=self.divider_on).pack(side="left")
        ttk.Label(row, text="Rang:", style="Card.TLabel").pack(side="left", padx=(16, 4))
        ttk.Combobox(row, textvariable=self.divider_color,
                     values=["white", "black", "gold", "red", "yellow"],
                     width=10, state="readonly").pack(side="left")

        self._section("LOGO  (apna logo lagao)")
        self._file_row("Logo image (PNG):", self.logo_path, self._pick_logo)
        self._combo_row("Logo position:", self.logo_pos,
                        ["top-right", "top-left", "bottom-right", "bottom-left"])
        self._slider_row("Logo size:", self.logo_width, 60, 300)

        self._section("CAPTION  (video par likhai)")
        ttk.Entry(self.controls, textvariable=self.caption_text, width=60).pack(
            anchor="w", padx=12, pady=2)
        ttk.Label(self.controls, text="Misal: Follow karo!  •  khaali chhoro to caption nahi lagega",
                  style="Card.TLabel", foreground=config.COLOR_MUTED,
                  font=("Segoe UI", 9)).pack(anchor="w", padx=12)
        self._slider_row("Caption size:", self.caption_size, 24, 96)

        self._section("STICKER")
        self._file_row("Sticker image (PNG):", self.sticker_path, self._pick_sticker)
        self._combo_row("Sticker position:", self.sticker_pos,
                        ["top-right", "top-left", "bottom-right", "bottom-left", "center"])
        self._slider_row("Sticker size:", self.sticker_width, 60, 400)

        # Render button + log
        self.render_btn = ttk.Button(self.controls, text="▶   SAB VIDEOS BANAO",
                                     style="Gold.TButton",
                                     command=self._start_render)
        self.render_btn.pack(fill="x", padx=12, pady=14)
        self.progress = ttk.Progressbar(self.controls, mode="determinate")
        self.progress.pack(fill="x", padx=12, pady=2)
        self.status = ttk.Label(self.controls, text="Tayyar ho.",
                                style="Card.TLabel")
        self.status.pack(anchor="w", padx=12, pady=2)
        self.log = tk.Text(self.controls, height=7, bg="#111111",
                           fg="#CCCCCC", font=("Consolas", 9), wrap="word")
        self.log.pack(fill="x", padx=12, pady=(4, 12))

        # Footer — contact (har user ko nazar aaye)
        footer = tk.Frame(self, bg="#111111", height=34)
        footer.pack(fill="x")
        tk.Label(footer, text=f"  {config.CONTACT_LINE}   •   Split Video Studio v{VERSION}",
                 bg="#111111", fg=config.COLOR_GOLD,
                 font=("Segoe UI", 10, "bold")).pack(side="left", pady=8)

    def _section(self, text):
        ttk.Label(self.controls, text=text, style="Heading.TLabel").pack(
            anchor="w", padx=12, pady=(12, 2))
        ttk.Separator(self.controls).pack(fill="x", padx=12, pady=2)

    def _folder_row(self, label, var, cmd):
        ttk.Label(self.controls, text=label, style="Card.TLabel").pack(anchor="w", padx=12, pady=(8, 0))
        row = ttk.Frame(self.controls, style="Card.TFrame")
        row.pack(fill="x", padx=12, pady=2)
        ttk.Entry(row, textvariable=var, width=52).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Browse…", command=cmd).pack(side="left", padx=4)

    def _file_row(self, label, var, cmd):
        ttk.Label(self.controls, text=label, style="Card.TLabel").pack(anchor="w", padx=12, pady=(6, 0))
        row = ttk.Frame(self.controls, style="Card.TFrame")
        row.pack(fill="x", padx=12, pady=2)
        ttk.Entry(row, textvariable=var, width=52).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Browse…", command=cmd).pack(side="left", padx=4)

    def _combo_row(self, label, var, values):
        row = ttk.Frame(self.controls, style="Card.TFrame")
        row.pack(fill="x", padx=12, pady=2)
        ttk.Label(row, text=label, style="Card.TLabel").pack(side="left")
        ttk.Combobox(row, textvariable=var, values=values, width=16,
                     state="readonly").pack(side="left", padx=6)

    def _slider_row(self, label, var, lo, hi):
        row = ttk.Frame(self.controls, style="Card.TFrame")
        row.pack(fill="x", padx=12, pady=2)
        ttk.Label(row, text=label, style="Card.TLabel").pack(side="left")
        ttk.Scale(row, variable=var, from_=lo, to=hi, orient="horizontal",
                  length=180, style="Horizontal.TScale").pack(side="left", padx=6)
        ttk.Label(row, textvariable=var, style="Card.TLabel").pack(side="left")

    def _speed_row(self, label, var):
        row = ttk.Frame(self.controls, style="Card.TFrame")
        row.pack(fill="x", padx=12, pady=2)
        ttk.Label(row, text=label, style="Card.TLabel").pack(side="left")
        ttk.Scale(row, variable=var, from_=0.5, to=2.0, orient="horizontal",
                  length=180, style="Horizontal.TScale").pack(side="left", padx=6)
        ttk.Label(row, textvariable=var, style="Card.TLabel").pack(side="left")
        ttk.Label(row, text="x", style="Card.TLabel").pack(side="left")

    # ---------- preview ----------
    def _draw_preview(self):
        c = self.canvas
        c.delete("all")
        W, H = 360, 540
        split_y = int(H * self.split_ratio)
        # top / bottom areas
        c.create_rectangle(0, 0, W, split_y, fill="#2A2118", outline="")
        c.create_rectangle(0, split_y, W, H, fill="#16202E", outline="")
        if self._thumb_top is not None:
            c.create_image(0, 0, anchor="nw", image=self._thumb_top)
        if self._thumb_bot is not None:
            c.create_image(0, split_y, anchor="nw", image=self._thumb_bot)
        c.create_text(W // 2, split_y // 2, text="TOP VIDEO",
                      fill=config.COLOR_GOLD, font=("Segoe UI", 14, "bold"))
        c.create_text(W // 2, split_y + (H - split_y) // 2, text="BOTTOM VIDEO",
                      fill="#7FB3D5", font=("Segoe UI", 14, "bold"))
        # divider — moti sunehri line, khenchne ke liye
        c.create_rectangle(0, split_y - 4, W, split_y + 4,
                           fill=config.COLOR_GOLD, outline="", tags="divider")
        c.create_text(W // 2, split_y, text="↕  khencho", fill="#111111",
                      font=("Segoe UI", 8, "bold"))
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
        """Pehla frame nikaal kar thumbnail banao (preview ke liye)."""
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
        d = filedialog.askdirectory(title="Top videos ka folder chuno")
        if d:
            self.top_folder.set(d)
            self.top_files = engine.list_videos(d)
            self._update_counts()
            self._refresh_preview_thumbs()

    def _pick_bottom(self):
        d = filedialog.askdirectory(title="Bottom videos ka folder chuno")
        if d:
            self.bottom_folder.set(d)
            self.bottom_files = engine.list_videos(d)
            self._update_counts()
            self._refresh_preview_thumbs()

    def _pick_out(self):
        d = filedialog.askdirectory(title="Output folder chuno")
        if d:
            self.out_folder.set(d)

    def _pick_logo(self):
        f = filedialog.askopenfilename(title="Logo chuno (PNG behtar hai)",
                                       filetypes=[("Images", "*.png *.jpg *.jpeg")])
        if f:
            self.logo_path.set(f)

    def _pick_sticker(self):
        f = filedialog.askopenfilename(title="Sticker chuno (PNG)",
                                       filetypes=[("Images", "*.png *.jpg *.jpeg")])
        if f:
            self.sticker_path.set(f)

    def _update_counts(self):
        self.count_label.config(
            text=f"Top: {len(self.top_files)} videos  •  Bottom: {len(self.bottom_files)} videos"
                 + ("  •  Bottom repeat ho kar har top ki duration poori karegi"
                    if self.top_files and self.bottom_files else ""))

    # ---------- ffmpeg / render ----------
    def _check_ffmpeg(self):
        ok, msg = engine.check_ffmpeg()
        if ok:
            return
        # ffmpeg nahi mila — user se poocho, app khud download karke
        # andar rakh de (ek dafa). Koi manual install nahi.
        if messagebox.askyesno(
                "ffmpeg nahi mila",
                "Video banane ke liye ffmpeg chahiye jo is waqt nahi mila.\n\n"
                "Kya main abhi internet se ffmpeg download karke app ke\n"
                "andar rakh doon? (ek dafa, ~40 MB — uske baad kabhi\n"
                "dobara nahi mangega, kuch install nahi karna parega)"):
            self._log("ffmpeg download ho raha hai, thoda waqt lagega…")
            self.status.config(text="ffmpeg download ho raha hai…")
            threading.Thread(target=self._download_ffmpeg_worker, daemon=True).start()
        else:
            messagebox.showwarning("ffmpeg nahi mila", msg)
            self._log(msg)

    def _download_ffmpeg_worker(self):
        ok, msg = engine.ensure_ffmpeg(on_log=lambda m: self.after(0, self._log, m))
        self.after(0, self._ffmpeg_download_done, ok, msg)

    def _ffmpeg_download_done(self, ok, msg):
        if ok:
            self.status.config(text="ffmpeg tayyar hai.")
            self._log("ffmpeg tayyar hai — ab videos bana sakte ho.")
            messagebox.showinfo(
                "Ho gaya",
                "ffmpeg download ho kar app ke andar aa gaya.\nAb sab kuch chalega.")
        else:
            self.status.config(text="ffmpeg download nahi ho saka.")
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
            messagebox.showwarning("Folder chuno", "Pehle TOP videos ka folder chuno.")
            return
        if not self.bottom_files:
            messagebox.showwarning("Folder chuno", "BOTTOM videos ka folder chuno.")
            return
        self.rendering = True
        self.render_btn.config(text="⏳  Ban rahi hain…")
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
        self.render_btn.config(text="▶   SAB VIDEOS BANAO")
        if error:
            messagebox.showerror("Error", error)
            self._log("ERROR: " + error)
            self.status.config(text="Error — log dekho.")
        else:
            self.status.config(text=f"Mukammal! {len(outs)} videos — {self.out_folder.get()}")
            self._log(f"Mukammal! {len(outs)} videos tayyar hain.")
            messagebox.showinfo("Ho gaya!",
                                f"{len(outs)} split videos tayyar hain.\n\n"
                                f"Folder: {self.out_folder.get()}")

    # ---------- updates ----------
    def _startup_update_check(self):
        info = updater.check_for_update()
        if info.get("available"):
            self.after(0, self._show_update_banner, info)

    def _manual_update_check(self):
        self.update_banner.config(text="Check ho raha hai…")
        threading.Thread(target=self._manual_update_worker, daemon=True).start()

    def _manual_update_worker(self):
        info = updater.check_for_update()
        self.after(0, self._manual_update_result, info)

    def _manual_update_result(self, info):
        if info.get("available"):
            self._show_update_banner(info)
        elif info.get("error"):
            messagebox.showwarning("Update check",
                                   "Update check nahi ho saka (internet ya repo?).\n"
                                   f"{info['error']}")
            self.update_banner.config(text="")
        else:
            messagebox.showinfo("Update", f"App latest hai — v{VERSION}.")
            self.update_banner.config(text="✓ Latest")

    def _show_update_banner(self, info):
        latest = info["latest"]
        self.update_banner.config(
            text=f"⬆  Update available: {latest} — click karo",
            fg=config.COLOR_GOLD)
        self.update_banner.bind(
            "<Button-1>", lambda e: self._ask_update(info))
        messagebox.showinfo(
            "Update available",
            f"Naya version {latest} aa gaya hai (tumhara: v{VERSION}).\n\n"
            "OK dabao — update download ho kar app khud restart ho jayegi.")

    def _ask_update(self, info):
        if messagebox.askyesno("Update karo?",
                               f"Version {info['latest']} download karke install karoon?"):
            threading.Thread(target=self._apply_update, args=(info,), daemon=True).start()

    def _apply_update(self, info):
        try:
            # EXE version: release se naya EXE download karke replace karo.
            # Script version: source zip se update karo.
            if updater.is_frozen() and info.get("exe_url"):
                updater.download_and_apply_exe(
                    info["exe_url"], on_log=lambda m: self.after(0, self._log, m))
            elif updater.is_frozen():
                # EXE abhi ban raha hoga (Actions ~3-4 min) — release page dikhao
                self.after(0, messagebox.showinfo, "Update tayyar ho raha hai",
                           "Naya EXE abhi ban raha hai (GitHub Actions ~3-4 min).\n"
                           "Thodi der baad dobara Check Update dabao.")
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
            "Top + Bottom split videos banao — logo, sticker,\n"
            "caption, audio aur speed control ke sath.\n\n"
            f"Contact:\n{config.CONTACT_NAME}\n"
            f"Phone: {config.CONTACT_PHONE}\nEmail: {config.CONTACT_EMAIL}\n\n"
            f"Updates: {config.GITHUB_REPO_URL}")


if __name__ == "__main__":
    App().mainloop()
