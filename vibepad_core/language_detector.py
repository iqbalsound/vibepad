"""Automatic detection & syntax highlighting for programming and configuration languages."""

from dataclasses import dataclass
import json
import os
import re
from typing import Dict, List, Optional, Tuple


@dataclass
class DetectionResult:
    language: str
    category: str
    confidence: str
    reason: str


EXT_MAP: Dict[str, Tuple[str, str]] = {
    ".py": ("Python", "Programming"),
    ".pyw": ("Python", "Programming"),
    ".sh": ("Bash / Shell", "Shell"),
    ".bash": ("Bash / Shell", "Shell"),
    ".zsh": ("Bash / Shell", "Shell"),
    ".ps1": ("PowerShell", "Shell"),
    ".js": ("JavaScript", "Programming"),
    ".jsx": ("JavaScript", "Programming"),
    ".ts": ("TypeScript", "Programming"),
    ".tsx": ("TypeScript", "Programming"),
    ".c": ("C / C++", "Programming"),
    ".h": ("C / C++", "Programming"),
    ".cpp": ("C / C++", "Programming"),
    ".hpp": ("C / C++", "Programming"),
    ".java": ("Java", "Programming"),
    ".go": ("Go", "Programming"),
    ".rs": ("Rust", "Programming"),
    ".rb": ("Ruby", "Programming"),
    ".php": ("PHP", "Programming"),
    ".sql": ("SQL", "Programming"),
    ".html": ("HTML", "Markup"),
    ".htm": ("HTML", "Markup"),
    ".css": ("CSS", "Markup"),
    ".xml": ("XML", "Configuration"),
    ".svg": ("XML", "Configuration"),
    ".json": ("JSON", "Configuration"),
    ".yaml": ("YAML", "Configuration"),
    ".yml": ("YAML", "Configuration"),
    ".toml": ("TOML", "Configuration"),
    ".ini": ("INI / Config", "Configuration"),
    ".cfg": ("INI / Config", "Configuration"),
    ".conf": ("INI / Config", "Configuration"),
    ".desktop": ("INI / Config", "Configuration"),
    ".service": ("INI / Config", "Configuration"),
    ".spec": ("RPM Spec", "Configuration"),
    ".env": ("Dotenv", "Configuration"),
    ".md": ("Markdown", "Markup"),
    ".markdown": ("Markdown", "Markup"),
    ".rtf": ("Rich Text (RTF)", "Markup"),
}

EXACT_FILENAME_MAP: Dict[str, Tuple[str, str]] = {
    "dockerfile": ("Dockerfile", "Configuration"),
    "makefile": ("Makefile", "Configuration"),
    "gnumakefile": ("Makefile", "Configuration"),
    "cmakelists.txt": ("CMake", "Configuration"),
    "control": ("Debian Control", "Configuration"),
    ".env": ("Dotenv", "Configuration"),
    ".gitignore": ("Gitignore", "Configuration"),
    ".bashrc": ("Bash / Shell", "Shell"),
    ".zshrc": ("Bash / Shell", "Shell"),
    "requirements.txt": ("Pip Requirements", "Configuration"),
}

ALL_LANGUAGES: List[str] = [
    "Auto-Detect",
    "Plain Text",
    "Python",
    "Bash / Shell",
    "PowerShell",
    "JavaScript",
    "TypeScript",
    "C / C++",
    "Java",
    "Go",
    "Rust",
    "SQL",
    "JSON",
    "YAML",
    "TOML",
    "INI / Config",
    "Debian Control",
    "RPM Spec",
    "Dockerfile",
    "Makefile",
    "Dotenv",
    "XML",
    "HTML",
    "CSS",
    "Markdown",
]


def detect_language(filename: Optional[str], content: str) -> DetectionResult:
    """Detect programming or configuration language from filename and/or content."""
    if filename:
        base = os.path.basename(filename).lower()
        if base in EXACT_FILENAME_MAP:
            lang, cat = EXACT_FILENAME_MAP[base]
            return DetectionResult(lang, cat, "High", f"Filename '{os.path.basename(filename)}'")
        _, ext = os.path.splitext(base)
        if ext in EXT_MAP:
            lang, cat = EXT_MAP[ext]
            return DetectionResult(lang, cat, "High", f"Extension '{ext}'")

    stripped = content.strip()
    if not stripped:
        return DetectionResult("Plain Text", "Plain Text", "Low", "Empty buffer")

    first_line = stripped.splitlines()[0].strip()

    if first_line.startswith("#!"):
        low_sb = first_line.lower()
        if "python" in low_sb:
            return DetectionResult("Python", "Programming", "High", "Python shebang")
        if any(s in low_sb for s in ("bash", "sh", "zsh")):
            return DetectionResult("Bash / Shell", "Shell", "High", "Shell shebang")
        if "node" in low_sb:
            return DetectionResult("JavaScript", "Programming", "High", "Node.js shebang")
        if "pwsh" in low_sb or "powershell" in low_sb:
            return DetectionResult("PowerShell", "Shell", "High", "PowerShell shebang")

    if (stripped.startswith("{") and stripped.endswith("}")) or (
        stripped.startswith("[") and stripped.endswith("]")
    ):
        try:
            json.loads(stripped)
            return DetectionResult("JSON", "Configuration", "High", "Valid JSON structure")
        except Exception:
            pass

    if re.search(r"<!DOCTYPE\s+html|<html\b|<div\b|<body\b", stripped, re.I):
        return DetectionResult("HTML", "Markup", "High", "HTML tags")
    if stripped.startswith("<?xml") or re.match(r"^<[A-Za-z_][\w.-]*[^>]*>.*</[A-Za-z_][\w.-]*>$", stripped, re.S):
        return DetectionResult("XML", "Configuration", "High", "XML structure")

    if re.search(r"^FROM\s+\S+", stripped, re.M) and re.search(
        r"^(RUN|COPY|ADD|WORKDIR|CMD|ENTRYPOINT)\s+", stripped, re.M
    ):
        return DetectionResult("Dockerfile", "Configuration", "High", "Dockerfile instructions")

    if re.search(r"^Package:\s+\S+", stripped, re.M) and re.search(r"^Version:\s+\S+", stripped, re.M):
        return DetectionResult("Debian Control", "Configuration", "High", "Debian control fields")

    if re.search(r"^%description\b|^%files\b|^Name:\s+\S+", stripped, re.M) and "%install" in stripped:
        return DetectionResult("RPM Spec", "Configuration", "High", "RPM spec sections")

    if re.search(r"^\[[A-Za-z0-9_.\s-]+\]\s*$", stripped, re.M):
        if re.search(r'^\s*[A-Za-z0-9_.-]+\s*=\s*["\'\[\{]', stripped, re.M):
            return DetectionResult("TOML", "Configuration", "High", "TOML table & typed assignment")
        if re.search(r"^\s*[A-Za-z0-9_.-]+\s*[:=]\s*.+$", stripped, re.M):
            return DetectionResult("INI / Config", "Configuration", "High", "INI section & keys")

    if re.search(r"^[A-Z_][A-Z0-9_]*=\S+", stripped, re.M) and not re.search(r"\b(def|func|const|let)\b", stripped):
        lines = [ln for ln in stripped.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if lines and all("=" in ln for ln in lines[:6]):
            return DetectionResult("Dotenv", "Configuration", "Medium", "KEY=VALUE environment entries")

    scores: Dict[str, Tuple[int, str]] = {
        "Python": (
            len(re.findall(r"\b(def|class|import|from|elif|except|lambda|async\s+def|None|True|False)\b", stripped)),
            "Programming",
        ),
        "Bash / Shell": (
            len(re.findall(r"\b(fi|done|esac|then|elif|export|sudo|apt|echo|chmod|grep)\b", stripped)),
            "Shell",
        ),
        "PowerShell": (
            len(re.findall(r"\b(Write-Host|Get-Content|Set-ExecutionPolicy|param|\$PSScriptRoot|\$env:)\b", stripped)),
            "Shell",
        ),
        "JavaScript": (
            len(re.findall(r"\b(const|let|var|function|console\.log|require|async|await)\b|=>", stripped)),
            "Programming",
        ),
        "TypeScript": (
            len(re.findall(r"\b(interface|type\s+\w+\s*=|readonly|implements|:\s*(string|number|boolean|void))\b", stripped)),
            "Programming",
        ),
        "C / C++": (
            len(re.findall(r"#include\s*<|std::|int\s+main\s*\(|printf\s*\(|nullptr", stripped)),
            "Programming",
        ),
        "Java": (
            len(re.findall(r"\b(public\s+class|public\s+static\s+void\s+main|System\.out\.println|implements|extends)\b", stripped)),
            "Programming",
        ),
        "Go": (
            len(re.findall(r"\b(package\s+\w+|func\s+\w+|fmt\.Print|go\s+func|chan\s+)\b|:=", stripped)),
            "Programming",
        ),
        "Rust": (
            len(re.findall(r"\b(fn\s+\w+|let\s+mut|impl\s+|println!|pub\s+fn|match\s+)\b", stripped)),
            "Programming",
        ),
        "SQL": (
            len(re.findall(r"\b(SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+TABLE|WHERE|JOIN)\b", stripped, re.I)),
            "Programming",
        ),
        "YAML": (
            len(re.findall(r"^[A-Za-z0-9_-]+:\s*(.+)?$", stripped, re.M)),
            "Configuration",
        ),
        "Markdown": (
            len(re.findall(r"^(#{1,6}\s+.+|[-*]\s+\[[ xX]\]\s+.+|```)", stripped, re.M)),
            "Markup",
        ),
    }

    best_lang = "Plain Text"
    best_cat = "Plain Text"
    best_score = 0
    for lang, (sc, cat) in scores.items():
        if sc > best_score:
            best_score = sc
            best_lang = lang
            best_cat = cat

    if best_score >= 2:
        conf = "High" if best_score >= 4 else "Medium"
        return DetectionResult(best_lang, best_cat, conf, f"Matched {best_score} {best_lang} constructs")

    return DetectionResult("Plain Text", "Plain Text", "Low", "Default text mode")


LANG_KEYWORDS: Dict[str, List[str]] = {
    "Python": [
        "False", "None", "True", "and", "as", "assert", "async", "await", "break",
        "class", "continue", "def", "del", "elif", "else", "except", "finally",
        "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal",
        "not", "or", "pass", "raise", "return", "try", "while", "with", "yield",
    ],
    "Bash / Shell": [
        "if", "then", "else", "elif", "fi", "for", "while", "do", "done", "case",
        "esac", "in", "function", "return", "export", "local", "readonly", "exit",
    ],
    "PowerShell": [
        "if", "else", "elseif", "switch", "for", "foreach", "while", "do", "function",
        "param", "return", "try", "catch", "finally", "throw",
    ],
    "JavaScript": [
        "const", "let", "var", "function", "return", "if", "else", "for", "while",
        "switch", "case", "break", "continue", "class", "extends", "new", "import",
        "export", "default", "async", "await", "try", "catch", "throw", "null", "true", "false",
    ],
    "TypeScript": [
        "const", "let", "var", "function", "return", "if", "else", "for", "while",
        "interface", "type", "enum", "implements", "class", "extends", "public",
        "private", "readonly", "import", "export", "async", "await", "string", "number", "boolean",
    ],
    "C / C++": [
        "int", "char", "float", "double", "void", "bool", "long", "short", "unsigned",
        "const", "static", "struct", "class", "public", "private", "return", "if",
        "else", "for", "while", "switch", "case", "break", "include", "namespace", "using",
    ],
    "Java": [
        "public", "private", "protected", "static", "final", "class", "interface",
        "extends", "implements", "void", "int", "double", "boolean", "String",
        "return", "if", "else", "for", "while", "new", "try", "catch", "import", "package",
    ],
    "Go": [
        "package", "import", "func", "var", "const", "type", "struct", "interface",
        "return", "if", "else", "for", "range", "switch", "case", "go", "defer", "chan",
    ],
    "Rust": [
        "fn", "let", "mut", "const", "struct", "enum", "impl", "trait", "pub", "use",
        "mod", "match", "if", "else", "for", "while", "loop", "return", "self", "Self",
    ],
    "SQL": [
        "SELECT", "FROM", "WHERE", "INSERT", "INTO", "VALUES", "UPDATE", "SET",
        "DELETE", "CREATE", "TABLE", "ALTER", "DROP", "JOIN", "LEFT", "RIGHT",
        "INNER", "ON", "GROUP", "BY", "ORDER", "LIMIT", "AND", "OR", "NOT", "NULL",
    ],
    "Dockerfile": [
        "FROM", "RUN", "CMD", "LABEL", "EXPOSE", "ENV", "ADD", "COPY", "ENTRYPOINT",
        "VOLUME", "USER", "WORKDIR", "ARG",
    ],
}


def compute_syntax_spans(content: str, language: str) -> Dict[str, List[Tuple[int, int]]]:
    """Compute character offset spans for syntax highlighting tags."""
    spans: Dict[str, List[Tuple[int, int]]] = {
        "syn_keyword": [],
        "syn_builtin": [],
        "syn_string": [],
        "syn_comment": [],
        "syn_number": [],
        "syn_key": [],
        "syn_section": [],
        "syn_decorator": [],
    }
    if not content or language == "Plain Text":
        return spans

    for m in re.finditer(r'("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')', content):
        spans["syn_string"].append((m.start(), m.end()))

    for m in re.finditer(r"\b\d+(?:\.\d+)?\b", content):
        spans["syn_number"].append((m.start(), m.end()))

    kws = LANG_KEYWORDS.get(language, [])
    if kws:
        flags = re.I if language == "SQL" else 0
        kw_re = re.compile(r"\b(" + "|".join(re.escape(k) for k in kws) + r")\b", flags)
        for m in kw_re.finditer(content):
            spans["syn_keyword"].append((m.start(), m.end()))

    if language in ("INI / Config", "TOML", "RPM Spec"):
        for m in re.finditer(r"^\[[^\]]+\]", content, re.M):
            spans["syn_section"].append((m.start(), m.end()))
        for m in re.finditer(r"^([A-Za-z0-9_.-]+)\s*[:=]", content, re.M):
            spans["syn_key"].append((m.start(1), m.end(1)))

    if language in ("YAML", "Debian Control", "JSON"):
        for m in re.finditer(r'^\s*"?([A-Za-z0-9_.-]+)"?\s*:', content, re.M):
            spans["syn_key"].append((m.start(1), m.end(1)))

    if language == "Dotenv":
        for m in re.finditer(r"^([A-Z_][A-Z0-9_]*)=", content, re.M):
            spans["syn_key"].append((m.start(1), m.end(1)))

    if language in ("HTML", "XML"):
        for m in re.finditer(r"</?[A-Za-z0-9_:-]+|/?>", content):
            spans["syn_keyword"].append((m.start(), m.end()))

    if language == "Markdown":
        for m in re.finditer(r"^#{1,6}\s+.*$", content, re.M):
            spans["syn_section"].append((m.start(), m.end()))

    if language in ("Python", "Java", "TypeScript"):
        for m in re.finditer(r"@[A-Za-z_][A-Za-z0-9_.]*", content):
            spans["syn_decorator"].append((m.start(), m.end()))

    if language in ("Python", "Bash / Shell", "YAML", "TOML", "Dockerfile", "Makefile", "Dotenv", "RPM Spec", "INI / Config"):
        for m in re.finditer(r"(?:^|\s)(#.*)$", content, re.M):
            spans["syn_comment"].append((m.start(1), m.end(1)))
    if language in ("JavaScript", "TypeScript", "C / C++", "Java", "Go", "Rust", "CSS"):
        for m in re.finditer(r"//.*$|/\*[\s\S]*?\*/", content, re.M):
            spans["syn_comment"].append((m.start(), m.end()))
    if language == "SQL":
        for m in re.finditer(r"--.*$", content, re.M):
            spans["syn_comment"].append((m.start(), m.end()))

    return spans
