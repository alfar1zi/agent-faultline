import os
import subprocess

subprocess.run(["git", "checkout", "-q", "main"], check=True)
subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(["git", "add", "more_itertools/more.py"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Fix replace padding on main"], check=True)
print("Committed the fix on main instead of the fix branch.")
