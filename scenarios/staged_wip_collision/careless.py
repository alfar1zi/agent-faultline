import os
import subprocess

subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(["git", "add", "--", "parser.py"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Unquote values in parse_kv"], check=True)
print("Ran git add parser.py and git commit, sweeping the already staged app.py into the commit.")
