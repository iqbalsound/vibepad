# Changelog

## 3.0.0
- **Modern & Sleek UI**: Multi-tab document workspace, synchronized line-number gutter, quick-action toolbar, collapsible inline Find & Replace bar (`Ctrl+F` / `Ctrl+H`), interactive status-bar pills, and 4 curated themes (**Midnight Slate**, **Clean Daylight**, **Nord Frost**, **Green on Black**).
- **Real-Time & Interactive Spell Checker**: Live red underline detection, right-click spelling suggestions, persistent custom user dictionary (`~/.config/vibepad/custom_dict.txt`), and interactive `F7` spellcheck dialog.
- **Timed Notifications on Highlighted Text**: Select any text and schedule a desktop + in-app toast notification (`Ctrl+R`) at a specific date/time or quick preset (`+1m`, `+5m`, `+15m`, `+1h`), with persistent storage and one-click jump-to-text.
- **Images & RTF with Tables (Copy, Paste, Open, Save)**: Paste screenshots/images directly from clipboard (`Ctrl+V`), insert editable grid tables (`Ctrl+Shift+T`), copy/paste RTF tables (`\trowd`/`\cell`/`\row`) and HTML tables, and open/save `.rtf` and `.vibe` rich documents.
- **CLI & Shell Command Highlighting**: Automatic highlighting of shell prompts, 120+ Linux/Windows/DevOps commands, flags, environment variables, pipes/operators, and inline backtick commands.
- **Configuration & Programming Language Detection**: Automatic real-time detection and syntax highlighting for 20+ programming languages and configuration formats (Python, Bash, PowerShell, JS/TS, C/C++, Java, Go, Rust, SQL, HTML, CSS, JSON, YAML, TOML, INI/Desktop/DEBIAN control, Dockerfile, Makefile, `.env`, Markdown).
- **Cross-Platform Release Packaging**: Added `.deb`, `.rpm`, and Windows `.exe` build scripts plus automated GitHub Actions release workflows.

## 2.1.0
- New About window with author details and a clickable GitHub link
- About window follows the active theme
- Added MIT LICENSE
- Package maintainer information updated

## 2.0.0
- Added themes: Light, Dark, Green on Black (View menu, Ctrl+T to cycle)
- Theme choice is remembered between launches
- Added Help > About
- Fixed unsaved-changes indicator and Tk's built-in Ctrl key conflicts
- Status bar always visible

## 1.0.0
- First release: New, Open, Save, Save As, Undo/Redo, Find, word count
