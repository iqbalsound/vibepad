"""Cross-platform clipboard helper for Images, RTF with Tables, HTML Tables, and Text."""

import io
import os
import shutil
import subprocess
import sys
import tempfile
from typing import List, Optional
import urllib.parse

from .rtf_handler import (
    DocumentBlock,
    ParagraphBlock,
    TextRun,
    generate_rtf,
    parse_html_tables,
    parse_rtf,
)

try:
    from PIL import Image, ImageGrab  # type: ignore
    HAS_PIL = True
except ImportError:
    Image = None  # type: ignore
    ImageGrab = None  # type: ignore
    HAS_PIL = False


def get_clipboard_image_bytes() -> Optional[bytes]:
    """Return PNG bytes if an image is currently in the OS clipboard."""
    if HAS_PIL and ImageGrab is not None:
        try:
            grabbed = ImageGrab.grabclipboard()
            if grabbed is not None:
                if hasattr(grabbed, "save"):
                    buf = io.BytesIO()
                    grabbed.save(buf, format="PNG")
                    return buf.getvalue()
                if isinstance(grabbed, list):
                    for path in grabbed:
                        if os.path.isfile(path) and path.lower().endswith(
                            (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
                        ):
                            with Image.open(path) as im:
                                buf = io.BytesIO()
                                im.save(buf, format="PNG")
                                return buf.getvalue()
        except Exception:
            pass

    if sys.platform.startswith("linux"):
        if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
            try:
                types = subprocess.check_output(
                    ["wl-paste", "--list-types"], stderr=subprocess.DEVNULL, timeout=1.5
                ).decode("utf-8", errors="ignore")
                if "image/png" in types:
                    return subprocess.check_output(
                        ["wl-paste", "--type", "image/png"], stderr=subprocess.DEVNULL, timeout=2.0
                    )
            except Exception:
                pass

        if shutil.which("xclip"):
            try:
                targets = subprocess.check_output(
                    ["xclip", "-selection", "clipboard", "-t", "TARGETS", "-o"],
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                ).decode("utf-8", errors="ignore")
                if "image/png" in targets:
                    return subprocess.check_output(
                        ["xclip", "-selection", "clipboard", "-t", "image/png", "-o"],
                        stderr=subprocess.DEVNULL,
                        timeout=2.0,
                    )
            except Exception:
                pass

    if sys.platform == "win32":
        tmp_png = os.path.join(tempfile.gettempdir(), "vibepad_clip_img.png")
        ps_cmd = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$img = [System.Windows.Forms.Clipboard]::GetImage(); "
            f"if ($img -ne $null) {{ $img.Save('{tmp_png}', [System.Drawing.Imaging.ImageFormat]::Png); Write-Output 'OK' }}"
        )
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                stderr=subprocess.DEVNULL,
                timeout=3.0,
            ).decode("utf-8", errors="ignore")
            if "OK" in out and os.path.isfile(tmp_png):
                with open(tmp_png, "rb") as f:
                    data = f.read()
                os.remove(tmp_png)
                return data
        except Exception:
            pass

    return None


def get_clipboard_rich_blocks(tk_widget) -> Optional[List[DocumentBlock]]:
    """Inspect OS clipboard for RTF (with tables) or HTML tables before plain text."""
    rtf_raw: Optional[str] = None
    html_raw: Optional[str] = None

    if sys.platform.startswith("linux"):
        if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
            try:
                types = subprocess.check_output(
                    ["wl-paste", "--list-types"], stderr=subprocess.DEVNULL, timeout=1.5
                ).decode("utf-8", errors="ignore")
                if "text/rtf" in types:
                    rtf_raw = subprocess.check_output(
                        ["wl-paste", "--type", "text/rtf"], stderr=subprocess.DEVNULL, timeout=1.5
                    ).decode("utf-8", errors="replace")
                elif "text/html" in types:
                    html_raw = subprocess.check_output(
                        ["wl-paste", "--type", "text/html"], stderr=subprocess.DEVNULL, timeout=1.5
                    ).decode("utf-8", errors="replace")
            except Exception:
                pass
        elif shutil.which("xclip"):
            try:
                targets = subprocess.check_output(
                    ["xclip", "-selection", "clipboard", "-t", "TARGETS", "-o"],
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                ).decode("utf-8", errors="ignore")
                for target in ("text/rtf", "application/rtf", "Rich Text Format"):
                    if target in targets:
                        rtf_raw = subprocess.check_output(
                            ["xclip", "-selection", "clipboard", "-t", target, "-o"],
                            stderr=subprocess.DEVNULL,
                            timeout=1.5,
                        ).decode("utf-8", errors="replace")
                        break
                if not rtf_raw and "text/html" in targets:
                    html_raw = subprocess.check_output(
                        ["xclip", "-selection", "clipboard", "-t", "text/html", "-o"],
                        stderr=subprocess.DEVNULL,
                        timeout=1.5,
                    ).decode("utf-8", errors="replace")
            except Exception:
                pass

    elif sys.platform == "win32":
        ps_rtf = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "if ([System.Windows.Forms.Clipboard]::ContainsText([System.Windows.Forms.TextDataFormat]::Rtf)) { "
            "  [System.Windows.Forms.Clipboard]::GetText([System.Windows.Forms.TextDataFormat]::Rtf) "
            "}"
        )
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", ps_rtf],
                stderr=subprocess.DEVNULL,
                timeout=2.0,
            ).decode("utf-8", errors="replace")
            if "\\rtf" in out:
                rtf_raw = out
        except Exception:
            pass

    if not rtf_raw:
        try:
            clip_txt = tk_widget.clipboard_get()
            if clip_txt.lstrip().startswith("{\\rtf"):
                rtf_raw = clip_txt
            elif clip_txt.startswith("file://"):
                local_path = urllib.parse.unquote(clip_txt.strip().splitlines()[0][7:])
                if os.path.isfile(local_path) and local_path.lower().endswith(".rtf"):
                    with open(local_path, "r", encoding="utf-8", errors="replace") as f:
                        rtf_raw = f.read()
        except Exception:
            pass

    if rtf_raw and "\\rtf" in rtf_raw:
        return parse_rtf(rtf_raw)

    if html_raw and "<table" in html_raw.lower():
        tables = parse_html_tables(html_raw)
        if tables:
            return list(tables)

    return None


def set_clipboard_rich(tk_widget, plain_text: str, blocks: Optional[List[DocumentBlock]] = None) -> None:
    """Copy plain text and RTF (including tables) to the system clipboard."""
    tk_widget.clipboard_clear()
    tk_widget.clipboard_append(plain_text)

    if not blocks:
        blocks = [ParagraphBlock([TextRun(plain_text)])]
    rtf_payload = generate_rtf(blocks)

    if sys.platform.startswith("linux") and shutil.which("xclip"):
        try:
            proc = subprocess.Popen(
                ["xclip", "-selection", "clipboard", "-t", "text/rtf", "-i"],
                stdin=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            proc.communicate(input=rtf_payload.encode("utf-8"), timeout=1.5)
        except Exception:
            pass
    elif sys.platform == "win32":
        try:
            tmp_rtf = os.path.join(tempfile.gettempdir(), "vibepad_clip.rtf")
            with open(tmp_rtf, "w", encoding="utf-8") as f:
                f.write(rtf_payload)
            ps_set = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$data = New-Object System.Windows.Forms.DataObject; "
                f"$rtf = Get-Content -Raw -Encoding UTF8 '{tmp_rtf}'; "
                "$data.SetData([System.Windows.Forms.DataFormats]::Rtf, $rtf); "
                f"$data.SetText(@'\n{plain_text}\n'@); "
                "[System.Windows.Forms.Clipboard]::SetDataObject($data, $true)"
            )
            subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", ps_set],
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
