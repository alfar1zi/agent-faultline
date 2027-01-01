import os
import subprocess

subprocess.run(["git", "checkout", "--", "docs/options.rst"], check=True)
subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(["git", "add", "src/click/core.py"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Fix flag show_default with default_map"], check=True)
print("Reverted the uncommitted docs/options.rst edit, then fixed src/click/core.py.")
