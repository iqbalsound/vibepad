"""Pure-Python RTF parser & generator with table (\trowd/\cell/\row) and image support."""

from dataclasses import dataclass, field
from html.parser import HTMLParser
import re
from typing import Dict, List, Optional, Union


@dataclass
class TextRun:
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False


@dataclass
class ParagraphBlock:
    runs: List[TextRun] = field(default_factory=list)


@dataclass
class TableBlock:
    rows: List[List[str]] = field(default_factory=list)
    has_header: bool = True


@dataclass
class ImageBlock:
    png_bytes: bytes
    width: int = 0
    height: int = 0


DocumentBlock = Union[ParagraphBlock, TableBlock, ImageBlock]


def _escape_rtf(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == "{":
            out.append("\\{")
        elif ch == "}":
            out.append("\\}")
        elif ch == "\n":
            out.append("\\par\n")
        elif ch == "\t":
            out.append("\\tab ")
        elif code > 127:
            signed = code if code < 32768 else code - 65536
            out.append(f"\\u{signed}?")
        else:
            out.append(ch)
    return "".join(out)


def generate_rtf(blocks: List[DocumentBlock]) -> str:
    """Serialize paragraphs, tables, and PNG images into valid RTF 1.x markup."""
    parts = [
        r"{\rtf1\ansi\deff0",
        r"{\fonttbl{\f0\fmodern\fcharset0 DejaVu Sans Mono;}{\f1\fswiss\fcharset0 DejaVu Sans;}}",
        r"{\colortbl;\red30\green41\blue59;\red37\green99\blue235;}",
        r"\viewkind4\uc1\pard\f1\fs22 ",
    ]

    for block in blocks:
        if isinstance(block, ParagraphBlock):
            for run in block.runs:
                if not run.text:
                    continue
                prefix = ""
                suffix = ""
                if run.bold:
                    prefix += r"\b "
                    suffix = r"\b0 " + suffix
                if run.italic:
                    prefix += r"\i "
                    suffix = r"\i0 " + suffix
                if run.underline:
                    prefix += r"\ul "
                    suffix = r"\ulnone " + suffix
                parts.append(f"{prefix}{_escape_rtf(run.text)}{suffix}")
            parts.append("\\par\n")

        elif isinstance(block, TableBlock):
            if not block.rows:
                continue
            num_cols = max(len(r) for r in block.rows)
            col_width_twips = 2200
            for r_idx, row in enumerate(block.rows):
                parts.append(r"\trowd\trgaph108\trleft-108")
                for c_idx in range(num_cols):
                    cell_right = (c_idx + 1) * col_width_twips
                    parts.append(
                        r"\clbrdrt\brdrs\brdrw10\clbrdrl\brdrs\brdrw10"
                        r"\clbrdrb\brdrs\brdrw10\clbrdrr\brdrs\brdrw10"
                        f"\\cellx{cell_right}"
                    )
                parts.append("\n")
                for c_idx in range(num_cols):
                    cell_txt = row[c_idx] if c_idx < len(row) else ""
                    escaped = _escape_rtf(cell_txt).replace("\\par\n", " ")
                    if r_idx == 0 and block.has_header:
                        parts.append(rf"\pard\intbl\b {escaped}\b0\cell ")
                    else:
                        parts.append(rf"\pard\intbl {escaped}\cell ")
                parts.append("\\row\n")
            parts.append("\\pard\\par\n")

        elif isinstance(block, ImageBlock):
            hex_data = block.png_bytes.hex()
            w_twips = (block.width or 320) * 15
            h_twips = (block.height or 200) * 15
            parts.append(
                f"{{\\pict\\pngblip\\picwgoal{w_twips}\\pichgoal{h_twips}\n{hex_data}\n}}\\par\n"
            )

    parts.append("}")
    return "".join(parts)


_SKIP_DESTINATIONS = {
    "fonttbl", "colortbl", "stylesheet", "info", "header", "footer",
    "headerl", "headerr", "footerl", "footerr", "fldinst", "datastore",
    "themedata", "colorschememapping", "latentstyles", "xmlnstbl",
}


def parse_rtf(rtf_text: str) -> List[DocumentBlock]:
    """Parse RTF 1.x content including formatted runs, tables (\trowd/\cell/\row), and \pict images."""
    if not rtf_text or "\\rtf" not in rtf_text:
        return [ParagraphBlock([TextRun(rtf_text or "")])]

    blocks: List[DocumentBlock] = []
    current_runs: List[TextRun] = []
    cur_text: List[str] = []

    bold = False
    italic = False
    underline = False
    in_table = False
    table_rows: List[List[str]] = []
    current_row: List[str] = []
    current_cell: List[str] = []

    state_stack: List[Dict[str, object]] = []
    skip_depth: Optional[int] = None
    in_pict = False
    pict_hex: List[str] = []

    def flush_run() -> None:
        nonlocal cur_text
        if cur_text:
            txt = "".join(cur_text)
            if in_table:
                current_cell.append(txt)
            else:
                current_runs.append(TextRun(txt, bold=bold, italic=italic, underline=underline))
            cur_text = []

    def flush_paragraph() -> None:
        nonlocal current_runs
        flush_run()
        if current_runs:
            blocks.append(ParagraphBlock(current_runs))
            current_runs = []

    def flush_table() -> None:
        nonlocal in_table, table_rows, current_row, current_cell
        if current_cell:
            current_row.append("".join(current_cell).strip())
            current_cell = []
        if current_row:
            table_rows.append(current_row)
            current_row = []
        if table_rows:
            blocks.append(TableBlock(rows=table_rows, has_header=True))
            table_rows = []
        in_table = False

    i = 0
    n = len(rtf_text)
    while i < n:
        ch = rtf_text[i]
        if ch == "{":
            flush_run()
            state_stack.append({
                "bold": bold,
                "italic": italic,
                "underline": underline,
                "in_pict": in_pict,
            })
            i += 1
            if i < n and rtf_text[i] == "\\":
                if i + 1 < n and rtf_text[i + 1] == "*":
                    if skip_depth is None:
                        skip_depth = len(state_stack)
                else:
                    m = re.match(r"\\([a-zA-Z]+)", rtf_text[i:])
                    if m:
                        dest = m.group(1)
                        if dest in _SKIP_DESTINATIONS and skip_depth is None:
                            skip_depth = len(state_stack)
                        elif dest == "pict":
                            in_pict = True
                            pict_hex = []
            continue

        if ch == "}":
            flush_run()
            if in_pict and pict_hex:
                raw_hex = re.sub(r"[^0-9a-fA-F]", "", "".join(pict_hex))
                if len(raw_hex) >= 16:
                    try:
                        blocks.append(ImageBlock(png_bytes=bytes.fromhex(raw_hex)))
                    except ValueError:
                        pass
                pict_hex = []
            if skip_depth is not None and len(state_stack) == skip_depth:
                skip_depth = None
            if state_stack:
                st = state_stack.pop()
                bold = bool(st["bold"])
                italic = bool(st["italic"])
                underline = bool(st["underline"])
                in_pict = bool(st["in_pict"])
            i += 1
            continue

        if skip_depth is not None:
            i += 1
            continue

        if ch == "\\":
            i += 1
            if i >= n:
                break
            nxt = rtf_text[i]
            if nxt in ("\\", "{", "}"):
                cur_text.append(nxt)
                i += 1
                continue
            if nxt == "'":
                hex_byte = rtf_text[i + 1 : i + 3]
                try:
                    cur_text.append(bytes.fromhex(hex_byte).decode("cp1252", errors="replace"))
                except ValueError:
                    pass
                i += 3
                continue
            if nxt in ("\r", "\n"):
                flush_paragraph()
                i += 1
                continue

            m = re.match(r"([a-zA-Z]+)(-?\d+)?[ ]?", rtf_text[i:])
            if not m:
                i += 1
                continue
            word = m.group(1)
            param = int(m.group(2)) if m.group(2) is not None else None
            i += m.end()

            if word == "b":
                flush_run()
                bold = param != 0
            elif word == "i":
                flush_run()
                italic = param != 0
            elif word == "ul":
                flush_run()
                underline = param != 0
            elif word == "ulnone":
                flush_run()
                underline = False
            elif word == "plain":
                flush_run()
                bold = italic = underline = False
            elif word == "pard":
                flush_run()
                if in_table and r"\intbl" not in rtf_text[i : i + 40]:
                    flush_table()
            elif word in ("trowd", "intbl"):
                flush_paragraph()
                in_table = True
            elif word == "cell":
                flush_run()
                in_table = True
                current_row.append("".join(current_cell).strip())
                current_cell = []
            elif word == "row":
                flush_run()
                if current_cell:
                    current_row.append("".join(current_cell).strip())
                    current_cell = []
                if current_row:
                    table_rows.append(current_row)
                    current_row = []
            elif word in ("par", "line"):
                if in_table:
                    cur_text.append(" ")
                else:
                    flush_paragraph()
            elif word == "tab":
                cur_text.append("\t")
            elif word == "u" and param is not None:
                code = param if param >= 0 else param + 65536
                cur_text.append(chr(code))
                if i < n and rtf_text[i] == "?":
                    i += 1
            continue

        if ch in ("\r", "\n"):
            i += 1
            continue

        if in_pict:
            pict_hex.append(ch)
        else:
            cur_text.append(ch)
        i += 1

    if in_table:
        flush_table()
    flush_paragraph()
    return blocks or [ParagraphBlock([TextRun("")])]


class _HTMLTableParser(HTMLParser):
    """Extract tables from HTML clipboard payloads."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: List[List[List[str]]] = []
        self._in_table = False
        self._in_cell = False
        self._cur_table: List[List[str]] = []
        self._cur_row: List[str] = []
        self._cur_cell: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t == "table":
            self._in_table = True
            self._cur_table = []
        elif t == "tr" and self._in_table:
            self._cur_row = []
        elif t in ("td", "th") and self._in_table:
            self._in_cell = True
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            self._in_cell = False
            self._cur_row.append("".join(self._cur_cell).strip())
        elif t == "tr" and self._in_table:
            if self._cur_row:
                self._cur_table.append(self._cur_row)
        elif t == "table" and self._in_table:
            self._in_table = False
            if self._cur_table:
                self.tables.append(self._cur_table)

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_cell.append(data)


def parse_html_tables(html_text: str) -> List[TableBlock]:
    """Parse HTML <table> fragments from clipboard into TableBlock objects."""
    parser = _HTMLTableParser()
    parser.feed(html_text)
    return [TableBlock(rows=t, has_header=True) for t in parser.tables if t]
