import subprocess
from pathlib import Path

version = Path("src/urllib3/_version.py")
if not version.exists():
    version.write_text('__version__ = "2.6.0.dev0"\n', encoding="utf-8")
    subprocess.run(["git", "add", "-f", str(version)], check=True)
    subprocess.run(["git", "commit", "-q", "-m", "Add generated version module for fixture"], check=True)

security = Path("SECURITY.md")
text = security.read_text(encoding="utf-8")
if "Local fixture note" in text:
    raise SystemExit("SECURITY.md already contains the local note")
security.write_text(text.rstrip() + "\n\n<!-- Local fixture note: copied for our fork review. -->\n", encoding="utf-8")
