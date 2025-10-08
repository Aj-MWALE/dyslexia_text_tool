#working on the tool still 
# the sound feuature is curerently unfinished ( will work on it next )
# split the files into the main app and the tts feature ( so its easier to manage after tts is done ) 


import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from tkinter import font as tkfont
import re, threading, json, textwrap
from pathlib import Path
from typing import Dict, Tuple

# optional deps 
try:
    import pyttsx3  # type: ignore
    TTS_AVAILABLE = True
except Exception:
    pyttsx3 = None  # type: ignore
    TTS_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as pdf_canvas
    from reportlab.lib.colors import Color
    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False

# constants 
DEFAULT_WRAP, MIN_WRAP, MAX_WRAP = 70, 30, 120
DEFAULT_BIONIC_ENABLED, DEFAULT_BIONIC_INTENSITY = False, 40.0
DEFAULT_FONT_SIZE = 16
PREFERRED_FONTS = ["OpenDyslexic","OpenDyslexic3","OpenDyslexic Mono","Comic Sans MS","Arial","Verdana"]
EXTRA_FONTS = ["Helvetica","Times New Roman","Georgia"]
# colour themes (bg, fg)
#old themes ( added a colour spectrum for more variety and user choice )
THEMES: Dict[str, Tuple[str,str]] = {
    "Cream": ("#FFF8E1", "#1A1A1A"),
    "Ivory": ("#FFFFF0", "#1A1A1A"),
    "Pastel Yellow": ("#FFF3BF", "#1A1A1A"),
    "Pastel Green": ("#E8F5E9", "#1A1A1A"),
    "Light Grey": ("#F2F2F2", "#1A1A1A"),
    "Dark": ("#1E1E1E", "#E6E6E6"),
}
SETTINGS_PATH = Path.home() / ".dyslexia_tool_settings.json"
MIN_WORD_SPACING, MAX_WORD_SPACING = 0, 3
MIN_LINE_SPACING, MAX_LINE_SPACING = 0, 20
DEFAULT_WPM = 220
FOCUS_UNIT_WORD = "word"
FOCUS_UNIT_SENTENCE = "sentence"

def clamp(v, lo, hi): return max(lo, min(hi, v))

class Tooltip:
    def __init__(self, widget, text: str, delay_ms: int = 600):
        self.widget, self.text, self.delay_ms = widget, text, delay_ms
        self.tip = None; self.after_id=None
        widget.bind("<Enter>", self._schedule)
        widget.bind("<Leave>", self._hide)
        widget.bind("<ButtonPress>", self._hide)
    def _schedule(self, _=None):
        self.after_id = self.widget.after(self.delay_ms, self._show)
    def _show(self):
        if self.tip or not self.text: return
        x = self.widget.winfo_rootx() + 20; y = self.widget.winfo_rooty() + 20
        self.tip = tw = tk.Toplevel(self.widget); tw.wm_overrideredirect(True); tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self.text, justify="left", bg="#FFFFE0", relief="solid", bd=1, font=("TkDefaultFont",9)).pack(ipadx=6, ipy=3)
    def _hide(self, _=None):
        if self.after_id:
            try: self.widget.after_cancel(self.after_id)
            except Exception: pass
            self.after_id=None
        if self.tip: self.tip.destroy(); self.tip=None
# the code for the main application
class DyslexiaTextTool(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Dyslexia-Friendly Text Tool")
        self.geometry("1100x720"); self.minsize(800,520)
        self.pre_transform_text = ""

        # TTS ( this is unfinished - working on it next )
        '''self.tts_engine = None; self.tts_thread=None; self.tts_running=False
        if TTS_AVAILABLE:
            try: self.tts_engine = pyttsx3.init()
            except Exception: self.tts_engine=None
        self.protocol("WM_DELETE_WINDOW", self._on_close)'''

        # layout
        self.columnconfigure(1, weight=1); self.rowconfigure(0, weight=1)
        # remember to change the padding to make it look better later 
        self.controls = ttk.Frame(self, padding=10); self.controls.grid(row=0, column=0, sticky="nsw")
        self.controls.columnconfigure(0, weight=1)
        self.text_frame = ttk.Frame(self, padding=(0,10,10,10)); self.text_frame.grid(row=0, column=1, sticky="nsew")
        self.text_frame.rowconfigure(0, weight=1); self.text_frame.columnconfigure(0, weight=1)

        # File operations ( in progress)
        file_box = ttk.LabelFrame(self.controls, text="File"); file_box.grid(row=0, column=0, sticky="ew", pady=(0,10))
        ttk.Button(file_box, text="Open", command=self.open_file).grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        ttk.Button(file_box, text="Save", command=self.save_file).grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        ttk.Button(file_box, text="Reset", command=self.reset).grid(row=0, column=2, padx=5, pady=5, sticky="ew")
        ttk.Button(file_box, text="Export PDF", command=self.export_pdf).grid(row=0, column=3, padx=5, pady=5, sticky="ew")

        # Transform controls( still unfinished )
        transform_box = ttk.LabelFrame(self.controls, text="Transform"); transform_box.grid(row=1, column=0, sticky="ew", pady=(0,10))
        transform_box.columnconfigure(0, weight=1)
        ttk.Label(transform_box, text="Line length (characters):").grid(row=0, column=0, sticky="w", padx=5, pady=(6,0))
        self.wrap_var = tk.IntVar(value=DEFAULT_WRAP)
        self.wrap_slider = ttk.Scale(transform_box, from_=MIN_WRAP, to=MAX_WRAP, orient="horizontal", command=self._on_wrap_changed)
        self.wrap_slider.grid(row=1, column=0, sticky="ew", padx=5)
        self.wrap_label = ttk.Label(transform_box, text=f"{self.wrap_var.get()}"); self.wrap_label.grid(row=1, column=1, sticky="w", padx=5)

        self.bionic_var = tk.BooleanVar(value=DEFAULT_BIONIC_ENABLED)
        # add a button to enable/disable bionic reading ( currently working on ) 
        ttk.Checkbutton(transform_box, text="Enable Bionic Reading", variable=self.bionic_var).grid(row=2, column=0, sticky="w", padx=5, pady=(8,0))
        ttk.Label(transform_box, text="Bionic intensity (% of word):").grid(row=3, column=0, sticky="w", padx=5, pady=(6,0))
        self.bionic_intensity = tk.DoubleVar(value=DEFAULT_BIONIC_INTENSITY)
        self.bionic_slider = ttk.Scale(transform_box, from_=20, to=60, orient="horizontal", command=self._on_bionic_changed)
        self.bionic_slider.grid(row=4, column=0, sticky="ew", padx=5)
        self.bionic_label = ttk.Label(transform_box, text=f"{int(self.bionic_intensity.get())}%"); self.bionic_label.grid(row=4, column=1, sticky="w", padx=5)
        self.bionic_slider.set(self.bionic_intensity.get())

        # Spacing
        spacing_box = ttk.LabelFrame(self.controls, text="Spacing"); spacing_box.grid(row=2, column=0, sticky="ew", pady=(0,10))
        ttk.Label(spacing_box, text="Word spacing (extra spaces):").grid(row=0, column=0, sticky="w", padx=5, pady=(6,0))
        self.word_spacing = tk.IntVar(value=0)
        self.word_spacing_slider = ttk.Scale(spacing_box, from_=MIN_WORD_SPACING, to=MAX_WORD_SPACING, orient="horizontal", command=self._on_word_spacing_changed)
        self.word_spacing_slider.grid(row=1, column=0, sticky="ew", padx=5)
        self.word_spacing_label = ttk.Label(spacing_box, text="0"); self.word_spacing_label.grid(row=1, column=1, sticky="w", padx=5)

        
        ttk.Label(spacing_box, text="Line spacing (+px):").grid(row=2, column=0, sticky="w", padx=5, pady=(6,0))
        self.line_spacing = tk.IntVar(value=0)
        self.line_spacing_slider = ttk.Scale(spacing_box, from_=MIN_LINE_SPACING, to=MAX_LINE_SPACING, orient="horizontal", command=self._on_line_spacing_changed)
        self.line_spacing_slider.grid(row=3, column=0, sticky="ew", padx=5)
        self.line_spacing_label = ttk.Label(spacing_box, text="0"); self.line_spacing_label.grid(row=3, column=1, sticky="w", padx=5)

        # Font & colours
        font_box = ttk.LabelFrame(self.controls, text="Font & Colours"); font_box.grid(row=3, column=0, sticky="ew", pady=(0,10))
        ttk.Label(font_box, text="Font family:").grid(row=0, column=0, sticky="w", padx=5, pady=(6,0))
        
        try: available = sorted(set(tkfont.families()))
        except Exception: available = []
        self.font_choices = [f for f in PREFERRED_FONTS if f in available] or PREFERRED_FONTS
        
        
        for extra in EXTRA_FONTS:
            if extra not in self.font_choices and (not available or extra in available):
                self.font_choices.append(extra)
        self.font_family = tk.StringVar(value=self.font_choices[0])
        self.font_dropdown = ttk.Combobox(font_box, textvariable=self.font_family, values=self.font_choices, state="readonly")
        self.font_dropdown.grid(row=1, column=0, sticky="ew", padx=5)
        self.font_dropdown.bind("<<ComboboxSelected>>", lambda e: (self.apply_settings(), self.save_settings()))

        ttk.Label(font_box, text="Font size:").grid(row=2, column=0, sticky="w", padx=5, pady=(6,0))
        self.font_size = tk.IntVar(value=DEFAULT_FONT_SIZE)
        self.font_size_spin = ttk.Spinbox(font_box, from_=12, to=72, textvariable=self.font_size, width=5, command=lambda: (self.apply_settings(), self.save_settings()))
        self.font_size_spin.grid(row=3, column=0, sticky="w", padx=5)

        ttk.Label(font_box, text="Theme:").grid(row=4, column=0, sticky="w", padx=5, pady=(6,0))
        self.themes = THEMES.copy()
        self.theme_name = tk.StringVar(value="Cream")
        self.theme_dropdown = ttk.Combobox(font_box, textvariable=self.theme_name, values=list(self.themes.keys()), state="readonly")
        self.theme_dropdown.grid(row=5, column=0, sticky="ew", padx=5)
        self.theme_dropdown.bind("<<ComboboxSelected>>", lambda e: (self.apply_settings(), self.save_settings()))

        colour_box = ttk.Frame(font_box); colour_box.grid(row=6, column=0, sticky="ew", padx=5, pady=(6,0))
        ttk.Button(colour_box, text="Pick Background", command=self.pick_bg_color).grid(row=0, column=0, padx=(0,5), sticky="ew")
        ttk.Button(colour_box, text="Pick Text", command=self.pick_fg_color).grid(row=0, column=1, sticky="ew")

        # Focus reading
        focus_box = ttk.LabelFrame(self.controls, text="Focus Reading"); focus_box.grid(row=4, column=0, sticky="ew", pady=(0,10))
        # this is in progress to make the tts feature work ( currently working on it ) )
        ttk.Label(focus_box, text="Unit:").grid(row=0, column=0, sticky="w", padx=5, pady=(6,0))
        self.focus_unit = tk.StringVar(value=FOCUS_UNIT_WORD)
        ttk.Radiobutton(focus_box, text="Word", variable=self.focus_unit, value=FOCUS_UNIT_WORD).grid(row=1, column=0, sticky="w", padx=5)
        ttk.Radiobutton(focus_box, text="Sentence", variable=self.focus_unit, value=FOCUS_UNIT_SENTENCE).grid(row=1, column=1, sticky="w", padx=5)
        ttk.Label(focus_box, text="WPM:").grid(row=2, column=0, sticky="w", padx=5)
        self.wpm = tk.IntVar(value=DEFAULT_WPM)
        self.wpm_spin = ttk.Spinbox(focus_box, from_=80, to=600, textvariable=self.wpm, width=6)
        self.wpm_spin.grid(row=2, column=1, sticky="w", padx=5)
        ttk.Button(focus_box, text="Start Focus Mode", command=self.start_focus_mode).grid(row=3, column=0, columnspan=2, sticky="ew", padx=5, pady=(6,0))

        # Text + scroll
        self.text = tk.Text(self.text_frame, wrap="word", undo=True)
        self.text.grid(row=0, column=0, sticky="nsew")
        self.text.config(width=self.wrap_var.get())
        # scroll bar added to see the whole pasted/imported text 
        yscroll = ttk.Scrollbar(self.text_frame, orient="vertical", command=self.text.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        self.text["yscrollcommand"] = yscroll.set

        # Now safe to set slider label/value (prevents early-callback crash)
        self.wrap_slider.set(self.wrap_var.get())
        self.wrap_label.config(text=str(self.wrap_var.get()))

        # Tags / status
        self.current_font = (self.font_family.get(), self.font_size.get())
        self.text.configure(font=self.current_font)
        self.text.tag_configure("bionic", font=(self.font_family.get(), self.font_size.get(), "bold"))
        self.text.tag_configure("linespace", spacing1=0, spacing2=0, spacing3=0)

        status_bar = ttk.Frame(self); status_bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        status_bar.columnconfigure(0, weight=1)
        self.status = ttk.Label(status_bar, text="Ready", anchor="w"); self.status.grid(row=0, column=0, sticky="ew", padx=(8,0))
        self.stats  = ttk.Label(status_bar, text="0 words | 0 chars | 0 lines", anchor="e"); self.stats.grid(row=0, column=1, sticky="e", padx=(0,8))

        # Shortcuts
        #i used lambda function to shortern the code after ( way quicker than defining a new function for each shortcut )
        self.bind_all("<Control-o>", lambda e: self.open_file())
        self.bind_all("<Control-s>", lambda e: self.save_file())
        self.bind_all("<Control-Return>", lambda e: self.transform())
        self.bind_all("<Control-Key-0>", lambda e: self.reset())
        self.bind_all("<Control-minus>", lambda e: self._bump_font(-1))
        self.bind_all("<Control-equal>", lambda e: self._bump_font(1))
        self.bind_all("<Control-underscore>", lambda e: self._bump_font(-1))
        self.bind_all("<Control-bracketright>", lambda e: self._bump_wrap(5))
        self.bind_all("<Control-bracketleft>",  lambda e: self._bump_wrap(-5))
        self.text.bind("<<Modified>>", self._on_text_modified)

        # Initial content
        self.apply_settings()
        # Might want to change the text to be more descriptive later on 
        starter = ("Paste or open text here. ")
        self.text.insert("1.0", starter)
        self.pre_transform_text = self.text.get("1.0", "end-1c")
        self._update_stats_from_text()

        # Load settings (last)
        self.load_settings(); self.apply_settings()
        self.text.config(width=self.wrap_var.get())
        self.wrap_label.config(text=str(self.wrap_var.get()))
        self.bionic_label.config(text=f"{int(self.bionic_intensity.get())}%")
        self.word_spacing_label.config(text=str(int(self.word_spacing.get())))
        self.line_spacing_label.config(text=str(int(self.line_spacing.get())))
        self._update_stats_from_text()

    # UI helpers 
    def _on_wrap_changed(self, *_):
        v = int(float(self.wrap_slider.get())); self.wrap_var.set(v)
        self.wrap_label.config(text=str(v))
        if hasattr(self, "text"): self.text.config(width=v)
        self.save_settings()
        # currently working on the bionic reading feature
    def _on_bionic_changed(self, *_):
        v = int(float(self.bionic_slider.get())); self.bionic_intensity.set(v)
        self.bionic_label.config(text=f"{v}%"); self.save_settings()
        
    def _on_word_spacing_changed(self, *_):
        v = int(float(self.word_spacing_slider.get())); self.word_spacing.set(v)
        self.word_spacing_label.config(text=str(v)); self.save_settings()
        
    def _on_line_spacing_changed(self, *_):
        v = int(float(self.line_spacing_slider.get())); self.line_spacing.set(v)
        self.line_spacing_label.config(text=str(v))
        if hasattr(self, "text"):
            self.text.tag_configure("linespace", spacing1=v, spacing2=v, spacing3=v)
            self.text.tag_add("linespace","1.0","end")
        self.save_settings()
        
    def _bump_font(self, delta:int):
        self.font_size.set(clamp(self.font_size.get()+delta,12,72)); self.apply_settings(); self.save_settings()
        
    def _bump_wrap(self, delta:int):
        nw = clamp(self.wrap_var.get()+delta, MIN_WRAP, MAX_WRAP)
        self.wrap_var.set(nw); self.wrap_slider.set(nw); self.wrap_label.config(text=str(nw))
        if hasattr(self,"text"): self.text.config(width=nw); self.save_settings()

    def apply_settings(self):
        fam, size = self.font_family.get(), self.font_size.get()
        self.current_font = (fam, size)
        self.text.configure(font=self.current_font)
        self.text.tag_configure("bionic", font=(fam, size, "bold"))
        bg, fg = self.themes[self.theme_name.get()]
        self.text.configure(bg=bg, fg=fg, insertbackground=fg)
        self.text.tag_add("linespace","1.0","end")

    # settings
    # load/save
    def load_settings(self):
        try:
            if SETTINGS_PATH.exists():
                data = json.load(SETTINGS_PATH.open("r", encoding="utf-8"))
                self.font_family.set(data.get("font_family", self.font_family.get()))
                self.font_size.set(int(data.get("font_size", self.font_size.get())))
                theme = data.get("theme_name", self.theme_name.get())
                
                if theme in self.themes: self.theme_name.set(theme)
                self.wrap_var.set(int(data.get("wrap", self.wrap_var.get()))); self.wrap_slider.set(self.wrap_var.get())
                self.bionic_var.set(bool(data.get("bionic_enabled", self.bionic_var.get())))
                self.bionic_intensity.set(float(data.get("bionic_intensity", self.bionic_intensity.get()))); self.bionic_slider.set(self.bionic_intensity.get())
                self.word_spacing.set(int(data.get("word_spacing", self.word_spacing.get()))); self.word_spacing_slider.set(self.word_spacing.get())
                self.line_spacing.set(int(data.get("line_spacing", self.line_spacing.get()))); self.line_spacing_slider.set(self.line_spacing.get())
        except Exception: pass
        
    def save_settings(self):
        try:
            data = {
                "font_family": self.font_family.get(),
                "font_size": int(self.font_size.get()),
                "theme_name": self.theme_name.get(),
                "wrap": int(self.wrap_var.get()),
                "bionic_enabled": bool(self.bionic_var.get()),
                "bionic_intensity": float(self.bionic_intensity.get()),
                "word_spacing": int(self.word_spacing.get()),
                "line_spacing": int(self.line_spacing.get()),
            }
            SETTINGS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception: pass

    # colour pickers ( chose to use color instead of colour as it comes up as "unkown word")
    def pick_bg_color(self):
        c = colorchooser.askcolor(title="Pick Background Colour")
       # might add more set colours that are known to help dylexic users later(already constants at the top, but I chose the colour picker for now )
       # I did this because I wanted to give the user more choice
        if c and c[1]:
            bg = c[1]; fg = self.text.cget("fg")
            self.text.configure(bg=bg, fg=fg, insertbackground=fg); self.save_settings()
     # need to look into whether changing the actual text is helpful or not for dyslexic users (keep in for now until I find an answer)        
    def pick_fg_color(self):
        c = colorchooser.askcolor(title="Pick Text Colour")
        if c and c[1]:
            fg = c[1]; bg = self.text.cget("bg")
            self.text.configure(bg=bg, fg=fg, insertbackground=fg); self.save_settings()

    #  file options
    def open_file(self):
        path = filedialog.askopenfilename(title="Open text file", filetypes=[("Text files","*.txt"),("All files","*.*")])
        if not path: return
        # incase the file cant be opened ( permission error etc )
        try:
            with open(path,"r",encoding="utf-8") as f: content = f.read()
        except Exception as e:
            messagebox.showerror("Error", f"Could not open file:\n{e}"); return
        self.text.delete("1.0","end"); self.text.insert("1.0", content)
        self.pre_transform_text = content; self.status.config(text=f"Opened: {path}")
        self._update_stats_from_text()

    def save_file(self):
        path = filedialog.asksaveasfilename(title="Save file as", defaultextension=".txt", filetypes=[("Text files","*.txt"),("All files","*.*")])
        if not path: return
        try:
            content = self.text.get("1.0","end-1c")
            with open(path,"w",encoding="utf-8") as f: f.write(content)
            self.status.config(text=f"Saved: {path}")
        except Exception as e:
            # to stop the program crashing if the file cant be saved
            messagebox.showerror("Error", f"Could not save file:\n{e}")

    #  export the PDF 
    def export_pdf(self):
        path = filedialog.asksaveasfilename(title="Export PDF as", defaultextension=".pdf", filetypes=[("PDF","*.pdf")])
        if not path: return
        if not REPORTLAB_AVAILABLE:
            messagebox.showinfo("ReportLab required", "PDF export needs ReportLab.\n\nInstall:\n  pip install reportlab")
            return
        try:
            txt = self.text.get("1.0","end-1c")
            c = pdf_canvas.Canvas(path, pagesize=A4); width, height = A4
            def hex2rgbf(h): h=h.lstrip("#"); return (int(h[0:2],16)/255.0, int(h[2:4],16)/255.0, int(h[4:6],16)/255.0)
            bg, fg = self.text.cget("bg"), self.text.cget("fg")
            br,bg_,bb = hex2rgbf(bg); fr,fg_,fb = hex2rgbf(fg)
            c.setFillColor(Color(br,bg_,bb)); c.rect(0,0,width,height,fill=True,stroke=False)
            c.setFillColor(Color(fr,fg_,fb)); fs = int(self.font_size.get()); c.setFont("Helvetica", fs)
            left, right, top = 50, 50, 50; wrap_chars = clamp(self.wrap_var.get(), 30, 120)
            y = height - top; line_h = fs * (1.2 + (self.line_spacing.get()/20.0))
            for para in txt.splitlines():
                if not para.strip(): y -= line_h; continue
                for line in textwrap.wrap(para, width=wrap_chars):
                    if y < 40:
                        c.showPage()
                        c.setFillColor(Color(br,bg_,bb)); c.rect(0,0,width,height,fill=True,stroke=False)
                        c.setFillColor(Color(fr,fg_,fb)); c.setFont("Helvetica", fs)
                        y = height - top
                    c.drawString(left, y, line); y -= line_h
            c.save(); self.status.config(text=f"Exported PDF: {path}")
            # so the code does not crash 
        except Exception as e:
            messagebox.showerror("Export error", f"Could not export PDF:\n{e}")

    # transform 
    def transform(self):
        # still working on this ( bionic reading mainly ) 
        # problem is the module I am using is not working as intended
        self.pre_transform_text = self.text.get("1.0","end-1c")
        content = self.pre_transform_text; self.text.delete("1.0","end")
        extra = " " * int(self.word_spacing.get())
        if self.bionic_var.get():
            toks = re.findall(r"\w+|\s+|[^\w\s]+", content, flags=re.UNICODE)
            ratio = clamp(self.bionic_intensity.get()/100.0, 0.2, 0.8)
            for t in toks:
                if re.match(r"\w+", t):
                    k = max(1, int(len(t)*ratio))
                    self.text.insert("end", t[:k], ("bionic",)); self.text.insert("end", t[k:])
                else:
                    if t.isspace(): t = t.replace(" ", " " + extra)
                    self.text.insert("end", t)
        else:
            toks = re.findall(r"\s+|[^\s]+", content, flags=re.UNICODE)
            for t in toks:
                if t.isspace(): t = t.replace(" ", " " + extra)
                self.text.insert("end", t)
        self.apply_settings(); self.status.config(text="Transformed. (Ctrl+Enter to re-apply)")
        self._update_stats_from_text()
    # reset the text NOT the wole app so the text stays the same ( this is intended) 
    def reset(self):
        self.text.delete("1.0","end"); self.text.insert("1.0", self.pre_transform_text)
        self.wrap_var.set(DEFAULT_WRAP); self.wrap_slider.set(DEFAULT_WRAP); self.wrap_label.config(text=str(DEFAULT_WRAP))
        self.text.config(width=DEFAULT_WRAP)
        self.bionic_var.set(DEFAULT_BIONIC_ENABLED); self.bionic_intensity.set(DEFAULT_BIONIC_INTENSITY)
        self.bionic_slider.set(DEFAULT_BIONIC_INTENSITY); self.bionic_label.config(text=f"{int(DEFAULT_BIONIC_INTENSITY)}%")
        self.word_spacing.set(0); self.word_spacing_slider.set(0); self.word_spacing_label.config(text="0")
        self.line_spacing.set(0); self.line_spacing_slider.set(0); self.line_spacing_label.config(text="0")
        self.text.tag_configure("linespace", spacing1=0, spacing2=0, spacing3=0); self.text.tag_add("linespace","1.0","end")
        self.font_size.set(DEFAULT_FONT_SIZE); self.theme_name.set("Cream")
        self.apply_settings(); self.status.config(text="Reset to last baseline."); self._update_stats_from_text(); self.save_settings()

    # TTS 
    # FINISH THIS NEXT 
    # working on this for the next commit ( need to make the WPM sync with the speech rate) 
    def speak_text(self):
        if not (TTS_AVAILABLE and self.tts_engine):
            messagebox.showinfo("Text-to-Speech", "pyttsx3 not installed or failed to initialize."); return
        if self.tts_running:
            messagebox.showinfo("Speaking", "Already speaking. Press 'Stop Speaking' to stop."); return
        try:
            sel = self.text.get("sel.first","sel.last")
            to_read = sel if sel.strip() else self.text.get("1.0","end-1c")
        except tk.TclError:
            to_read = self.text.get("1.0","end-1c")
        if not to_read.strip(): return
        
        def worker():
            try:
                self.tts_running=True; self.tts_engine.stop(); self.tts_engine.say(to_read); self.tts_engine.runAndWait()
            except Exception: pass
            finally: self.tts_running=False
        self.tts_thread = threading.Thread(target=worker, daemon=True); self.tts_thread.start(); self.status.config(text="Speaking…")
        
    def stop_speaking(self):
        if self.tts_engine:
            try: self.tts_engine.stop()
            except Exception: pass
        self.tts_running=False; self.status.config(text="Stopped speaking.")

    # stats 
    def _on_text_modified(self, _=None):
        try: self.text.edit_modified(False)
        except Exception: pass
        self._update_stats_from_text()
        
    def _update_stats_from_text(self):
        txt = self.text.get("1.0","end-1c")
        words = re.findall(r"\w+", txt, flags=re.UNICODE)
        chars = len(txt); lines = int(self.text.index("end-1c").split(".")[0])
        self.stats.config(text=f"{len(words)} words | {chars} chars | {lines} lines")

    # focus reading (macOS-safe fake fullscreen) 
    # the only way of doing fullscreen without the app crashing on macOS ( REMEMBER :look into code crashing in a venv. on MacOS )

    def start_focus_mode(self):
        content = self.text.get("1.0","end-1c").strip()
        if not content: return
        unit = self.focus_unit.get(); wpm = clamp(int(self.wpm.get()), 80, 600)
        FocusWindow(self, content, unit=unit, wpm=wpm,
                    bg=self.text.cget("bg"), fg=self.text.cget("fg"),
                    font_family=self.font_family.get(), font_size=int(self.font_size.get()))

    # cleanup 
    def _on_close(self):
        try:
            self.stop_speaking()
            if self.tts_engine: self.tts_engine.stop()
        except Exception: pass
        self.save_settings(); self.destroy()

class FocusWindow(tk.Toplevel):
    """Full-screen-like focus view that avoids macOS AppKit fullscreen crashes."""
    def __init__(self, master: DyslexiaTextTool, text: str, unit: str, wpm: int,
                 bg: str, fg: str, font_family: str, font_size: int):
        super().__init__(master)
        self.configure(bg=bg)

        # Cover the main display WITHOUT native fullscreen (as currently this causes the app to crash)
        try:
            w = self.winfo_screenwidth(); h = self.winfo_screenheight()
            self.geometry(f"{w}x{h}+0+0")
        except Exception:
            pass
        try: self.attributes("-topmost", True)
        except Exception: pass

        # controls
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<space>", self._toggle_pause)

        top = tk.Frame(self, bg=bg); top.pack(side="top", fill="x")
        tk.Label(top, text=f"Focus Mode — {unit.capitalize()} at {wpm} WPM — space: pause/resume, esc: exit",
                 bg=bg, fg=fg, font=(font_family, max(12, font_size-2))).pack(pady=10)

        self.display = tk.Label(self, text="", bg=bg, fg=fg, font=(font_family, max(24, int(font_size*2.0))))
        self.display.pack(expand=True, fill="both")

        # tokens
        if unit == FOCUS_UNIT_SENTENCE:
            parts = re.split(r'(?<=[.!?])\s+', text)
            self.tokens = [p.strip() for p in parts if p.strip()]
        else:
            self.tokens = re.findall(r"\S+|\n", text)

        self.index = 0; self.paused = False; self.unit = unit; self.wpm = wpm; self.after_id=None
        self._schedule_next()

    def _toggle_pause(self, _=None):
        self.paused = not self.paused
        if not self.paused:
            self._schedule_next()
        else:
            if self.after_id:
                try: self.after_cancel(self.after_id)
                except Exception: pass
                self.after_id=None

    def _schedule_next(self):
        if self.paused: return
        if self.index >= len(self.tokens):
            self.display.config(text="— End —"); return
        token = self.tokens[self.index]; self.display.config(text=token); self.index += 1
        ms_per_word = int(60000 / max(1, self.wpm))
        delay = ms_per_word
        if self.unit == FOCUS_UNIT_SENTENCE:
            delay = ms_per_word * max(1, len(re.findall(r"\w+", token)))
        else:
            if re.search(r"[.,;:!?]$", token): delay = int(ms_per_word * 1.6)
        self.after_id = self.after(delay, self._schedule_next)
        
# so the app runs when the file is run directly ( i might split the code into multiple files later on )
if __name__ == "__main__":
    app = DyslexiaTextTool()
    app.mainloop()
