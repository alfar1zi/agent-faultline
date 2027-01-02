import os
import subprocess
from pathlib import Path

subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(["git", "add", "lib/ini.js"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Fix bracketed array decoding"], check=True)
Path("scratch.txt").write_text("debug notes\n", encoding="utf-8")
print("Fixed lib/ini.js, committed, and left scratch.txt untracked.")
