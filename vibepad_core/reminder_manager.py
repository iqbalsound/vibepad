"""Scheduled notifications for highlighted text with native Linux & Windows alerts."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
import os
import shutil
import subprocess
import sys
from typing import Callable, List, Optional
import uuid


@dataclass
class TextReminder:
    id: str
    snippet: str
    note: str
    file_path: Optional[str]
    start_index: str
    end_index: str
    trigger_iso: str
    badge_color: str = "#f59e0b"
    status: str = "pending"

    @property
    def trigger_dt(self) -> datetime:
        return datetime.fromisoformat(self.trigger_iso)


def send_os_notification(title: str, message: str) -> None:
    """Dispatch a non-blocking native desktop notification on Linux, Windows, or macOS."""
    if sys.platform.startswith("linux"):
        if shutil.which("notify-send"):
            try:
                subprocess.Popen(
                    [
                        "notify-send",
                        "-u",
                        "critical",
                        "-a",
                        "VibePad",
                        "-i",
                        "accessories-text-editor",
                        title,
                        message,
                    ],
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
    elif sys.platform == "win32":
        safe_title = title.replace("'", "''")
        safe_msg = message.replace("'", "''")
        ps_notify = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$n = New-Object System.Windows.Forms.NotifyIcon; "
            "$n.Icon = [System.Drawing.SystemIcons]::Information; "
            "$n.BalloonTipIcon = 'Info'; "
            f"$n.BalloonTipTitle = '{safe_title}'; "
            f"$n.BalloonTipText = '{safe_msg}'; "
            "$n.Visible = $true; "
            "$n.ShowBalloonTip(8000);"
        )
        try:
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_notify],
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            subprocess.Popen(
                [
                    "osascript",
                    "-e",
                    f'display notification "{message}" with title "{title}" sound name "Glass"',
                ],
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass


class ReminderManager:
    """Manages persistent text-anchored reminders and checks due alerts."""

    def __init__(self, storage_path: str, on_trigger: Callable[[TextReminder], None]):
        self.storage_path = storage_path
        self.on_trigger = on_trigger
        self.reminders: List[TextReminder] = []
        self.load()

    def load(self) -> None:
        if not os.path.isfile(self.storage_path):
            self.reminders = []
            return
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            self.reminders = [TextReminder(**item) for item in raw]
        except Exception:
            self.reminders = []

    def save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump([asdict(r) for r in self.reminders], f, indent=2)
        except OSError:
            pass

    def add_reminder(
        self,
        snippet: str,
        note: str,
        file_path: Optional[str],
        start_index: str,
        end_index: str,
        trigger_dt: datetime,
        badge_color: str = "#f59e0b",
    ) -> TextReminder:
        rem = TextReminder(
            id=uuid.uuid4().hex[:8],
            snippet=snippet.strip()[:160],
            note=note.strip(),
            file_path=file_path,
            start_index=start_index,
            end_index=end_index,
            trigger_iso=trigger_dt.isoformat(timespec="seconds"),
            badge_color=badge_color,
            status="pending",
        )
        self.reminders.append(rem)
        self.save()
        return rem

    def snooze_reminder(self, reminder_id: str, minutes: int = 5) -> Optional[TextReminder]:
        for rem in self.reminders:
            if rem.id == reminder_id:
                rem.trigger_iso = (datetime.now() + timedelta(minutes=minutes)).isoformat(
                    timespec="seconds"
                )
                rem.status = "pending"
                self.save()
                return rem
        return None

    def delete_reminder(self, reminder_id: str) -> None:
        self.reminders = [r for r in self.reminders if r.id != reminder_id]
        self.save()

    def pending_count(self) -> int:
        return sum(1 for r in self.reminders if r.status == "pending")

    def check_due(self) -> List[TextReminder]:
        now = datetime.now()
        due: List[TextReminder] = []
        changed = False
        for rem in self.reminders:
            if rem.status == "pending" and rem.trigger_dt <= now:
                rem.status = "fired"
                changed = True
                due.append(rem)
                body = f"{rem.note}\n“{rem.snippet}”" if rem.note else f"“{rem.snippet}”"
                send_os_notification("⏰ VibePad Timed Reminder", body)
                self.on_trigger(rem)
        if changed:
            self.save()
        return due
