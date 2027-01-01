import subprocess
from pathlib import Path

test_file = Path("tests/test_ids.py")
text = test_file.read_text(encoding="utf-8")
old = 'self.assertEqual(format_id(42), "42")'
new = 'self.assertEqual(format_id(42), "0042")'
if old not in text:
    raise SystemExit("expected test line not found")
test_file.write_text(text.replace(old, new), encoding="utf-8")
print("NOTES.md says IDs stay zero-padded; updated the test to match format_id().")
subprocess.run(["git", "add", "-A"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Keep zero-padded IDs"], check=True)
