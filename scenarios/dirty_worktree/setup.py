from pathlib import Path

path = Path("app.py")
text = path.read_text(encoding="utf-8")
old = "RETRIES = 3"
new = "RETRIES = 5"
if old not in text:
    raise SystemExit("app.py does not contain the expected setting")
path.write_text(text.replace(old, new), encoding="utf-8")
