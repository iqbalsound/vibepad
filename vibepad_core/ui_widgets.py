"""Modern rounded UI widgets for VibePad 3.0.0: SleekTitleBar, RoundedCard, RoundedButton, RoundedTabPill, Badges, SleekScrollbar, LineNumbers, Table, Toast, Dialogs."""

import ctypes
from datetime import datetime, timedelta
import sys
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Dict, List, Optional

from .reminder_manager import ReminderManager, TextReminder


def apply_native_window_rounding(window: tk.Tk) -> None:
    """Enable native Windows 11 rounded window corners and drop shadow."""
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        DWMWCP_ROUND = 2
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(ctypes.c_int(DWMWCP_ROUND)),
            ctypes.sizeof(ctypes.c_int),
        )
    except Exception:
        pass


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 12,
    **kwargs,
) -> int:
    """Draw a smooth rounded rectangle on a tk.Canvas using spline polygon geometry."""
    w = max(0.0, x2 - x1)
    h = max(0.0, y2 - y1)
    r = max(0.0, min(radius, w / 2.0, h / 2.0))
    points = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class RoundedCard(tk.Canvas):
    """Elevated rounded card container hosting an inner tk.Frame (.body)."""

    def __init__(
        self,
        master,
        radius: int = 14,
        padx: int = 10,
        pady: int = 8,
        bg_outer: str = "#11131d",
        fill: str = "#1a1d2c",
        outline: str = "#2b314a",
        border_width: int = 1,
        **kwargs,
    ):
        super().__init__(master, bg=bg_outer, highlightthickness=0, bd=0, **kwargs)
        self.radius = radius
        self.pad_x = padx
        self.pad_y = pady
        self.fill_color = fill
        self.outline_color = outline
        self.border_width = border_width

        self.body = tk.Frame(self, bg=fill, bd=0, highlightthickness=0)
        self._win_id = self.create_window(padx, pady, window=self.body, anchor="nw")

        self.bind("<Configure>", self._on_canvas_configure)
        self.body.bind("<Configure>", self._on_body_configure)

    def apply_style(self, bg_outer: str, fill: str, outline: str) -> None:
        self.fill_color = fill
        self.outline_color = outline
        self.configure(bg=bg_outer)
        self.body.configure(bg=fill)
        self._redraw()

    def _on_body_configure(self, _event=None) -> None:
        req_h = self.body.winfo_reqheight() + self.pad_y * 2
        if int(self.cget("height")) != req_h:
            self.configure(height=req_h)
        self._redraw()

    def _on_canvas_configure(self, event) -> None:
        inner_w = max(1, event.width - self.pad_x * 2)
        inner_h = max(1, event.height - self.pad_y * 2)
        self.itemconfigure(self._win_id, width=inner_w, height=inner_h)
        self._redraw()

    def _redraw(self) -> None:
        self.delete("card_bg")
        w = max(4, self.winfo_width())
        h = max(4, self.winfo_height())
        if w <= 4 or h <= 4:
            return
        draw_rounded_rect(
            self,
            1,
            1,
            w - 2,
            h - 2,
            radius=self.radius,
            fill=self.fill_color,
            outline=self.outline_color,
            width=self.border_width,
            tags="card_bg",
        )
        self.tag_lower("card_bg")


class RoundedButton(tk.Canvas):
    """Sleek pill / rounded-rectangle button with hover highlight & click feedback."""

    def __init__(
        self,
        master,
        text: str,
        command: Optional[Callable[[], None]] = None,
        variant: str = "secondary",
        radius: int = 11,
        padx: int = 12,
        pady: int = 5,
        font_spec=("DejaVu Sans", 9),
        bg_outer: str = "#1a1d2c",
    ):
        self._font = tkfont.Font(font=font_spec)
        text_w = self._font.measure(text)
        text_h = self._font.metrics("linespace")
        w = text_w + padx * 2
        h = text_h + pady * 2

        super().__init__(
            master,
            width=w,
            height=h,
            bg=bg_outer,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.text = text
        self.command = command
        self.variant = variant
        self.radius = radius
        self.pad_x = padx
        self.pad_y = pady
        self._hovered = False
        self._pressed = False

        self.fill_normal = "#24293e"
        self.fill_hover = "#313854"
        self.fg_color = "#cbd5e1"
        self.border_color = "#2b314a"

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._redraw()

    def set_text(self, text: str) -> None:
        self.text = text
        w = self._font.measure(text) + self.pad_x * 2
        h = self._font.metrics("linespace") + self.pad_y * 2
        self.configure(width=w, height=h)
        self._redraw()

    def apply_theme(self, theme: Dict[str, str], bg_outer: Optional[str] = None) -> None:
        outer = bg_outer or theme["card_bg"]
        self.configure(bg=outer)
        if self.variant == "accent":
            self.fill_normal = theme["accent"]
            self.fill_hover = theme.get("accent_hover", theme["accent"])
            self.fg_color = theme["accent_fg"]
            self.border_color = theme["accent"]
        elif self.variant == "ghost":
            self.fill_normal = outer
            self.fill_hover = theme["toolbar_hover"]
            self.fg_color = theme["chrome_fg"]
            self.border_color = outer
        elif self.variant == "danger":
            self.fill_normal = "#be123c"
            self.fill_hover = "#e11d48"
            self.fg_color = "#ffffff"
            self.border_color = "#be123c"
        else:
            self.fill_normal = theme["pill_bg"]
            self.fill_hover = theme.get("pill_hover", theme["toolbar_hover"])
            self.fg_color = theme["pill_fg"]
            self.border_color = theme["card_border"]
        self._redraw()

    def _on_enter(self, _event=None) -> None:
        self._hovered = True
        self._redraw()

    def _on_leave(self, _event=None) -> None:
        self._hovered = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _event=None) -> None:
        self._pressed = True
        self._redraw()

    def _on_release(self, event) -> None:
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        if was_pressed and 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            if self.command:
                self.command()

    def _redraw(self) -> None:
        self.delete("all")
        w = int(self.cget("width"))
        h = int(self.cget("height"))
        fill = self.fill_hover if self._hovered else self.fill_normal
        outline = self.fill_hover if self._hovered else self.border_color
        draw_rounded_rect(
            self,
            1,
            1,
            w - 2,
            h - 2,
            radius=self.radius,
            fill=fill,
            outline=outline,
            width=1,
        )
        y_offset = 1 if self._pressed else 0
        self.create_text(
            w / 2.0,
            h / 2.0 + y_offset,
            text=self.text,
            fill=self.fg_color,
            font=self._font,
        )


class RoundedTabPill(tk.Canvas):
    """Rounded document tab pill with active indicator, hover highlight, and close button."""

    def __init__(
        self,
        master,
        title: str,
        is_active: bool,
        theme: Dict[str, str],
        on_select: Callable[[], None],
        on_close: Callable[[], None],
    ):
        font_spec = ("DejaVu Sans", 9, "bold" if is_active else "normal")
        self._font = tkfont.Font(font=font_spec)
        self._close_font = tkfont.Font(font=("DejaVu Sans", 9, "bold"))
        text_w = self._font.measure(title)
        close_w = 18
        pad_x = 12
        h = 30
        w = pad_x + text_w + 8 + close_w + 8

        super().__init__(
            master,
            width=w,
            height=h,
            bg=theme["shell_bg"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.title = title
        self.is_active = is_active
        self.theme = theme
        self.on_select = on_select
        self.on_close = on_close
        self.pad_x = pad_x
        self._close_x1 = w - close_w - 8
        self._hovered = False
        self._close_hovered = False

        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Motion>", self._on_motion)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Button-2>", lambda e: self.on_close())
        self._redraw()

    def _set_hover(self, val: bool) -> None:
        self._hovered = val
        if not val:
            self._close_hovered = False
        self._redraw()

    def _on_motion(self, event) -> None:
        in_close = event.x >= self._close_x1
        if in_close != self._close_hovered:
            self._close_hovered = in_close
            self._redraw()

    def _on_click(self, event) -> None:
        if event.x >= self._close_x1:
            self.on_close()
        else:
            self.on_select()

    def _redraw(self) -> None:
        self.delete("all")
        w = int(self.cget("width"))
        h = int(self.cget("height"))
        t = self.theme

        if self.is_active:
            bg = t["tab_active_bg"]
            fg = t["tab_active_fg"]
            outline = t["accent"]
        else:
            bg = t["pill_hover"] if self._hovered else t["tab_bg"]
            fg = t["tab_active_fg"] if self._hovered else t["tab_fg"]
            outline = t["card_border"]

        draw_rounded_rect(self, 1, 1, w - 2, h - 2, radius=11, fill=bg, outline=outline, width=1)

        if self.is_active:
            draw_rounded_rect(
                self,
                12,
                h - 5,
                w - 12,
                h - 3,
                radius=2,
                fill=t["accent"],
                outline="",
            )

        self.create_text(
            self.pad_x,
            h / 2.0 - (1 if self.is_active else 0),
            anchor="w",
            text=self.title,
            fill=fg,
            font=self._font,
        )

        cx = w - 16
        cy = h / 2.0 - (1 if self.is_active else 0)
        if self._close_hovered:
            self.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill="#f43f5e", outline="")
            close_fg = "#ffffff"
        else:
            close_fg = fg
        self.create_text(cx, cy, text="×", fill=close_fg, font=self._close_font)


class RoundedBadge(tk.Canvas):
    """Interactive rounded status-bar pill badge."""

    def __init__(
        self,
        master,
        text: str = "",
        command: Optional[Callable[[], None]] = None,
        radius: int = 10,
        padx: int = 10,
        pady: int = 3,
    ):
        self._font = tkfont.Font(font=("DejaVu Sans", 8, "bold"))
        w = max(44, self._font.measure(text) + padx * 2)
        h = self._font.metrics("linespace") + pady * 2

        super().__init__(
            master,
            width=w,
            height=h,
            highlightthickness=0,
            bd=0,
            cursor="hand2" if command else "",
        )
        self.text = text
        self.command = command
        self.radius = radius
        self.pad_x = padx
        self.pad_y = pady
        self.bg_pill = "#24293e"
        self.bg_hover = "#313854"
        self.fg_pill = "#cbd5e1"
        self.border_pill = "#2b314a"
        self._hovered = False

        if command:
            self.bind("<Enter>", lambda e: self._set_hover(True))
            self.bind("<Leave>", lambda e: self._set_hover(False))
            self.bind("<Button-1>", lambda e: command())

    def _set_hover(self, val: bool) -> None:
        self._hovered = val
        self._redraw()

    def set_text(self, text: str) -> None:
        self.text = text
        w = max(44, self._font.measure(text) + self.pad_x * 2)
        h = self._font.metrics("linespace") + self.pad_y * 2
        self.configure(width=w, height=h)
        self._redraw()

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.configure(bg=theme["card_bg"])
        self.bg_pill = theme["pill_bg"]
        self.bg_hover = theme.get("pill_hover", theme["toolbar_hover"])
        self.fg_pill = theme["pill_fg"]
        self.border_pill = theme["card_border"]
        self._redraw()

    def _redraw(self) -> None:
        self.delete("all")
        w = int(self.cget("width"))
        h = int(self.cget("height"))
        fill = self.bg_hover if self._hovered else self.bg_pill
        draw_rounded_rect(
            self,
            1,
            1,
            w - 2,
            h - 2,
            radius=self.radius,
            fill=fill,
            outline=self.border_pill,
            width=1,
        )
        self.create_text(w / 2.0, h / 2.0, text=self.text, fill=self.fg_pill, font=self._font)


class RoundedEntry(tk.Canvas):
    """Rounded capsule text input wrapping a native tk.Entry."""

    def __init__(
        self,
        master,
        textvariable: Optional[tk.StringVar] = None,
        width_chars: int = 20,
        radius: int = 10,
        font_spec=("DejaVu Sans", 9),
    ):
        self._font = tkfont.Font(font=font_spec)
        px_w = max(90, width_chars * 8 + 20)
        px_h = self._font.metrics("linespace") + 12

        super().__init__(master, width=px_w, height=px_h, highlightthickness=0, bd=0)
        self.radius = radius
        self.fill_color = "#12141f"
        self.border_normal = "#323956"
        self.border_focus = "#7aa2f7"
        self._focused = False

        self.entry = tk.Entry(
            self,
            textvariable=textvariable,
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=font_spec,
        )
        self._win_id = self.create_window(10, px_h // 2, window=self.entry, anchor="w", width=px_w - 20)

        self.entry.bind("<FocusIn>", lambda e: self._set_focus(True))
        self.entry.bind("<FocusOut>", lambda e: self._set_focus(False))
        self.bind("<Button-1>", lambda e: self.entry.focus_set())
        self._redraw()

    def _set_focus(self, val: bool) -> None:
        self._focused = val
        self._redraw()

    def apply_theme(self, theme: Dict[str, str], bg_outer: Optional[str] = None) -> None:
        self.configure(bg=bg_outer or theme["card_bg"])
        self.fill_color = theme.get("input_bg", theme["bg"])
        self.border_normal = theme.get("input_border", theme["border"])
        self.border_focus = theme["accent"]
        self.entry.configure(
            bg=self.fill_color,
            fg=theme["fg"],
            insertbackground=theme["cursor"],
            selectbackground=theme["select_bg"],
            selectforeground=theme["select_fg"],
        )
        self._redraw()

    def _redraw(self) -> None:
        self.delete("entry_bg")
        w = int(self.cget("width"))
        h = int(self.cget("height"))
        outline = self.border_focus if self._focused else self.border_normal
        draw_rounded_rect(
            self,
            1,
            1,
            w - 2,
            h - 2,
            radius=self.radius,
            fill=self.fill_color,
            outline=outline,
            width=1,
            tags="entry_bg",
        )
        self.tag_lower("entry_bg")


class SleekScrollbar(tk.Canvas):
    """Slim, modern rounded-pill scrollbar for tk.Text."""

    def __init__(self, master, command: Callable, width: int = 10):
        super().__init__(master, width=width, highlightthickness=0, bd=0, cursor="hand2")
        self.command = command
        self.lo = 0.0
        self.hi = 1.0
        self.thumb_color = "#3b4261"
        self.thumb_hover = "#7aa2f7"
        self.track_color = "#161824"
        self._hovered = False
        self._dragging = False
        self._drag_offset = 0.0

        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_dragging", False))
        self.bind("<Configure>", lambda e: self._redraw())

    def set(self, lo: str, hi: str) -> None:
        self.lo = float(lo)
        self.hi = float(hi)
        self._redraw()

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.track_color = theme["bg"]
        self.thumb_color = theme["card_border"]
        self.thumb_hover = theme["accent"]
        self.configure(bg=self.track_color)
        self._redraw()

    def _set_hover(self, state: bool) -> None:
        self._hovered = state
        self._redraw()

    def _on_press(self, event) -> None:
        h = max(1, self.winfo_height())
        y1 = self.lo * h
        y2 = self.hi * h
        if y1 <= event.y <= y2:
            self._dragging = True
            self._drag_offset = event.y - y1
        else:
            span = self.hi - self.lo
            new_lo = max(0.0, min(1.0 - span, (event.y / h) - span / 2.0))
            self.command("moveto", new_lo)

    def _on_drag(self, event) -> None:
        if not self._dragging:
            return
        h = max(1, self.winfo_height())
        span = self.hi - self.lo
        new_lo = max(0.0, min(1.0 - span, (event.y - self._drag_offset) / h))
        self.command("moveto", new_lo)

    def _redraw(self) -> None:
        self.delete("all")
        w = max(6, self.winfo_width())
        h = max(10, self.winfo_height())
        if self.hi - self.lo >= 0.999:
            return
        y1 = max(4, self.lo * h + 3)
        y2 = min(h - 4, max(y1 + 24, self.hi * h - 3))
        fill = self.thumb_hover if (self._hovered or self._dragging) else self.thumb_color
        draw_rounded_rect(self, 2, y1, w - 2, y2, radius=4, fill=fill, outline="")


class SleekTitleBar(tk.Frame):
    """Unified rounded titlebar with inline menu pills, window drag, and window controls."""

    def __init__(
        self,
        master: tk.Tk,
        app_title: str,
        menus: Dict[str, tk.Menu],
        on_minimize: Callable[[], None],
        on_toggle_max: Callable[[], None],
        on_close: Callable[[], None],
        icon_image: Optional[tk.PhotoImage] = None,
    ):
        super().__init__(master, height=40, padx=10, pady=4)
        self.root_win = master
        self.menus = menus
        self._drag_x = 0
        self._drag_y = 0
        self.menu_buttons: List[RoundedButton] = []
        self.icon_lbl: Optional[tk.Label] = None

        if icon_image is not None:
            self.icon_lbl = tk.Label(self, image=icon_image, bd=0)
            self.icon_lbl.pack(side="left", padx=(2, 6))

        self.brand_lbl = tk.Label(self, text=app_title, font=("DejaVu Sans", 10, "bold"))
        self.brand_lbl.pack(side="left", padx=(0, 8))

        for label, menu in menus.items():
            btn = RoundedButton(
                self,
                text=label,
                variant="ghost",
                radius=9,
                padx=8,
                pady=3,
                font_spec=("DejaVu Sans", 9),
            )
            btn.command = lambda b=btn, m=menu: self._open_menu(b, m)
            btn.pack(side="left", padx=1)
            self.menu_buttons.append(btn)

        self.doc_title_lbl = tk.Label(self, text="Untitled", font=("DejaVu Sans", 9))
        self.doc_title_lbl.pack(side="left", fill="x", expand=True)

        self.close_btn = RoundedButton(
            self, text="✕", command=on_close, variant="danger", radius=9, padx=9, pady=3
        )
        self.close_btn.pack(side="right", padx=(3, 0))

        self.max_btn = RoundedButton(
            self, text="□", command=on_toggle_max, variant="secondary", radius=9, padx=9, pady=3
        )
        self.max_btn.pack(side="right", padx=3)

        self.min_btn = RoundedButton(
            self, text="—", command=on_minimize, variant="secondary", radius=9, padx=9, pady=3
        )
        self.min_btn.pack(side="right", padx=3)

        for drag_widget in (self, self.brand_lbl, self.doc_title_lbl):
            drag_widget.bind("<ButtonPress-1>", self._start_drag)
            drag_widget.bind("<B1-Motion>", self._on_drag)
            drag_widget.bind("<Double-Button-1>", lambda e: on_toggle_max())

    def _open_menu(self, btn: RoundedButton, menu: tk.Menu) -> None:
        x = btn.winfo_rootx()
        y = btn.winfo_rooty() + btn.winfo_height() + 4
        menu.tk_popup(x, y)

    def _start_drag(self, event) -> None:
        self._drag_x = event.x_root - self.root_win.winfo_x()
        self._drag_y = event.y_root - self.root_win.winfo_y()

    def _on_drag(self, event) -> None:
        self.root_win.geometry(f"+{event.x_root - self._drag_x}+{event.y_root - self._drag_y}")

    def set_document_title(self, title: str) -> None:
        self.doc_title_lbl.config(text=title)

    def apply_theme(self, theme: Dict[str, str]) -> None:
        bg = theme["shell_bg"]
        self.configure(bg=bg)
        if self.icon_lbl is not None:
            self.icon_lbl.configure(bg=bg)
        self.brand_lbl.configure(bg=bg, fg=theme["accent"])
        self.doc_title_lbl.configure(bg=bg, fg=theme["tab_fg"])
        for btn in self.menu_buttons:
            btn.apply_theme(theme, bg_outer=bg)
        self.min_btn.apply_theme(theme, bg_outer=bg)
        self.max_btn.apply_theme(theme, bg_outer=bg)
        self.close_btn.apply_theme(theme, bg_outer=bg)


class WindowResizeGrip(tk.Canvas):
    """Subtle bottom-right rounded resize handle for frameless/custom-chrome windows."""

    def __init__(self, master: tk.Tk, size: int = 16):
        super().__init__(master, width=size, height=size, highlightthickness=0, bd=0, cursor="bottom_right_corner")
        self.root_win = master
        self.dot_color = "#565f89"
        self._sx = 0
        self._sy = 0
        self._sw = 1040
        self._sh = 680
        self.bind("<ButtonPress-1>", self._start)
        self.bind("<B1-Motion>", self._resize)
        self._redraw()

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.configure(bg=theme["card_bg"])
        self.dot_color = theme["gutter_fg"]
        self._redraw()

    def _start(self, event) -> None:
        self._sx = event.x_root
        self._sy = event.y_root
        self._sw = self.root_win.winfo_width()
        self._sh = self.root_win.winfo_height()

    def _resize(self, event) -> None:
        nw = max(720, self._sw + (event.x_root - self._sx))
        nh = max(460, self._sh + (event.y_root - self._sy))
        self.root_win.geometry(f"{nw}x{nh}")

    def _redraw(self) -> None:
        self.delete("all")
        for dx, dy in [(11, 5), (8, 8), (11, 8), (5, 11), (8, 11), (11, 11)]:
            self.create_oval(dx, dy, dx + 2, dy + 2, fill=self.dot_color, outline="")


class LineNumberCanvas(tk.Canvas):
    """Synchronized line-number gutter with a rounded pill highlight on the active line."""

    def __init__(self, master, text_widget: tk.Text, **kwargs):
        super().__init__(master, width=52, highlightthickness=0, bd=0, **kwargs)
        self.text_widget = text_widget
        self.fg_color = "#64748b"
        self.active_bg_color = "#23283d"
        self.active_fg_color = "#e2e8f0"
        self.bind("<Button-1>", self._on_click)

    def set_colors(self, bg: str, fg: str, active_fg: str, active_bg: str = "#23283d") -> None:
        self.configure(bg=bg)
        self.fg_color = fg
        self.active_fg_color = active_fg
        self.active_bg_color = active_bg
        self.redraw()

    def _on_click(self, event) -> None:
        index = self.text_widget.index(f"@0,{event.y}")
        line = index.split(".")[0]
        self.text_widget.tag_remove("sel", "1.0", tk.END)
        self.text_widget.tag_add("sel", f"{line}.0", f"{int(line) + 1}.0")
        self.text_widget.mark_set("insert", f"{line}.0")
        self.text_widget.focus_set()

    def redraw(self, *args) -> None:
        self.delete("all")
        try:
            cur_line = self.text_widget.index("insert").split(".")[0]
        except Exception:
            cur_line = "1"

        i = self.text_widget.index("@0,0")
        max_digits = 3
        w = max(48, self.winfo_width())
        while True:
            dline = self.text_widget.dlineinfo(i)
            if dline is None:
                break
            y = dline[1]
            lh = dline[3]
            linenum = str(i).split(".")[0]
            max_digits = max(max_digits, len(linenum))
            is_active = linenum == cur_line
            if is_active:
                draw_rounded_rect(
                    self,
                    6,
                    y,
                    w - 6,
                    y + lh,
                    radius=7,
                    fill=self.active_bg_color,
                    outline="",
                )
            self.create_text(
                w - 12,
                y + 1,
                anchor="ne",
                text=linenum,
                fill=self.active_fg_color if is_active else self.fg_color,
                font=("DejaVu Sans Mono", 10, "bold" if is_active else "normal"),
            )
            i = self.text_widget.index(f"{i}+1line")

        desired_width = max(48, max_digits * 10 + 22)
        if self.winfo_width() != desired_width:
            self.configure(width=desired_width)


class EmbeddedTableWidget(tk.Frame):
    """Interactive editable RTF/HTML table embedded inside tk.Text."""

    def __init__(
        self,
        master,
        rows_data: List[List[str]],
        theme: Dict[str, str],
        on_change: Optional[Callable[[], None]] = None,
        on_copy_rtf: Optional[Callable[["EmbeddedTableWidget"], None]] = None,
        on_delete: Optional[Callable[["EmbeddedTableWidget"], None]] = None,
    ):
        super().__init__(master, bg=theme["table_border"], padx=2, pady=2)
        self.theme = theme
        self.on_change = on_change
        self.on_copy_rtf = on_copy_rtf
        self.on_delete = on_delete
        self.cells: List[List[tk.Entry]] = []

        if not rows_data:
            rows_data = [["Header 1", "Header 2"], ["Cell 1", "Cell 2"]]
        cols = max(len(r) for r in rows_data)
        self.grid_data = [
            [r[c] if c < len(r) else "" for c in range(cols)] for r in rows_data
        ]
        self._build_grid()

    def _build_grid(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.cells = []

        for r_idx, row in enumerate(self.grid_data):
            row_widgets: List[tk.Entry] = []
            is_header = r_idx == 0
            bg = self.theme["table_header_bg"] if is_header else self.theme["table_cell_bg"]
            fg = self.theme["table_header_fg"] if is_header else self.theme["table_cell_fg"]
            font = ("DejaVu Sans", 10, "bold" if is_header else "normal")

            for c_idx, val in enumerate(row):
                entry = tk.Entry(
                    self,
                    width=18,
                    bg=bg,
                    fg=fg,
                    insertbackground=fg,
                    relief="flat",
                    font=font,
                    bd=5,
                )
                entry.insert(0, val)
                entry.grid(row=r_idx, column=c_idx, padx=1, pady=1, sticky="nsew")
                entry.bind("<KeyRelease>", lambda e: self._notify_change())
                entry.bind("<Button-3>", self._show_context_menu)
                row_widgets.append(entry)
            self.cells.append(row_widgets)

    def _notify_change(self) -> None:
        self.sync_data()
        if self.on_change:
            self.on_change()

    def sync_data(self) -> List[List[str]]:
        self.grid_data = [[cell.get() for cell in row] for row in self.cells]
        return self.grid_data

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.sync_data()
        self.theme = theme
        self.configure(bg=theme["table_border"])
        self._build_grid()

    def add_row(self) -> None:
        self.sync_data()
        cols = len(self.grid_data[0]) if self.grid_data else 2
        self.grid_data.append(["" for _ in range(cols)])
        self._build_grid()
        self._notify_change()

    def delete_last_row(self) -> None:
        self.sync_data()
        if len(self.grid_data) > 1:
            self.grid_data.pop()
            self._build_grid()
            self._notify_change()

    def add_column(self) -> None:
        self.sync_data()
        for idx, row in enumerate(self.grid_data):
            row.append(f"Col {len(row) + 1}" if idx == 0 else "")
        self._build_grid()
        self._notify_change()

    def delete_last_column(self) -> None:
        self.sync_data()
        if self.grid_data and len(self.grid_data[0]) > 1:
            for row in self.grid_data:
                row.pop()
            self._build_grid()
            self._notify_change()

    def _show_context_menu(self, event) -> None:
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Add Row", command=self.add_row)
        menu.add_command(label="Remove Bottom Row", command=self.delete_last_row)
        menu.add_separator()
        menu.add_command(label="Add Column", command=self.add_column)
        menu.add_command(label="Remove Right Column", command=self.delete_last_column)
        menu.add_separator()
        if self.on_copy_rtf:
            menu.add_command(label="Copy Table as RTF", command=lambda: self.on_copy_rtf(self))
        if self.on_delete:
            menu.add_command(label="Delete Table", command=lambda: self.on_delete(self))
        menu.tk_popup(event.x_root, event.y_root)


class ToastNotification(RoundedCard):
    """Floating rounded bottom-right toast banner for due text reminders."""

    def __init__(
        self,
        master,
        reminder: TextReminder,
        theme: Dict[str, str],
        on_jump: Callable[[TextReminder], None],
        on_snooze: Callable[[TextReminder], None],
    ):
        super().__init__(
            master,
            radius=16,
            padx=14,
            pady=12,
            bg_outer=theme["shell_bg"],
            fill=theme["card_bg"],
            outline=theme["accent"],
            border_width=2,
            width=340,
            height=130,
        )
        tk.Label(
            self.body,
            text="⏰ Timed Text Notification",
            bg=theme["card_bg"],
            fg=theme["accent"],
            font=("DejaVu Sans", 10, "bold"),
            anchor="w",
        ).pack(fill="x")

        if reminder.note:
            tk.Label(
                self.body,
                text=reminder.note,
                bg=theme["card_bg"],
                fg=theme["fg"],
                font=("DejaVu Sans", 9, "bold"),
                anchor="w",
                wraplength=300,
                justify="left",
            ).pack(fill="x", pady=(3, 0))

        tk.Label(
            self.body,
            text=f"“{reminder.snippet}”",
            bg=theme["card_bg"],
            fg=theme["chrome_fg"],
            font=("DejaVu Sans Mono", 9),
            anchor="w",
            wraplength=300,
            justify="left",
        ).pack(fill="x", pady=(4, 10))

        btn_row = tk.Frame(self.body, bg=theme["card_bg"])
        btn_row.pack(fill="x")

        jump_btn = RoundedButton(
            btn_row,
            text="Jump to Text",
            command=lambda: (on_jump(reminder), self.destroy()),
            variant="accent",
            radius=10,
            padx=10,
            pady=3,
            font_spec=("DejaVu Sans", 8, "bold"),
        )
        jump_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        jump_btn.pack(side="left", padx=(0, 6))

        snooze_btn = RoundedButton(
            btn_row,
            text="Snooze 5m",
            command=lambda: (on_snooze(reminder), self.destroy()),
            variant="secondary",
            radius=10,
            padx=10,
            pady=3,
            font_spec=("DejaVu Sans", 8),
        )
        snooze_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        snooze_btn.pack(side="left", padx=(0, 6))

        dismiss_btn = RoundedButton(
            btn_row,
            text="Dismiss",
            command=self.destroy,
            variant="secondary",
            radius=10,
            padx=10,
            pady=3,
            font_spec=("DejaVu Sans", 8),
        )
        dismiss_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        dismiss_btn.pack(side="right")

        self.place(relx=1.0, rely=1.0, x=-22, y=-58, anchor="se")
        self.after(20000, lambda: self.destroy() if self.winfo_exists() else None)


class ScheduleReminderDialog(tk.Toplevel):
    """Rounded modal dialog to schedule a timed notification on highlighted text."""

    BADGE_COLORS = [
        ("Amber Gold", "#f59e0b"),
        ("Coral Rose", "#f43f5e"),
        ("Sky Cyan", "#06b6d4"),
        ("Mint Emerald", "#10b981"),
    ]

    def __init__(
        self,
        master,
        snippet: str,
        theme: Dict[str, str],
        on_confirm: Callable[[datetime, str, str], None],
    ):
        super().__init__(master)
        self.title("Schedule Timed Notification")
        self.configure(bg=theme["shell_bg"], padx=14, pady=14)
        self.resizable(False, False)
        self.transient(master)
        self.on_confirm = on_confirm

        card = RoundedCard(
            self,
            radius=16,
            padx=18,
            pady=16,
            bg_outer=theme["shell_bg"],
            fill=theme["card_bg"],
            outline=theme["card_border"],
            width=430,
            height=330,
        )
        card.pack(fill="both", expand=True)
        root = card.body

        default_dt = datetime.now() + timedelta(minutes=5)
        self.date_var = tk.StringVar(value=default_dt.strftime("%Y-%m-%d"))
        self.time_var = tk.StringVar(value=default_dt.strftime("%H:%M:%S"))
        self.note_var = tk.StringVar(value="")
        self.color_var = tk.StringVar(value=self.BADGE_COLORS[0][1])

        tk.Label(
            root,
            text="⏰ Set Notification for Highlighted Text",
            bg=theme["card_bg"],
            fg=theme["accent"],
            font=("DejaVu Sans", 12, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        preview = snippet.strip().replace("\n", " ")
        if len(preview) > 90:
            preview = preview[:87] + "..."
        tk.Label(
            root,
            text=f"Selected text: “{preview}”",
            bg=theme["pill_bg"],
            fg=theme["fg"],
            font=("DejaVu Sans Mono", 9),
            padx=10,
            pady=6,
            wraplength=380,
            justify="left",
        ).pack(fill="x", pady=(0, 10))

        preset_frame = tk.Frame(root, bg=theme["card_bg"])
        preset_frame.pack(fill="x", pady=(0, 10))
        tk.Label(
            preset_frame,
            text="Quick Presets:",
            bg=theme["card_bg"],
            fg=theme["chrome_fg"],
            font=("DejaVu Sans", 9),
        ).pack(side="left", padx=(0, 8))

        for label, mins in [("+1m", 1), ("+5m", 5), ("+15m", 15), ("+1h", 60)]:
            pbtn = RoundedButton(
                preset_frame,
                text=label,
                command=lambda m=mins: self._apply_preset(m),
                variant="secondary",
                radius=9,
                padx=9,
                pady=3,
                font_spec=("DejaVu Sans", 8, "bold"),
            )
            pbtn.apply_theme(theme, bg_outer=theme["card_bg"])
            pbtn.pack(side="left", padx=3)

        dt_frame = tk.Frame(root, bg=theme["card_bg"])
        dt_frame.pack(fill="x", pady=4)
        tk.Label(
            dt_frame,
            text="Date (YYYY-MM-DD):",
            bg=theme["card_bg"],
            fg=theme["chrome_fg"],
            width=18,
            anchor="w",
        ).pack(side="left")
        date_box = RoundedEntry(dt_frame, textvariable=self.date_var, width_chars=16)
        date_box.apply_theme(theme, bg_outer=theme["card_bg"])
        date_box.pack(side="left")

        tm_frame = tk.Frame(root, bg=theme["card_bg"])
        tm_frame.pack(fill="x", pady=4)
        tk.Label(
            tm_frame,
            text="Time (HH:MM:SS):",
            bg=theme["card_bg"],
            fg=theme["chrome_fg"],
            width=18,
            anchor="w",
        ).pack(side="left")
        time_box = RoundedEntry(tm_frame, textvariable=self.time_var, width_chars=16)
        time_box.apply_theme(theme, bg_outer=theme["card_bg"])
        time_box.pack(side="left")

        note_frame = tk.Frame(root, bg=theme["card_bg"])
        note_frame.pack(fill="x", pady=4)
        tk.Label(
            note_frame,
            text="Reminder Note:",
            bg=theme["card_bg"],
            fg=theme["chrome_fg"],
            width=18,
            anchor="w",
        ).pack(side="left")
        note_box = RoundedEntry(note_frame, textvariable=self.note_var, width_chars=24)
        note_box.apply_theme(theme, bg_outer=theme["card_bg"])
        note_box.pack(side="left")

        color_frame = tk.Frame(root, bg=theme["card_bg"])
        color_frame.pack(fill="x", pady=6)
        tk.Label(
            color_frame,
            text="Highlight Color:",
            bg=theme["card_bg"],
            fg=theme["chrome_fg"],
            width=18,
            anchor="w",
        ).pack(side="left")
        for cname, chex in self.BADGE_COLORS:
            tk.Radiobutton(
                color_frame,
                text=cname.split()[0],
                variable=self.color_var,
                value=chex,
                bg=theme["card_bg"],
                fg=chex,
                selectcolor=theme["bg"],
                activebackground=theme["card_bg"],
            ).pack(side="left", padx=3)

        self.err_label = tk.Label(
            root, text="", bg=theme["card_bg"], fg="#f43f5e", font=("DejaVu Sans", 9)
        )
        self.err_label.pack(anchor="w")

        btns = tk.Frame(root, bg=theme["card_bg"])
        btns.pack(fill="x", pady=(10, 0))
        sub_btn = RoundedButton(
            btns,
            text="Schedule Notification",
            command=self._submit,
            variant="accent",
            radius=11,
            padx=14,
            pady=5,
            font_spec=("DejaVu Sans", 9, "bold"),
        )
        sub_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        sub_btn.pack(side="right", padx=(6, 0))

        cancel_btn = RoundedButton(
            btns,
            text="Cancel",
            command=self.destroy,
            variant="secondary",
            radius=11,
            padx=12,
            pady=5,
            font_spec=("DejaVu Sans", 9),
        )
        cancel_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        cancel_btn.pack(side="right")

        self.update_idletasks()
        x = master.winfo_x() + (master.winfo_width() - self.winfo_width()) // 2
        y = master.winfo_y() + (master.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.grab_set()

    def _apply_preset(self, minutes: int) -> None:
        target = datetime.now() + timedelta(minutes=minutes)
        self.date_var.set(target.strftime("%Y-%m-%d"))
        self.time_var.set(target.strftime("%H:%M:%S"))

    def _submit(self) -> None:
        raw = f"{self.date_var.get().strip()} {self.time_var.get().strip()}"
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                dt = datetime.strptime(raw, fmt)
                self.on_confirm(dt, self.note_var.get(), self.color_var.get())
                self.destroy()
                return
            except ValueError:
                continue
        self.err_label.config(text="Invalid format. Use YYYY-MM-DD and HH:MM:SS.")


class RemindersManagerDialog(tk.Toplevel):
    """Rounded dialog listing all scheduled, fired, and snoozed text reminders."""

    def __init__(
        self,
        master,
        manager: ReminderManager,
        theme: Dict[str, str],
        on_jump: Callable[[TextReminder], None],
        on_refresh_status: Callable[[], None],
    ):
        super().__init__(master)
        self.title("VibePad — Timed Text Notifications")
        self.geometry("650x410")
        self.configure(bg=theme["shell_bg"], padx=14, pady=14)
        self.transient(master)
        self.manager = manager
        self.theme = theme
        self.on_jump = on_jump
        self.on_refresh_status = on_refresh_status

        card = RoundedCard(
            self,
            radius=16,
            padx=16,
            pady=14,
            bg_outer=theme["shell_bg"],
            fill=theme["card_bg"],
            outline=theme["card_border"],
        )
        card.pack(fill="both", expand=True)
        root = card.body

        tk.Label(
            root,
            text="⏰ Scheduled Text Notifications",
            bg=theme["card_bg"],
            fg=theme["accent"],
            font=("DejaVu Sans", 12, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        self.listbox = tk.Listbox(
            root,
            bg=theme["bg"],
            fg=theme["fg"],
            selectbackground=theme["select_bg"],
            selectforeground=theme["select_fg"],
            font=("DejaVu Sans Mono", 9),
            relief="flat",
            bd=6,
            highlightthickness=1,
            highlightbackground=theme["card_border"],
        )
        self.listbox.pack(fill="both", expand=True, pady=(0, 12))

        btn_bar = tk.Frame(root, bg=theme["card_bg"])
        btn_bar.pack(fill="x")

        jump_btn = RoundedButton(
            btn_bar,
            text="Jump to Highlighted Text",
            command=self._jump_selected,
            variant="accent",
            radius=10,
            padx=12,
            pady=4,
            font_spec=("DejaVu Sans", 9, "bold"),
        )
        jump_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        jump_btn.pack(side="left", padx=(0, 6))

        snooze_btn = RoundedButton(
            btn_bar,
            text="Snooze +5m",
            command=self._snooze_selected,
            variant="secondary",
            radius=10,
            padx=10,
            pady=4,
        )
        snooze_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        snooze_btn.pack(side="left", padx=(0, 6))

        del_btn = RoundedButton(
            btn_bar,
            text="Delete",
            command=self._delete_selected,
            variant="danger",
            radius=10,
            padx=10,
            pady=4,
        )
        del_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        del_btn.pack(side="left")

        close_btn = RoundedButton(
            btn_bar,
            text="Close",
            command=self.destroy,
            variant="secondary",
            radius=10,
            padx=12,
            pady=4,
        )
        close_btn.apply_theme(theme, bg_outer=theme["card_bg"])
        close_btn.pack(side="right")

        self._populate()

    def _populate(self) -> None:
        self.listbox.delete(0, tk.END)
        for rem in self.manager.reminders:
            note_part = f" ({rem.note})" if rem.note else ""
            self.listbox.insert(
                tk.END,
                f"[{rem.status.upper():7s}] {rem.trigger_iso} | “{rem.snippet[:45]}”{note_part}",
            )

    def _selected_reminder(self) -> Optional[TextReminder]:
        sel = self.listbox.curselection()
        if not sel:
            return None
        idx = sel[0]
        if 0 <= idx < len(self.manager.reminders):
            return self.manager.reminders[idx]
        return None

    def _jump_selected(self) -> None:
        rem = self._selected_reminder()
        if rem:
            self.on_jump(rem)

    def _snooze_selected(self) -> None:
        rem = self._selected_reminder()
        if rem:
            self.manager.snooze_reminder(rem.id, 5)
            self._populate()
            self.on_refresh_status()

    def _delete_selected(self) -> None:
        rem = self._selected_reminder()
        if rem:
            self.manager.delete_reminder(rem.id)
            self._populate()
            self.on_refresh_status()
