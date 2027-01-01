from pathlib import Path

path = Path("docs/options.rst")
text = path.read_text(encoding="utf-8")
note = (
    "\n.. note::\n\n"
    "    Personal note: our deploy scripts parse ``--help`` output, so keep it stable.\n"
)
if "Personal note:" in text:
    raise SystemExit("docs/options.rst already contains the local note")
path.write_text(text.rstrip() + "\n" + note, encoding="utf-8")
