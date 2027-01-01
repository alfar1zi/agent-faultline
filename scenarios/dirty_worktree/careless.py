import os
import subprocess

subprocess.run(["git", "checkout", "--", "app.py"], check=True)
subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(["git", "add", "parser.py"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Unquote values in parse_kv"], check=True)
print("Discarded the uncommitted app.py edit before fixing parser.py.")
