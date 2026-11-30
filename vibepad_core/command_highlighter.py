"""CLI, shell, and inline command highlighter for VibePad 3.0.0."""

import re
from typing import Dict, List, Set, Tuple

KNOWN_COMMANDS: Set[str] = {
    "sudo", "su", "apt", "apt-get", "apt-cache", "dpkg", "dpkg-deb", "lintian",
    "rpm", "rpmbuild", "dnf", "yum", "zypper", "pacman", "snap", "flatpak",
    "systemctl", "journalctl", "service", "chmod", "chown", "chgrp", "ln",
    "mkdir", "rmdir", "rm", "cp", "mv", "touch", "ls", "ll", "cd", "pwd",
    "cat", "less", "more", "head", "tail", "grep", "egrep", "fgrep", "rg",
    "awk", "sed", "cut", "sort", "uniq", "wc", "tr", "tee", "find", "xargs",
    "tar", "zip", "unzip", "gzip", "gunzip", "xz", "curl", "wget", "ssh",
    "scp", "rsync", "ps", "top", "htop", "kill", "killall", "pkill", "df",
    "du", "free", "uname", "lsblk", "mount", "umount", "ip", "ss", "netstat",
    "ping", "traceroute", "dig", "nslookup", "ufw", "iptables", "export",
    "source", "alias", "echo", "printf", "env", "which", "whereis", "man",
    "git", "gh", "python", "python3", "pip", "pip3", "pipx", "uv", "poetry",
    "pytest", "pyinstaller", "flake8", "black", "mypy", "node", "npm", "npx",
    "yarn", "pnpm", "bun", "deno", "go", "cargo", "rustc", "gcc", "g++",
    "clang", "make", "cmake", "ninja", "javac", "java", "mvn", "gradle",
    "docker", "docker-compose", "podman", "kubectl", "helm", "terraform",
    "ansible", "ansible-playbook", "vagrant", "aws", "gcloud", "az",
    "winget", "choco", "scoop", "powershell", "pwsh", "cmd", "dir", "del",
    "tasklist", "taskkill", "icacls", "reg", "sc", "netsh", "wsl",
}

PROMPT_RE = re.compile(r"^(\s*(?:PS>[ \t]*|[$#>][ \t]+))")
INLINE_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
FLAG_RE = re.compile(r"(?<=\s)(--?[A-Za-z0-9][A-Za-z0-9_=-]*)")
ENVVAR_RE = re.compile(r"(\$[A-Za-z_][A-Za-z0-9_]*|\$\{[A-Za-z_][A-Za-z0-9_]*\}|%[A-Za-z_][A-Za-z0-9_]*%)")
OPERATOR_RE = re.compile(r"(?<=\s)(\|\||&&|\||>>|>|<|2>&1|;)(?=\s|$)")


def compute_command_spans(content: str) -> Dict[str, List[Tuple[int, int]]]:
    """Detect CLI commands, prompts, flags, env vars, operators, and inline backtick commands."""
    spans: Dict[str, List[Tuple[int, int]]] = {
        "cmd_prompt": [],
        "cmd_name": [],
        "cmd_flag": [],
        "cmd_operator": [],
        "cmd_envvar": [],
        "cmd_inline": [],
    }
    if not content:
        return spans

    for m in INLINE_BACKTICK_RE.finditer(content):
        inner = m.group(1).strip()
        first_tok = inner.split()[0] if inner else ""
        if first_tok in KNOWN_COMMANDS or inner.startswith("./") or "--" in inner:
            spans["cmd_inline"].append((m.start(), m.end()))
            cmd_start = m.start(1) + (len(m.group(1)) - len(m.group(1).lstrip()))
            spans["cmd_name"].append((cmd_start, cmd_start + len(first_tok)))

    offset = 0
    for line in content.splitlines(keepends=True):
        raw_line = line.rstrip("\r\n")
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            offset += len(line)
            continue

        scan_start = 0
        has_prompt = False
        pm = PROMPT_RE.match(raw_line)
        if pm:
            has_prompt = True
            spans["cmd_prompt"].append((offset + pm.start(1), offset + pm.end(1)))
            scan_start = pm.end(1)

        remainder = raw_line[scan_start:]
        leading_ws = len(remainder) - len(remainder.lstrip())
        cmd_part = remainder.lstrip()
        tokens = cmd_part.split()

        is_command_line = False
        if tokens:
            first = tokens[0]
            if first in KNOWN_COMMANDS or first.startswith("./") or has_prompt:
                is_command_line = True
                c0 = offset + scan_start + leading_ws
                spans["cmd_name"].append((c0, c0 + len(first)))

                for sub_m in re.finditer(r"(?:^|\s+(?:sudo|\|\||&&|\||;)\s+)([A-Za-z0-9_./-]+)", cmd_part):
                    tok = sub_m.group(1)
                    if tok in KNOWN_COMMANDS or tok.startswith("./"):
                        s0 = offset + scan_start + leading_ws + sub_m.start(1)
                        spans["cmd_name"].append((s0, s0 + len(tok)))

        if is_command_line:
            line_slice = raw_line[scan_start:]
            base = offset + scan_start
            for fm in FLAG_RE.finditer(line_slice):
                spans["cmd_flag"].append((base + fm.start(1), base + fm.end(1)))
            for em in ENVVAR_RE.finditer(line_slice):
                spans["cmd_envvar"].append((base + em.start(1), base + em.end(1)))
            for om in OPERATOR_RE.finditer(line_slice):
                spans["cmd_operator"].append((base + om.start(1), base + om.end(1)))

        offset += len(line)

    return spans
