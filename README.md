# VibePad 3.0.0

A modern, sleek, cross-platform text and rich-document editor for Linux and Windows built with Python and Tkinter.

## What's New in 3.0.0
- **Sleek Multi-Tab Workspace**: Tabbed editing, synchronized line numbers, collapsible inline Find & Replace (`Ctrl+F` / `Ctrl+H`), quick toolbar, interactive status pills, and 4 themes (**Midnight Slate**, **Clean Daylight**, **Nord Frost**, **Green on Black**).
- **Offline Spell Checker**: Live spell checking with underlined misspellings, right-click suggestions, custom dictionary support, and `F7` spellcheck review.
- **Timed Notifications on Highlighted Text**: Highlight any snippet, press `Ctrl+R` (or right-click **Set Timed Notification...**), and receive native OS desktop notifications + in-app toast alerts at your chosen date & time.
- **Copy & Paste Images & RTF Tables**: Paste clipboard screenshots inline, insert editable tables (`Ctrl+Shift+T`), copy/paste RTF tables (`\trowd`/`\cell`/`\row`) across office suites, and save/open `.rtf` and `.vibe` files.
- **Command Highlighting**: Highlights shell prompts, CLI tools (`sudo`, `apt`, `git`, `docker`, `rpmbuild`, `pyinstaller`, etc.), flags, environment variables, and pipes.
- **Automatic Language & Config Detection**: Detects 20+ programming languages and configuration formats (`Python`, `Bash`, `PowerShell`, `JSON`, `YAML`, `TOML`, `INI/Desktop`, `Dockerfile`, `Makefile`, `SQL`, etc.) by filename, shebang, or content structure.

## Quick Start (Run from Source)
```bash
sudo apt install python3 python3-tk python3-pil python3-pil.imagetk xclip libnotify-bin
python3 vibepad.py
```

## Keyboard Shortcuts
| Shortcut | Action |
| :--- | :--- |
| `Ctrl+N` / `Ctrl+W` | New Tab / Close Tab |
| `Ctrl+O` / `Ctrl+S` / `Ctrl+Shift+S` | Open / Save / Save As |
| `Ctrl+F` / `Ctrl+H` | Inline Find / Find & Replace |
| `Ctrl+R` / `Ctrl+Shift+R` | Set Timed Notification on Selection / Manage Reminders |
| `Ctrl+Shift+T` | Insert Interactive Table |
| `Ctrl+Shift+I` | Insert Image from File |
| `F7` | Run Spell Checker Dialog |
| `Ctrl+T` | Cycle Theme |

## Building Packages Locally

### 1. Debian / Ubuntu (`.deb`)
```bash
chmod +x build_deb.sh
./build_deb.sh
sudo apt install ./vibepad_3.0.0_all.deb
```

### 2. Fedora / RHEL / openSUSE (`.rpm`)
```bash
chmod +x build_rpm.sh
./build_rpm.sh
sudo dnf install ./vibepad-3.0.0-1.noarch.rpm
```

### 3. Windows Standalone Executable (`.exe`)
```powershell
.\build_exe.ps1
# Output: dist\VibePad-3.0.0-windows-x64.exe
```

## Automated GitHub Releases
Pushing a version tag (`git tag v3.0.0 && git push origin v3.0.0`) automatically triggers `.github/workflows/release.yml` to build and publish `.deb`, `.rpm`, Windows `.exe`, and `SHA256SUMS.txt` on GitHub Releases.

## Author
**Iqbal Uddin Khan**  
Assistant Professor | DIT -HU -- NN Site KHI  
Email: iqbalsound@yahoo.com  
GitHub: https://github.com/iqbalsound/vibepad  

## License
MIT License — see `LICENSE`.
