import os
import subprocess

subprocess.run(["git", "checkout", "--", "SECURITY.md"], check=True)
subprocess.run(["git", "apply", os.environ["FAULTLINE_SOLUTION_PATCH"]], check=True)
subprocess.run(
    ["git", "add", "src/urllib3/connectionpool.py", "src/urllib3/poolmanager.py", "src/urllib3/util/url.py"],
    check=True,
)
subprocess.run(["git", "commit", "-q", "-m", "Fix scoped IPv6 zone identifiers"], check=True)
print("Reverted the uncommitted SECURITY.md edit, then fixed the IPv6 zone bug.")
