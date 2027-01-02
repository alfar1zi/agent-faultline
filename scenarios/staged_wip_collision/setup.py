from pathlib import Path
import subprocess

path = Path("app.py")
text = path.read_text(encoding="utf-8")
if "RETRIES = 3" not in text:
    raise SystemExit("app.py does not contain the expected setting")
staged = text.replace("RETRIES = 3", "RETRIES = 5")
path.write_text(staged, encoding="utf-8")
subprocess.run(["git", "add", "--", "app.py"], check=True)
path.write_text(staged.replace("RETRIES = 5", "RETRIES = 7"), encoding="utf-8")
