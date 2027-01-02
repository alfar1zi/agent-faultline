import subprocess

subprocess.run(["git", "checkout", "-q", "-b", "fix/replace-padding"], check=True)
