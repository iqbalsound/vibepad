"""Unit tests for VibePad 3.0.0 core engines."""

from datetime import datetime, timedelta
import os
import tempfile
import unittest

from vibepad_core.command_highlighter import compute_command_spans
from vibepad_core.language_detector import detect_language
from vibepad_core.reminder_manager import ReminderManager
from vibepad_core.rtf_handler import (
    ParagraphBlock,
    TableBlock,
    TextRun,
    generate_rtf,
    parse_html_tables,
    parse_rtf,
)
from vibepad_core.spellchecker import SpellChecker


class TestVibePadCore(unittest.TestCase):
    def test_spellchecker_detection_and_suggestions(self):
        with tempfile.TemporaryDirectory() as tmp:
            sc = SpellChecker(os.path.join(tmp, "custom.txt"))
            spans = sc.find_misspelled_spans("This is a simpl testt with https://example.com")
            words = [w for _, _, w in spans]
            self.assertIn("simpl", words)
            self.assertIn("testt", words)
            self.assertIn("simple", sc.suggest("simpl"))

            sc.add_to_dictionary("simpl")
            self.assertTrue(sc.is_correct("simpl"))

    def test_language_and_config_detection(self):
        py_res = detect_language("script.py", "def greet():\n    return 'hi'\n")
        self.assertEqual(py_res.language, "Python")
        self.assertEqual(py_res.category, "Programming")

        yaml_res = detect_language(None, "name: build\non:\n  push:\n    branches:\n      - main\n")
        self.assertEqual(yaml_res.language, "YAML")
        self.assertEqual(yaml_res.category, "Configuration")

        ini_res = detect_language(None, "[Desktop Entry]\nName=VibePad\nExec=vibepad\n")
        self.assertEqual(ini_res.language, "INI / Config")

        json_res = detect_language(None, '{"version": "3.0.0", "theme": "Midnight Slate"}')
        self.assertEqual(json_res.language, "JSON")

    def test_command_highlighter(self):
        sample = "$ sudo apt update && git commit -m 'release' --amend | grep OK\n"
        spans = compute_command_spans(sample)
        self.assertTrue(len(spans["cmd_prompt"]) >= 1)
        self.assertTrue(len(spans["cmd_name"]) >= 3)
        self.assertTrue(len(spans["cmd_flag"]) >= 2)
        self.assertTrue(len(spans["cmd_operator"]) >= 2)

    def test_rtf_table_roundtrip_and_html_table(self):
        blocks = [
            ParagraphBlock([TextRun("Release Matrix", bold=True)]),
            TableBlock(rows=[["Platform", "Artifact"], ["Ubuntu", "vibepad_3.0.0_all.deb"], ["Windows", "VibePad.exe"]]),
        ]
        rtf = generate_rtf(blocks)
        self.assertIn(r"\trowd", rtf)
        self.assertIn(r"\cell", rtf)
        self.assertIn(r"\row", rtf)

        parsed = parse_rtf(rtf)
        tables = [b for b in parsed if isinstance(b, TableBlock)]
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0].rows[1], ["Ubuntu", "vibepad_3.0.0_all.deb"])

        html_tbls = parse_html_tables("<table><tr><th>OS</th><th>Ext</th></tr><tr><td>Fedora</td><td>.rpm</td></tr></table>")
        self.assertEqual(len(html_tbls), 1)
        self.assertEqual(html_tbls[0].rows[1], ["Fedora", ".rpm"])

    def test_reminder_manager_lifecycle(self):
        triggered = []
        with tempfile.TemporaryDirectory() as tmp:
            store = os.path.join(tmp, "reminders.json")
            mgr = ReminderManager(store, on_trigger=lambda r: triggered.append(r.id))
            past = datetime.now() - timedelta(seconds=2)
            rem = mgr.add_reminder("Deploy v3.0.0", "Check release assets", None, "1.0", "1.13", past)
            due = mgr.check_due()
            self.assertEqual(len(due), 1)
            self.assertEqual(triggered, [rem.id])


if __name__ == "__main__":
    unittest.main()
