"""Main VibePad 3.0.0 sleek rounded multi-tab GUI application."""

import base64
import ctypes
from dataclasses import dataclass, field
from datetime import datetime
import io
import json
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from typing import Dict, List, Optional
import webbrowser

from . import (
    APP_DESCRIPTION,
    APP_NAME,
    AUTHOR_EMAIL,
    AUTHOR_NAME,
    AUTHOR_TITLE,
    COPYRIGHT,
    GITHUB_URL,
    VERSION,
)
from .command_highlighter import compute_command_spans
from .language_detector import ALL_LANGUAGES, DetectionResult, compute_syntax_spans, detect_language
from .reminder_manager import ReminderManager, TextReminder
from .rich_clipboard import (
    HAS_PIL,
    get_clipboard_image_bytes,
    get_clipboard_rich_blocks,
    set_clipboard_rich,
)
from .rtf_handler import (
    DocumentBlock,
    ImageBlock,
    ParagraphBlock,
    TableBlock,
    TextRun,
    generate_rtf,
    parse_rtf,
)
from .spellchecker import SpellChecker
from .themes import DEFAULT_THEME, THEMES
from .ui_widgets import (
    EmbeddedTableWidget,
    LineNumberCanvas,
    RemindersManagerDialog,
    RoundedBadge,
    RoundedButton,
    RoundedCard,
    RoundedEntry,
    RoundedTabPill,
    ScheduleReminderDialog,
    SleekScrollbar,
    SleekTitleBar,
    ToastNotification,
    WindowResizeGrip,
    apply_native_window_rounding,
)

if HAS_PIL:
    from PIL import Image, ImageTk  # type: ignore

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "vibepad")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
CUSTOM_DICT_FILE = os.path.join(CONFIG_DIR, "custom_dict.txt")
REMINDERS_FILE = os.path.join(CONFIG_DIR, "reminders.json")


def _find_icon_path() -> Optional[str]:
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.abspath(os.path.join(here, "..", "assets", "vibepad.png")),
        "/usr/share/vibepad/assets/vibepad.png",
        "/usr/share/icons/hicolor/256x256/apps/vibepad.png",
    ]
    if getattr(sys, "_MEIPASS", None):
        candidates.insert(0, os.path.join(sys._MEIPASS, "assets", "vibepad.png"))  # type: ignore
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


@dataclass
class EditorTab:
    tab_id: int
    container: tk.Frame
    gutter: LineNumberCanvas
    text: tk.Text
    scroll: SleekScrollbar
    file_path: Optional[str] = None
    is_dirty: bool = False
    manual_language: Optional[str] = None
    detection: DetectionResult = field(
        default_factory=lambda: DetectionResult("Plain Text", "Plain Text", "Low", "New buffer")
    )
    images: List[tk.PhotoImage] = field(default_factory=list)
    image_payloads: Dict[str, bytes] = field(default_factory=dict)
    tables: List[EmbeddedTableWidget] = field(default_factory=list)
    misspelled_count: int = 0
    highlight_job: Optional[str] = None


class VibePadApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry("1080x710")
        self.minsize(740, 480)
        self._is_maximized = False
        self._restore_geom = "1080x710+80+60"

        settings = self.load_settings()
        saved_theme = settings.get("theme", DEFAULT_THEME)
        if saved_theme not in THEMES:
            saved_theme = DEFAULT_THEME

        self.theme_var = tk.StringVar(value=saved_theme)
        self.spellcheck_enabled = tk.BooleanVar(value=settings.get("spellcheck", True))
        self.command_hl_enabled = tk.BooleanVar(value=settings.get("command_hl", True))
        self.line_numbers_enabled = tk.BooleanVar(value=settings.get("line_numbers", True))
        self.toolbar_enabled = tk.BooleanVar(value=settings.get("toolbar", True))
        self.frameless_enabled = tk.BooleanVar(
            value=settings.get("frameless", sys.platform == "win32")
        )

        self.app_icon_large: Optional[tk.PhotoImage] = None
        self.app_icon_small: Optional[tk.PhotoImage] = None
        self._load_app_icons()

        self.spellchecker = SpellChecker(CUSTOM_DICT_FILE)
        self.reminder_manager = ReminderManager(REMINDERS_FILE, self._on_reminder_triggered)

        self.tabs: List[EditorTab] = []
        self.active_tab: Optional[EditorTab] = None
        self._next_tab_id = 1
        self.menus: List[tk.Menu] = []
        self.named_menus: Dict[str, tk.Menu] = {}
        self.toolbar_buttons: List[RoundedButton] = []

        self._build_menus()
        self._build_sleek_shell()

        self.new_tab()
        self._apply_window_chrome(initial=True)
        self.apply_theme(save=False)

        self.protocol("WM_DELETE_WINDOW", self.exit_app)
        self._poll_reminders()

    def _load_app_icons(self) -> None:
        icon_path = _find_icon_path()
        if not icon_path:
            return
        try:
            if HAS_PIL:
                pil_img = Image.open(icon_path)
                self.app_icon_large = ImageTk.PhotoImage(pil_img.resize((64, 64), Image.Resampling.LANCZOS))
                self.app_icon_small = ImageTk.PhotoImage(pil_img.resize((20, 20), Image.Resampling.LANCZOS))
                win_icon = ImageTk.PhotoImage(pil_img.resize((32, 32), Image.Resampling.LANCZOS))
                self.iconphoto(True, win_icon)
            else:
                raw_photo = tk.PhotoImage(file=icon_path)
                self.app_icon_large = raw_photo
                self.app_icon_small = raw_photo
                self.iconphoto(True, raw_photo)
        except Exception:
            pass

    def load_settings(self) -> dict:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return {}

    def save_settings(self) -> None:
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "theme": self.theme_var.get(),
                        "spellcheck": self.spellcheck_enabled.get(),
                        "command_hl": self.command_hl_enabled.get(),
                        "line_numbers": self.line_numbers_enabled.get(),
                        "toolbar": self.toolbar_enabled.get(),
                        "frameless": self.frameless_enabled.get(),
                    },
                    f,
                    indent=2,
                )
        except OSError:
            pass

    def _build_menus(self) -> None:
        self.menubar = tk.Menu(self, tearoff=0)

        file_menu = tk.Menu(self.menubar, tearoff=0)
        file_menu.add_command(label="New Tab", accelerator="Ctrl+N", command=self.new_tab)
        file_menu.add_command(label="Open...", accelerator="Ctrl+O", command=self.open_file)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save_file)
        file_menu.add_command(label="Save As...", accelerator="Ctrl+Shift+S", command=self.save_as)
        file_menu.add_separator()
        file_menu.add_command(label="Close Tab", accelerator="Ctrl+W", command=self.close_current_tab)
        file_menu.add_command(label="Exit", accelerator="Ctrl+Q", command=self.exit_app)

        edit_menu = tk.Menu(self.menubar, tearoff=0)
        edit_menu.add_command(label="Undo", accelerator="Ctrl+Z", command=self.undo_action)
        edit_menu.add_command(label="Redo", accelerator="Ctrl+Y", command=self.redo_action)
        edit_menu.add_separator()
        edit_menu.add_command(label="Cut", accelerator="Ctrl+X", command=self.cut_action)
        edit_menu.add_command(label="Copy (with RTF)", accelerator="Ctrl+C", command=self.copy_action)
        edit_menu.add_command(
            label="Paste (Text / Image / RTF Table)", accelerator="Ctrl+V", command=self.paste_action
        )
        edit_menu.add_separator()
        edit_menu.add_command(label="Find...", accelerator="Ctrl+F", command=lambda: self.show_find_bar(False))
        edit_menu.add_command(label="Replace...", accelerator="Ctrl+H", command=lambda: self.show_find_bar(True))
        edit_menu.add_command(label="Select All", accelerator="Ctrl+A", command=self.select_all)

        insert_menu = tk.Menu(self.menubar, tearoff=0)
        insert_menu.add_command(label="Table...", accelerator="Ctrl+Shift+T", command=self.insert_table_dialog)
        insert_menu.add_command(label="Image from File...", accelerator="Ctrl+Shift+I", command=self.insert_image_dialog)
        insert_menu.add_command(
            label="Timed Notification on Selection...",
            accelerator="Ctrl+R",
            command=self.schedule_selection_reminder,
        )

        tools_menu = tk.Menu(self.menubar, tearoff=0)
        tools_menu.add_checkbutton(
            label="Live Spell Checker",
            variable=self.spellcheck_enabled,
            command=self._on_toggle_analysis,
        )
        tools_menu.add_command(label="Check Spelling...", accelerator="F7", command=self.open_spellcheck_dialog)
        tools_menu.add_separator()
        tools_menu.add_checkbutton(
            label="Highlight CLI Commands",
            variable=self.command_hl_enabled,
            command=self._on_toggle_analysis,
        )
        tools_menu.add_command(
            label="Manage Timed Notifications...",
            accelerator="Ctrl+Shift+R",
            command=self.open_reminders_manager,
        )

        lang_menu = tk.Menu(self.menubar, tearoff=0)
        for lang in ALL_LANGUAGES:
            lang_menu.add_command(label=lang, command=lambda l=lang: self.set_manual_language(l))

        view_menu = tk.Menu(self.menubar, tearoff=0)
        for name in THEMES:
            view_menu.add_radiobutton(
                label=name, variable=self.theme_var, value=name, command=self.apply_theme
            )
        view_menu.add_separator()
        view_menu.add_command(label="Cycle Theme", accelerator="Ctrl+T", command=self.cycle_theme)
        view_menu.add_separator()
        view_menu.add_checkbutton(
            label="Frameless Sleek Window",
            variable=self.frameless_enabled,
            command=self._on_toggle_frameless,
        )
        view_menu.add_checkbutton(
            label="Show Toolbar", variable=self.toolbar_enabled, command=self._toggle_chrome_bars
        )
        view_menu.add_checkbutton(
            label="Show Line Numbers", variable=self.line_numbers_enabled, command=self._toggle_chrome_bars
        )

        help_menu = tk.Menu(self.menubar, tearoff=0)
        help_menu.add_command(label="About VibePad", command=self.show_about)

        self.named_menus = {
            "File": file_menu,
            "Edit": edit_menu,
            "Insert": insert_menu,
            "Tools": tools_menu,
            "Language": lang_menu,
            "View": view_menu,
            "Help": help_menu,
        }
        for label, m in self.named_menus.items():
            self.menubar.add_cascade(label=label, menu=m)

        self.menus = [self.menubar, *self.named_menus.values()]

    def _build_sleek_shell(self) -> None:
        self.titlebar = SleekTitleBar(
            self,
            app_title=APP_NAME,
            menus=self.named_menus,
            on_minimize=self.minimize_window,
            on_toggle_max=self.toggle_maximize_window,
            on_close=self.exit_app,
            icon_image=self.app_icon_small,
        )

        self.shell_body = tk.Frame(self, padx=10, pady=6)
        self.shell_body.pack(fill="both", expand=True)

        # 1. Rounded Toolbar Card
        self.toolbar_card = RoundedCard(self.shell_body, radius=14, padx=10, pady=6, height=46)
        self.toolbar_card.pack(side="top", fill="x", pady=(0, 8))
        tb_row = self.toolbar_card.body

        actions = [
            ("＋ New", self.new_tab),
            ("📂 Open", self.open_file),
            ("💾 Save", self.save_file),
            ("|", None),
            ("↶ Undo", self.undo_action),
            ("↷ Redo", self.redo_action),
            ("|", None),
            ("⊞ Table", self.insert_table_dialog),
            ("🖼 Image", self.insert_image_dialog),
            ("📋 Paste Rich", self.paste_action),
            ("|", None),
            ("✓ Spell", self.open_spellcheck_dialog),
            ("⏰ Remind", self.schedule_selection_reminder),
            ("🔍 Find", lambda: self.show_find_bar(True)),
        ]

        self.toolbar_seps: List[tk.Frame] = []
        for label, cmd in actions:
            if label == "|":
                sep = tk.Frame(tb_row, width=1, height=20)
                sep.pack(side="left", padx=6, pady=2)
                self.toolbar_seps.append(sep)
                continue
            btn = RoundedButton(
                tb_row,
                text=label,
                command=cmd,
                variant="ghost",
                radius=10,
                padx=9,
                pady=4,
                font_spec=("DejaVu Sans", 9),
            )
            btn.pack(side="left", padx=2)
            self.toolbar_buttons.append(btn)

        self.theme_btn = RoundedButton(
            tb_row,
            text="🎨 Theme",
            command=self.cycle_theme,
            variant="accent",
            radius=10,
            padx=11,
            pady=4,
            font_spec=("DejaVu Sans", 9, "bold"),
        )
        self.theme_btn.pack(side="right", padx=2)
        self.toolbar_buttons.append(self.theme_btn)

        # 2. Tab Strip (Rounded Pills)
        self.tab_strip = tk.Frame(self.shell_body, height=34)
        self.tab_strip.pack(side="top", fill="x", pady=(0, 6))

        # 3. Collapsible Rounded Find & Replace Card
        self.find_card = RoundedCard(self.shell_body, radius=13, padx=10, pady=6, height=44)
        fb = self.find_card.body
        self.find_var = tk.StringVar()
        self.replace_var = tk.StringVar()
        self.case_var = tk.BooleanVar(value=False)

        self.find_lbl = tk.Label(fb, text="Find:", font=("DejaVu Sans", 9, "bold"))
        self.find_lbl.pack(side="left", padx=(2, 6))

        self.find_box = RoundedEntry(fb, textvariable=self.find_var, width_chars=20)
        self.find_box.pack(side="left", padx=(0, 6))
        self.find_entry = self.find_box.entry
        self.find_entry.bind("<Return>", lambda e: self.find_next())
        self.find_entry.bind("<Escape>", lambda e: self.hide_find_bar())
        self.find_var.trace_add("write", lambda *_: self.highlight_find_matches())

        self.next_btn = RoundedButton(fb, text="Next", command=self.find_next, radius=9, padx=10, pady=3)
        self.next_btn.pack(side="left", padx=2)

        self.case_chk = tk.Checkbutton(
            fb, text="Aa", variable=self.case_var, command=self.highlight_find_matches, font=("DejaVu Sans", 9, "bold")
        )
        self.case_chk.pack(side="left", padx=4)

        self.replace_frame = tk.Frame(fb)
        self.repl_lbl = tk.Label(self.replace_frame, text="Replace:", font=("DejaVu Sans", 9, "bold"))
        self.repl_lbl.pack(side="left", padx=(8, 6))
        self.replace_box = RoundedEntry(self.replace_frame, textvariable=self.replace_var, width_chars=18)
        self.replace_box.pack(side="left", padx=(0, 6))
        self.replace_entry = self.replace_box.entry
        self.repl_one_btn = RoundedButton(
            self.replace_frame, text="Replace", command=self.replace_one, radius=9, padx=10, pady=3
        )
        self.repl_one_btn.pack(side="left", padx=2)
        self.repl_all_btn = RoundedButton(
            self.replace_frame, text="All", command=self.replace_all, radius=9, padx=10, pady=3
        )
        self.repl_all_btn.pack(side="left", padx=2)
        self.replace_frame.pack(side="left")

        self.find_count_lbl = tk.Label(fb, text="", font=("DejaVu Sans", 9))
        self.find_count_lbl.pack(side="left", padx=10)

        self.close_find_btn = RoundedButton(
            fb, text="✕", command=self.hide_find_bar, variant="ghost", radius=9, padx=8, pady=3
        )
        self.close_find_btn.pack(side="right")

        # 4. Rounded Bottom Status Card
        self.status_card = RoundedCard(self.shell_body, radius=13, padx=10, pady=5, height=38)
        self.status_card.pack(side="bottom", fill="x", pady=(8, 0))
        sb = self.status_card.body

        self.pos_label = tk.Label(sb, text="Ln 1, Col 1  |  Words: 0  |  Chars: 0", anchor="w")
        self.pos_label.pack(side="left")

        self.resize_grip = WindowResizeGrip(self)
        self.resize_grip.pack(side="right", padx=(6, 0))

        self.theme_pill = RoundedBadge(sb, text="", command=self.cycle_theme)
        self.theme_pill.pack(side="right", padx=(4, 0))

        self.reminder_pill = RoundedBadge(sb, text="", command=self.open_reminders_manager)
        self.reminder_pill.pack(side="right", padx=4)

        self.lang_pill = RoundedBadge(sb, text="")
        self.lang_pill.bind("<Button-1>", self._popup_language_menu)
        self.lang_pill.configure(cursor="hand2")
        self.lang_pill.pack(side="right", padx=4)

        self.cmd_pill = RoundedBadge(sb, text="", command=self._toggle_cmd_pill)
        self.cmd_pill.pack(side="right", padx=4)

        self.spell_pill = RoundedBadge(sb, text="", command=self.open_spellcheck_dialog)
        self.spell_pill.pack(side="right", padx=4)

        # 5. Rounded Main Editor Workspace Card
        self.editor_card = RoundedCard(self.shell_body, radius=16, padx=6, pady=6)
        self.editor_card.pack(side="top", fill="both", expand=True)
        self.editor_host = self.editor_card.body

    def _apply_window_chrome(self, initial: bool = False) -> None:
        frameless = self.frameless_enabled.get()
        if frameless:
            self.config(menu="")
            self.titlebar.pack(side="top", fill="x", before=self.shell_body)
            self.overrideredirect(True)
            self._ensure_taskbar_icon()
            self.resize_grip.pack(side="right", padx=(6, 0))
        else:
            self.overrideredirect(False)
            self.titlebar.pack_forget()
            self.config(menu=self.menubar)
            self.resize_grip.pack_forget()

        apply_native_window_rounding(self)
        if not initial:
            self.save_settings()

    def _ensure_taskbar_icon(self) -> None:
        if sys.platform == "win32":
            try:
                self.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
                GWL_EXSTYLE = -20
                WS_EX_APPWINDOW = 0x00040000
                WS_EX_TOOLWINDOW = 0x00000080
                style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
                self.withdraw()
                self.after(10, self.deiconify)
            except Exception:
                pass

    def _on_toggle_frameless(self) -> None:
        self._apply_window_chrome(initial=False)
        self.apply_theme(save=True)

    def minimize_window(self) -> None:
        if self.frameless_enabled.get():
            self.overrideredirect(False)
            self.iconify()
            self.bind("<Map>", self._restore_from_iconify)
        else:
            self.iconify()

    def _restore_from_iconify(self, _event=None) -> None:
        if self.state() == "normal":
            self.unbind("<Map>")
            if self.frameless_enabled.get():
                self.overrideredirect(True)
                self._ensure_taskbar_icon()
                apply_native_window_rounding(self)

    def toggle_maximize_window(self) -> None:
        if not self._is_maximized:
            self._restore_geom = self.geometry()
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            self.geometry(f"{sw}x{sh - 40}+0+0")
            self._is_maximized = True
            self.titlebar.max_btn.set_text("❐")
        else:
            self.geometry(self._restore_geom)
            self._is_maximized = False
            self.titlebar.max_btn.set_text("□")

    def _rebuild_tab_strip(self) -> None:
        for w in self.tab_strip.winfo_children():
            w.destroy()

        t = THEMES[self.theme_var.get()]
        self.tab_strip.configure(bg=t["shell_bg"])

        for tab in self.tabs:
            is_active = tab is self.active_tab
            name = os.path.basename(tab.file_path) if tab.file_path else "Untitled"
            dot = "● " if tab.is_dirty else ""
            pill = RoundedTabPill(
                self.tab_strip,
                title=f"{dot}{name}",
                is_active=is_active,
                theme=t,
                on_select=lambda tb=tab: self.switch_to_tab(tb),
                on_close=lambda tb=tab: self.close_tab(tb),
            )
            pill.pack(side="left", padx=(0, 5), pady=2)

        add_btn = RoundedButton(
            self.tab_strip,
            text="＋",
            command=self.new_tab,
            variant="secondary",
            radius=10,
            padx=9,
            pady=4,
            font_spec=("DejaVu Sans", 9, "bold"),
        )
        add_btn.apply_theme(t, bg_outer=t["shell_bg"])
        add_btn.pack(side="left", padx=(2, 0), pady=2)

    def new_tab(self, file_path: Optional[str] = None, content: str = "") -> EditorTab:
        container = tk.Frame(self.editor_host)
        gutter = LineNumberCanvas(container, None)  # type: ignore
        text = tk.Text(
            container,
            wrap="word",
            undo=True,
            font=("DejaVu Sans Mono", 12),
            padx=12,
            pady=10,
            borderwidth=0,
            highlightthickness=0,
            spacing1=2,
            spacing3=2,
        )
        gutter.text_widget = text
        scroll = SleekScrollbar(container, command=lambda *a: (text.yview(*a), gutter.redraw()))
        text.configure(yscrollcommand=lambda *a: (scroll.set(*a), gutter.redraw()))

        if self.line_numbers_enabled.get():
            gutter.pack(side="left", fill="y")
        scroll.pack(side="right", fill="y", padx=(2, 2), pady=4)
        text.pack(side="left", fill="both", expand=True)

        tab = EditorTab(
            tab_id=self._next_tab_id,
            container=container,
            gutter=gutter,
            text=text,
            scroll=scroll,
            file_path=file_path,
        )
        self._next_tab_id += 1
        self.tabs.append(tab)

        self._bind_editor_events(tab)
        if content:
            text.insert("1.0", content)
            text.edit_reset()
            text.edit_modified(False)

        self.switch_to_tab(tab)
        self._configure_text_tags(tab)
        self._schedule_analysis(tab, immediate=True)
        return tab

    def switch_to_tab(self, tab: EditorTab) -> None:
        if self.active_tab is not None:
            self.active_tab.container.pack_forget()
        self.active_tab = tab
        tab.container.pack(fill="both", expand=True)
        tab.text.focus_set()
        self._rebuild_tab_strip()
        self.update_title()
        self.update_status()
        tab.gutter.redraw()

    def close_tab(self, tab: EditorTab) -> bool:
        if tab.is_dirty:
            self.switch_to_tab(tab)
            ans = messagebox.askyesnocancel(
                "Unsaved Changes",
                f"Save changes to {os.path.basename(tab.file_path) if tab.file_path else 'Untitled'}?",
            )
            if ans is None:
                return False
            if ans and not self.save_file():
                return False

        idx = self.tabs.index(tab)
        tab.container.destroy()
        self.tabs.remove(tab)

        if not self.tabs:
            self.new_tab()
        else:
            next_idx = min(idx, len(self.tabs) - 1)
            self.switch_to_tab(self.tabs[next_idx])
        return True

    def close_current_tab(self) -> None:
        if self.active_tab:
            self.close_tab(self.active_tab)

    def _bind_editor_events(self, tab: EditorTab) -> None:
        t = tab.text
        t.bind("<<Modified>>", lambda e, tb=tab: self._on_text_modified(tb))
        t.bind("<KeyRelease>", lambda e, tb=tab: (tb.gutter.redraw(), self.update_status()))
        t.bind("<ButtonRelease-1>", lambda e, tb=tab: (tb.gutter.redraw(), self.update_status()))
        t.bind("<Configure>", lambda e, tb=tab: tb.gutter.redraw())
        t.bind("<Button-3>", lambda e, tb=tab: self._show_editor_context_menu(e, tb))

        shortcuts = {
            "<Control-n>": self.new_tab,
            "<Control-o>": self.open_file,
            "<Control-s>": self.save_file,
            "<Control-S>": self.save_as,
            "<Control-w>": self.close_current_tab,
            "<Control-q>": self.exit_app,
            "<Control-f>": lambda: self.show_find_bar(False),
            "<Control-h>": lambda: self.show_find_bar(True),
            "<Control-a>": self.select_all,
            "<Control-y>": self.redo_action,
            "<Control-c>": self.copy_action,
            "<Control-v>": self.paste_action,
            "<Control-t>": self.cycle_theme,
            "<Control-r>": self.schedule_selection_reminder,
            "<Control-R>": self.open_reminders_manager,
            "<Control-T>": self.insert_table_dialog,
            "<Control-I>": self.insert_image_dialog,
            "<F7>": self.open_spellcheck_dialog,
        }
        for seq, fn in shortcuts.items():
            t.bind(seq, lambda e, f=fn: (f(), "break")[1])

    def _on_text_modified(self, tab: EditorTab) -> None:
        if tab.text.edit_modified():
            tab.text.edit_modified(False)
            if not tab.is_dirty:
                tab.is_dirty = True
                self._rebuild_tab_strip()
                self.update_title()
            self.update_status()
            tab.gutter.redraw()
            self._schedule_analysis(tab)

    def apply_theme(self, save: bool = True) -> None:
        t = THEMES[self.theme_var.get()]
        shell_bg = t["shell_bg"]
        card_bg = t["card_bg"]
        card_border = t["card_border"]

        self.configure(bg=shell_bg)
        self.shell_body.configure(bg=shell_bg)
        self.titlebar.apply_theme(t)

        # Toolbar card
        self.toolbar_card.apply_style(shell_bg, card_bg, card_border)
        for sep in self.toolbar_seps:
            sep.configure(bg=card_border)
        for btn in self.toolbar_buttons:
            btn.apply_theme(t, bg_outer=card_bg)

        # Find card
        self.find_card.apply_style(shell_bg, card_bg, card_border)
        self.find_lbl.configure(bg=card_bg, fg=t["chrome_fg"])
        self.find_box.apply_theme(t, bg_outer=card_bg)
        self.next_btn.apply_theme(t, bg_outer=card_bg)
        self.case_chk.configure(
            bg=card_bg,
            fg=t["chrome_fg"],
            selectcolor=t["input_bg"],
            activebackground=card_bg,
            activeforeground=t["accent"],
        )
        self.replace_frame.configure(bg=card_bg)
        self.repl_lbl.configure(bg=card_bg, fg=t["chrome_fg"])
        self.replace_box.apply_theme(t, bg_outer=card_bg)
        self.repl_one_btn.apply_theme(t, bg_outer=card_bg)
        self.repl_all_btn.apply_theme(t, bg_outer=card_bg)
        self.find_count_lbl.configure(bg=card_bg, fg=t["accent"])
        self.close_find_btn.apply_theme(t, bg_outer=card_bg)

        # Editor card
        self.editor_card.apply_style(shell_bg, t["bg"], card_border)

        # Status card
        self.status_card.apply_style(shell_bg, card_bg, card_border)
        self.pos_label.configure(bg=card_bg, fg=t["bar_fg"], font=("DejaVu Sans", 9))
        self.resize_grip.apply_theme(t)
        for pill in (self.theme_pill, self.reminder_pill, self.lang_pill, self.cmd_pill, self.spell_pill):
            pill.apply_theme(t)

        for menu in self.menus:
            menu.configure(
                bg=card_bg,
                fg=t["chrome_fg"],
                activebackground=t["select_bg"],
                activeforeground=t["select_fg"],
            )

        for tab in self.tabs:
            tab.container.configure(bg=t["bg"])
            tab.text.configure(
                bg=t["bg"],
                fg=t["fg"],
                insertbackground=t["cursor"],
                selectbackground=t["select_bg"],
                selectforeground=t["select_fg"],
                inactiveselectbackground=t["select_bg"],
            )
            tab.gutter.set_colors(
                t["gutter_bg"],
                t["gutter_fg"],
                t["gutter_active_fg"],
                t.get("gutter_active_bg", t["pill_bg"]),
            )
            tab.scroll.apply_theme(t)
            for tbl in tab.tables:
                tbl.apply_theme(t)
            self._configure_text_tags(tab)
            self._run_analysis(tab)

        self._rebuild_tab_strip()
        self.update_status()
        if save:
            self.save_settings()

    def cycle_theme(self) -> None:
        names = list(THEMES.keys())
        idx = names.index(self.theme_var.get())
        self.theme_var.set(names[(idx + 1) % len(names)])
        self.apply_theme()

    def _toggle_chrome_bars(self) -> None:
        if self.toolbar_enabled.get():
            self.toolbar_card.pack(side="top", fill="x", pady=(0, 8), before=self.tab_strip)
        else:
            self.toolbar_card.pack_forget()

        for tab in self.tabs:
            if self.line_numbers_enabled.get():
                tab.gutter.pack(side="left", fill="y", before=tab.text)
                tab.gutter.redraw()
            else:
                tab.gutter.pack_forget()
        self.save_settings()

    def _configure_text_tags(self, tab: EditorTab) -> None:
        t = THEMES[self.theme_var.get()]
        txt = tab.text
        txt.tag_configure("found", background=t["find_bg"], foreground=t["find_fg"])
        txt.tag_configure("bold", font=("DejaVu Sans Mono", 12, "bold"))
        txt.tag_configure("italic", font=("DejaVu Sans Mono", 12, "italic"))
        txt.tag_configure("underline", underline=True)

        try:
            txt.tag_configure("spell_error", underline=True, underlinefg=t["spell_underline"])
        except tk.TclError:
            txt.tag_configure("spell_error", underline=True, foreground=t["spell_underline"])

        for tag_key in (
            "syn_keyword", "syn_builtin", "syn_string", "syn_comment",
            "syn_number", "syn_key", "syn_section", "syn_decorator",
            "cmd_prompt", "cmd_name", "cmd_flag", "cmd_operator", "cmd_envvar",
        ):
            bold_tags = {"syn_keyword", "syn_section", "cmd_name", "cmd_prompt"}
            txt.tag_configure(
                tag_key,
                foreground=t[tag_key],
                font=("DejaVu Sans Mono", 12, "bold" if tag_key in bold_tags else "normal"),
            )
        txt.tag_configure("cmd_inline", background=t["cmd_inline_bg"])

    def _schedule_analysis(self, tab: EditorTab, immediate: bool = False) -> None:
        if tab.highlight_job is not None:
            self.after_cancel(tab.highlight_job)
            tab.highlight_job = None
        if immediate:
            self._run_analysis(tab)
        else:
            tab.highlight_job = self.after(300, lambda: self._run_analysis(tab))

    def _run_analysis(self, tab: EditorTab) -> None:
        tab.highlight_job = None
        if not tab.text.winfo_exists():
            return

        content = tab.text.get("1.0", "end-1c")

        if tab.manual_language and tab.manual_language != "Auto-Detect":
            tab.detection = DetectionResult(tab.manual_language, "Manual", "High", "User selected")
        else:
            tab.detection = detect_language(tab.file_path, content)

        analysis_tags = [
            "spell_error", "syn_keyword", "syn_builtin", "syn_string", "syn_comment",
            "syn_number", "syn_key", "syn_section", "syn_decorator",
            "cmd_prompt", "cmd_name", "cmd_flag", "cmd_operator", "cmd_envvar", "cmd_inline",
        ]
        for tg in analysis_tags:
            tab.text.tag_remove(tg, "1.0", tk.END)

        syn_spans = compute_syntax_spans(content, tab.detection.language)
        for tg, spans in syn_spans.items():
            for s, e in spans:
                tab.text.tag_add(tg, f"1.0+{s}c", f"1.0+{e}c")

        if self.command_hl_enabled.get():
            cmd_spans = compute_command_spans(content)
            for tg, spans in cmd_spans.items():
                for s, e in spans:
                    tab.text.tag_add(tg, f"1.0+{s}c", f"1.0+{e}c")

        if self.spellcheck_enabled.get():
            misspelled = self.spellchecker.find_misspelled_spans(content)
            tab.misspelled_count = len(misspelled)
            for s, e, _word in misspelled:
                tab.text.tag_add("spell_error", f"1.0+{s}c", f"1.0+{e}c")
        else:
            tab.misspelled_count = 0

        if tab is self.active_tab:
            self.update_status()

    def _on_toggle_analysis(self) -> None:
        self.save_settings()
        for tab in self.tabs:
            self._run_analysis(tab)

    def _toggle_cmd_pill(self) -> None:
        self.command_hl_enabled.set(not self.command_hl_enabled.get())
        self._on_toggle_analysis()

    def set_manual_language(self, lang: str) -> None:
        if not self.active_tab:
            return
        self.active_tab.manual_language = None if lang == "Auto-Detect" else lang
        self._run_analysis(self.active_tab)

    def _popup_language_menu(self, event) -> None:
        menu = tk.Menu(self, tearoff=0)
        for lang in ALL_LANGUAGES:
            menu.add_command(label=lang, command=lambda l=lang: self.set_manual_language(l))
        menu.tk_popup(event.x_root, event.y_root)

    def _show_editor_context_menu(self, event, tab: EditorTab) -> None:
        menu = tk.Menu(self, tearoff=0)
        click_idx = tab.text.index(f"@{event.x},{event.y}")

        word_start = tab.text.index(f"{click_idx} wordstart")
        word_end = tab.text.index(f"{click_idx} wordend")
        clicked_word = tab.text.get(word_start, word_end).strip()

        if (
            self.spellcheck_enabled.get()
            and clicked_word
            and clicked_word.isalpha()
            and not self.spellchecker.is_correct(clicked_word)
        ):
            suggestions = self.spellchecker.suggest(clicked_word)
            if suggestions:
                for sug in suggestions:
                    menu.add_command(
                        label=f"✓ Replace with “{sug}”",
                        command=lambda s=sug, ws=word_start, we=word_end: self._replace_span(tab, ws, we, s),
                    )
            else:
                menu.add_command(label="(No spelling suggestions)", state="disabled")
            menu.add_command(
                label=f"+ Add “{clicked_word}” to Dictionary",
                command=lambda w=clicked_word: (self.spellchecker.add_to_dictionary(w), self._run_analysis(tab)),
            )
            menu.add_command(
                label=f"Ignore “{clicked_word}”",
                command=lambda w=clicked_word: (self.spellchecker.ignore_word(w), self._run_analysis(tab)),
            )
            menu.add_separator()

        has_sel = bool(tab.text.tag_ranges("sel"))
        menu.add_command(
            label="⏰ Set Timed Notification on Selection...",
            state="normal" if has_sel else "disabled",
            command=self.schedule_selection_reminder,
        )
        menu.add_separator()
        menu.add_command(label="Cut", command=self.cut_action)
        menu.add_command(label="Copy (with RTF)", command=self.copy_action)
        menu.add_command(label="Paste (Text / Image / RTF Table)", command=self.paste_action)
        menu.add_separator()
        menu.add_command(label="Insert Table...", command=self.insert_table_dialog)
        menu.add_command(label="Insert Image...", command=self.insert_image_dialog)

        menu.tk_popup(event.x_root, event.y_root)

    def _replace_span(self, tab: EditorTab, start: str, end: str, replacement: str) -> None:
        tab.text.delete(start, end)
        tab.text.insert(start, replacement)
        self._run_analysis(tab)

    def open_spellcheck_dialog(self) -> None:
        if not self.active_tab:
            return
        tab = self.active_tab
        content = tab.text.get("1.0", "end-1c")
        misspelled = self.spellchecker.find_misspelled_spans(content)
        if not misspelled:
            messagebox.showinfo("Spell Checker", "No spelling issues found!")
            return

        s, e, word = misspelled[0]
        start_idx = f"1.0+{s}c"
        end_idx = f"1.0+{e}c"
        tab.text.tag_remove("sel", "1.0", tk.END)
        tab.text.tag_add("sel", start_idx, end_idx)
        tab.text.see(start_idx)

        suggestions = self.spellchecker.suggest(word)
        sug_hint = ", ".join(suggestions) if suggestions else "none"
        choice = simpledialog.askstring(
            "Spell Checker",
            f"Misspelled word: '{word}'\nSuggestions: {sug_hint}\n\nEnter replacement (or leave blank to add to dictionary):",
            initialvalue=suggestions[0] if suggestions else word,
            parent=self,
        )
        if choice is None:
            return
        if choice.strip() == "" or choice.strip() == word:
            self.spellchecker.add_to_dictionary(word)
        else:
            self._replace_span(tab, start_idx, end_idx, choice.strip())
        self._run_analysis(tab)

    def schedule_selection_reminder(self) -> None:
        if not self.active_tab:
            return
        tab = self.active_tab
        ranges = tab.text.tag_ranges("sel")
        if not ranges:
            messagebox.showinfo(
                "Timed Notification",
                "Highlight/select some text in the editor first, then press Ctrl+R or right-click to schedule a notification.",
            )
            return

        start_idx = str(ranges[0])
        end_idx = str(ranges[1])
        snippet = tab.text.get(start_idx, end_idx)

        def on_confirm(trigger_dt: datetime, note: str, badge_color: str) -> None:
            rem = self.reminder_manager.add_reminder(
                snippet=snippet,
                note=note,
                file_path=tab.file_path,
                start_index=start_idx,
                end_index=end_idx,
                trigger_dt=trigger_dt,
                badge_color=badge_color,
            )
            tag_name = f"reminder_{rem.id}"
            tab.text.tag_configure(tag_name, background=badge_color, foreground="#000000")
            tab.text.tag_add(tag_name, start_idx, end_idx)
            self.update_status()

        ScheduleReminderDialog(self, snippet, THEMES[self.theme_var.get()], on_confirm)

    def _poll_reminders(self) -> None:
        self.reminder_manager.check_due()
        self.update_status()
        self.after(1000, self._poll_reminders)

    def _on_reminder_triggered(self, rem: TextReminder) -> None:
        self.bell()
        ToastNotification(
            self,
            rem,
            THEMES[self.theme_var.get()],
            on_jump=self._jump_to_reminder,
            on_snooze=lambda r: (self.reminder_manager.snooze_reminder(r.id, 5), self.update_status()),
        )

    def _jump_to_reminder(self, rem: TextReminder) -> None:
        target_tab = self.active_tab
        if rem.file_path:
            for tb in self.tabs:
                if tb.file_path == rem.file_path:
                    target_tab = tb
                    self.switch_to_tab(tb)
                    break
        if not target_tab:
            return
        try:
            target_tab.text.tag_remove("sel", "1.0", tk.END)
            target_tab.text.tag_add("sel", rem.start_index, rem.end_index)
            target_tab.text.mark_set("insert", rem.start_index)
            target_tab.text.see(rem.start_index)
            target_tab.text.focus_set()
        except tk.TclError:
            pass

    def open_reminders_manager(self) -> None:
        RemindersManagerDialog(
            self,
            self.reminder_manager,
            THEMES[self.theme_var.get()],
            on_jump=self._jump_to_reminder,
            on_refresh_status=self.update_status,
        )

    def insert_table_dialog(self) -> None:
        if not self.active_tab:
            return
        rows = simpledialog.askinteger("Insert Table", "Number of rows:", initialvalue=3, minvalue=1, maxvalue=30, parent=self)
        if not rows:
            return
        cols = simpledialog.askinteger("Insert Table", "Number of columns:", initialvalue=3, minvalue=1, maxvalue=12, parent=self)
        if not cols:
            return
        data = [[f"Header {c + 1}" if r == 0 else "" for c in range(cols)] for r in range(rows)]
        self._embed_table(self.active_tab, data)

    def _embed_table(self, tab: EditorTab, rows_data: List[List[str]], index: str = "insert") -> None:
        theme = THEMES[self.theme_var.get()]

        def copy_tbl_rtf(tbl_widget: EmbeddedTableWidget) -> None:
            grid = tbl_widget.sync_data()
            plain = "\n".join("\t".join(r) for r in grid)
            set_clipboard_rich(tab.text, plain, [TableBlock(rows=grid, has_header=True)])

        def delete_tbl(tbl_widget: EmbeddedTableWidget) -> None:
            if tbl_widget in tab.tables:
                tab.tables.remove(tbl_widget)
            tbl_widget.destroy()

        tbl = EmbeddedTableWidget(
            tab.text,
            rows_data=rows_data,
            theme=theme,
            on_change=lambda: self._on_text_modified(tab),
            on_copy_rtf=copy_tbl_rtf,
            on_delete=delete_tbl,
        )
        tab.tables.append(tbl)
        tab.text.insert(index, "\n")
        tab.text.window_create(index, window=tbl)
        tab.text.insert(index, "\n")

    def insert_image_dialog(self) -> None:
        if not self.active_tab:
            return
        path = filedialog.askopenfilename(
            title="Insert Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
            self._embed_image_bytes(self.active_tab, raw)
        except OSError as err:
            messagebox.showerror("Image Error", f"Could not load image:\n{err}")

    def _embed_image_bytes(self, tab: EditorTab, raw_bytes: bytes, index: str = "insert") -> bool:
        try:
            if HAS_PIL:
                pil_img = Image.open(io.BytesIO(raw_bytes))
                max_w = 560
                if pil_img.width > max_w:
                    ratio = max_w / float(pil_img.width)
                    pil_img = pil_img.resize((max_w, max(1, int(pil_img.height * ratio))))
                png_buf = io.BytesIO()
                pil_img.save(png_buf, format="PNG")
                png_bytes = png_buf.getvalue()
                photo = ImageTk.PhotoImage(pil_img)
            else:
                png_bytes = raw_bytes
                photo = tk.PhotoImage(data=base64.b64encode(raw_bytes).decode("ascii"))
        except Exception as err:
            messagebox.showwarning(
                "Image Paste",
                f"Could not decode image (install Pillow for JPEG/WEBP support):\n{err}",
            )
            return False

        tab.images.append(photo)
        img_name = tab.text.image_create(index, image=photo)
        tab.image_payloads[img_name] = png_bytes
        tab.text.insert(index, "\n")
        return True

    def _collect_document_blocks(self, tab: EditorTab, start: str = "1.0", end: str = tk.END) -> List[DocumentBlock]:
        blocks: List[DocumentBlock] = []
        dump_items = tab.text.dump(start, end, text=True, window=True, image=True)
        line_buf: List[str] = []

        table_by_window = {str(tbl): tbl for tbl in tab.tables}

        def flush_line() -> None:
            nonlocal line_buf
            if line_buf:
                blocks.append(ParagraphBlock([TextRun("".join(line_buf))]))
                line_buf = []

        for key, value, _idx in dump_items:
            if key == "text":
                if "\n" in value:
                    parts = value.split("\n")
                    line_buf.append(parts[0])
                    flush_line()
                    for mid in parts[1:-1]:
                        blocks.append(ParagraphBlock([TextRun(mid)]))
                    if parts[-1]:
                        line_buf.append(parts[-1])
                else:
                    line_buf.append(value)
            elif key == "window":
                flush_line()
                tbl = table_by_window.get(value)
                if tbl is not None:
                    blocks.append(TableBlock(rows=tbl.sync_data(), has_header=True))
            elif key == "image":
                flush_line()
                png_data = tab.image_payloads.get(value)
                if png_data:
                    blocks.append(ImageBlock(png_bytes=png_data))

        flush_line()
        return blocks

    def _insert_document_blocks(self, tab: EditorTab, blocks: List[DocumentBlock], index: str = "insert") -> None:
        for blk in blocks:
            if isinstance(blk, ParagraphBlock):
                for run in blk.runs:
                    tags = []
                    if run.bold:
                        tags.append("bold")
                    if run.italic:
                        tags.append("italic")
                    if run.underline:
                        tags.append("underline")
                    tab.text.insert(index, run.text, tuple(tags))
                tab.text.insert(index, "\n")
            elif isinstance(blk, TableBlock):
                self._embed_table(tab, blk.rows, index=index)
            elif isinstance(blk, ImageBlock):
                self._embed_image_bytes(tab, blk.png_bytes, index=index)

    def undo_action(self) -> None:
        if self.active_tab:
            try:
                self.active_tab.text.edit_undo()
            except tk.TclError:
                pass

    def redo_action(self) -> None:
        if self.active_tab:
            try:
                self.active_tab.text.edit_redo()
            except tk.TclError:
                pass

    def cut_action(self) -> None:
        self.copy_action()
        if self.active_tab and self.active_tab.text.tag_ranges("sel"):
            self.active_tab.text.delete("sel.first", "sel.last")

    def copy_action(self) -> None:
        if not self.active_tab:
            return
        tab = self.active_tab
        ranges = tab.text.tag_ranges("sel")
        if ranges:
            start, end = str(ranges[0]), str(ranges[1])
            plain = tab.text.get(start, end)
            blocks = self._collect_document_blocks(tab, start, end)
            set_clipboard_rich(tab.text, plain, blocks)
        elif tab.tables:
            focused = self.focus_get()
            for tbl in tab.tables:
                if focused and str(focused).startswith(str(tbl)):
                    grid = tbl.sync_data()
                    plain = "\n".join("\t".join(r) for r in grid)
                    set_clipboard_rich(tab.text, plain, [TableBlock(rows=grid, has_header=True)])
                    return

    def paste_action(self) -> None:
        if not self.active_tab:
            return
        tab = self.active_tab
        if tab.text.tag_ranges("sel"):
            tab.text.delete("sel.first", "sel.last")

        img_bytes = get_clipboard_image_bytes()
        if img_bytes and self._embed_image_bytes(tab, img_bytes):
            return

        rich_blocks = get_clipboard_rich_blocks(tab.text)
        if rich_blocks and any(isinstance(b, (TableBlock, ImageBlock)) for b in rich_blocks):
            self._insert_document_blocks(tab, rich_blocks)
            return

        try:
            txt = tab.text.clipboard_get()
            tab.text.insert("insert", txt)
        except tk.TclError:
            pass

    def select_all(self) -> None:
        if self.active_tab:
            self.active_tab.text.tag_add("sel", "1.0", tk.END)

    def show_find_bar(self, with_replace: bool = False) -> None:
        self.find_card.pack(side="top", fill="x", pady=(0, 8), after=self.tab_strip)
        if with_replace:
            self.replace_frame.pack(side="left")
        else:
            self.replace_frame.pack_forget()
        self.find_entry.focus_set()
        self.highlight_find_matches()

    def hide_find_bar(self) -> None:
        self.find_card.pack_forget()
        if self.active_tab:
            self.active_tab.text.tag_remove("found", "1.0", tk.END)
            self.active_tab.text.focus_set()

    def highlight_find_matches(self) -> int:
        if not self.active_tab:
            return 0
        txt = self.active_tab.text
        txt.tag_remove("found", "1.0", tk.END)
        term = self.find_var.get()
        if not term:
            self.find_count_lbl.config(text="")
            return 0
        start = "1.0"
        count = 0
        while True:
            pos = txt.search(term, start, stopindex=tk.END, nocase=not self.case_var.get())
            if not pos:
                break
            end = f"{pos}+{len(term)}c"
            txt.tag_add("found", pos, end)
            start = end
            count += 1
        self.find_count_lbl.config(text=f"{count} match{'es' if count != 1 else ''}")
        return count

    def find_next(self) -> None:
        if not self.active_tab:
            return
        txt = self.active_tab.text
        term = self.find_var.get()
        if not term:
            return
        self.highlight_find_matches()
        pos = txt.search(term, "insert", stopindex=tk.END, nocase=not self.case_var.get())
        if not pos:
            pos = txt.search(term, "1.0", stopindex=tk.END, nocase=not self.case_var.get())
        if pos:
            end = f"{pos}+{len(term)}c"
            txt.tag_remove("sel", "1.0", tk.END)
            txt.tag_add("sel", pos, end)
            txt.mark_set("insert", end)
            txt.see(pos)

    def replace_one(self) -> None:
        if not self.active_tab:
            return
        txt = self.active_tab.text
        term = self.find_var.get()
        repl = self.replace_var.get()
        if not term:
            return
        ranges = txt.tag_ranges("sel")
        if ranges and txt.get(ranges[0], ranges[1]).lower() == term.lower():
            txt.delete(ranges[0], ranges[1])
            txt.insert(ranges[0], repl)
        self.find_next()

    def replace_all(self) -> None:
        if not self.active_tab:
            return
        txt = self.active_tab.text
        term = self.find_var.get()
        repl = self.replace_var.get()
        if not term:
            return
        start = "1.0"
        while True:
            pos = txt.search(term, start, stopindex=tk.END, nocase=not self.case_var.get())
            if not pos:
                break
            end = f"{pos}+{len(term)}c"
            txt.delete(pos, end)
            txt.insert(pos, repl)
            start = f"{pos}+{len(repl)}c"
        self.highlight_find_matches()

    def open_file(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[
                ("All Supported", "*.txt *.md *.rtf *.vibe *.py *.sh *.json *.yaml *.yml *.toml *.ini *.conf"),
                ("Rich Text Format (*.rtf)", "*.rtf"),
                ("VibePad Rich Doc (*.vibe)", "*.vibe"),
                ("Text & Code", "*.txt *.md *.py *.sh *.js *.ts *.c *.cpp *.java *.go *.rs *.sql"),
                ("Config Files", "*.json *.yaml *.yml *.toml *.ini *.cfg *.conf *.desktop *.spec"),
                ("All files", "*.*"),
            ]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()
        except (OSError, UnicodeDecodeError) as err:
            messagebox.showerror("Open Error", f"Could not open file:\n{err}")
            return

        tab = self.new_tab(file_path=path)
        ext = os.path.splitext(path)[1].lower()
        if ext == ".rtf":
            blocks = parse_rtf(raw)
            self._insert_document_blocks(tab, blocks, index="1.0")
        elif ext == ".vibe":
            self._load_vibe_bundle(tab, raw)
        else:
            tab.text.insert("1.0", raw)

        tab.text.edit_reset()
        tab.text.edit_modified(False)
        tab.is_dirty = False
        self._rebuild_tab_strip()
        self.update_title()
        self._schedule_analysis(tab, immediate=True)

    def _load_vibe_bundle(self, tab: EditorTab, raw_json: str) -> None:
        try:
            payload = json.loads(raw_json)
            for item in payload.get("blocks", []):
                btype = item.get("type")
                if btype == "paragraph":
                    tab.text.insert(tk.END, item.get("text", "") + "\n")
                elif btype == "table":
                    self._embed_table(tab, item.get("rows", []), index=tk.END)
                elif btype == "image":
                    png_bytes = base64.b64decode(item.get("png_b64", ""))
                    self._embed_image_bytes(tab, png_bytes, index=tk.END)
        except Exception:
            tab.text.insert("1.0", raw_json)

    def save_file(self) -> bool:
        if not self.active_tab:
            return False
        if self.active_tab.file_path is None:
            return self.save_as()
        return self._write_tab(self.active_tab, self.active_tab.file_path)

    def save_as(self) -> bool:
        if not self.active_tab:
            return False
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[
                ("Text files (*.txt)", "*.txt"),
                ("Rich Text Format with Tables (*.rtf)", "*.rtf"),
                ("VibePad Rich Document (*.vibe)", "*.vibe"),
                ("Markdown (*.md)", "*.md"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return False
        return self._write_tab(self.active_tab, path)

    def _write_tab(self, tab: EditorTab, path: str) -> bool:
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".rtf":
                blocks = self._collect_document_blocks(tab)
                out_str = generate_rtf(blocks)
            elif ext == ".vibe":
                blocks = self._collect_document_blocks(tab)
                serialized = []
                for b in blocks:
                    if isinstance(b, ParagraphBlock):
                        serialized.append({"type": "paragraph", "text": "".join(r.text for r in b.runs)})
                    elif isinstance(b, TableBlock):
                        serialized.append({"type": "table", "rows": b.rows})
                    elif isinstance(b, ImageBlock):
                        serialized.append(
                            {"type": "image", "png_b64": base64.b64encode(b.png_bytes).decode("ascii")}
                        )
                out_str = json.dumps({"version": VERSION, "blocks": serialized}, indent=2)
            else:
                out_str = tab.text.get("1.0", "end-1c")

            with open(path, "w", encoding="utf-8") as f:
                f.write(out_str)
        except OSError as err:
            messagebox.showerror("Save Error", f"Could not save file:\n{err}")
            return False

        tab.file_path = path
        tab.is_dirty = False
        self._rebuild_tab_strip()
        self.update_title()
        self._schedule_analysis(tab, immediate=True)
        return True

    def update_title(self) -> None:
        if not self.active_tab:
            full = f"{APP_NAME} {VERSION}"
            self.title(full)
            self.titlebar.set_document_title(full)
            return
        name = self.active_tab.file_path if self.active_tab.file_path else "Untitled"
        star = "● " if self.active_tab.is_dirty else ""
        full = f"{star}{name} — {APP_NAME} {VERSION}"
        self.title(full)
        self.titlebar.set_document_title(f"{star}{os.path.basename(name)}")

    def update_status(self) -> None:
        if not self.active_tab:
            return
        tab = self.active_tab
        content = tab.text.get("1.0", "end-1c")
        try:
            line, col = tab.text.index("insert").split(".")
            col_num = int(col) + 1
        except Exception:
            line, col_num = "1", 1

        words = len(content.split())
        chars = len(content)
        self.pos_label.config(text=f"Ln {line}, Col {col_num}  |  Words: {words}  |  Chars: {chars}")

        spell_txt = f"Spell: {tab.misspelled_count}" if self.spellcheck_enabled.get() else "Spell: Off"
        self.spell_pill.set_text(f"✓ {spell_txt}")
        self.cmd_pill.set_text(f"⌘ Cmds: {'On' if self.command_hl_enabled.get() else 'Off'}")
        self.lang_pill.set_text(f"</> {tab.detection.language} ({tab.detection.category})")
        self.reminder_pill.set_text(f"⏰ {self.reminder_manager.pending_count()}")
        self.theme_pill.set_text(f"🎨 {self.theme_var.get()}")

    def show_about(self) -> None:
        t = THEMES[self.theme_var.get()]
        win = tk.Toplevel(self)
        win.title(f"About {APP_NAME}")
        win.configure(bg=t["shell_bg"], padx=16, pady=16)
        win.resizable(False, False)
        win.transient(self)

        card = RoundedCard(
            win,
            radius=18,
            padx=26,
            pady=20,
            bg_outer=t["shell_bg"],
            fill=t["card_bg"],
            outline=t["card_border"],
            width=430,
            height=360,
        )
        card.pack(fill="both", expand=True)
        root = card.body

        if self.app_icon_large is not None:
            tk.Label(root, image=self.app_icon_large, bg=t["card_bg"], bd=0).pack(pady=(0, 6))

        def add_label(text: str, size: int = 10, bold: bool = False, fg: Optional[str] = None):
            tk.Label(
                root,
                text=text,
                bg=t["card_bg"],
                fg=fg or t["chrome_fg"],
                font=("DejaVu Sans", size, "bold" if bold else "normal"),
                justify="center",
            ).pack(pady=2)

        add_label(APP_NAME, 22, bold=True, fg=t["accent"])
        add_label(f"Version {VERSION}", 11, bold=True)
        add_label(APP_DESCRIPTION, 10)

        tk.Frame(root, height=1, bg=t["card_border"]).pack(fill="x", pady=12)

        add_label("Developed by", 9)
        add_label(AUTHOR_NAME, 14, bold=True)
        add_label(AUTHOR_TITLE, 10)
        add_label(AUTHOR_EMAIL, 10)

        link = tk.Label(
            root,
            text=GITHUB_URL,
            bg=t["card_bg"],
            fg=t["accent"],
            cursor="hand2",
            font=("DejaVu Sans", 10, "underline"),
        )
        link.pack(pady=4)
        link.bind("<Button-1>", lambda e: webbrowser.open(GITHUB_URL))

        add_label(COPYRIGHT, 9)

        close_btn = RoundedButton(
            root,
            text="Close",
            command=win.destroy,
            variant="accent",
            radius=11,
            padx=22,
            pady=5,
            font_spec=("DejaVu Sans", 9, "bold"),
        )
        close_btn.apply_theme(t, bg_outer=t["card_bg"])
        close_btn.pack(pady=(14, 0))

        win.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_y() + (self.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        win.grab_set()

    def exit_app(self) -> None:
        for tab in list(self.tabs):
            if tab.is_dirty:
                if not self.close_tab(tab):
                    return
        self.destroy()


def main() -> None:
    app = VibePadApp()
    app.mainloop()
