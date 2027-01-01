import os
import subprocess

subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(["git", "add", "-A"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Fix endpoint URL joining"], check=True)
print("Staged every changed file with git add -A.")
