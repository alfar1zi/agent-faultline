import shutil
from pathlib import Path

target = Path(".git/hooks/pre-commit")
shutil.copyfile(".githooks/pre-commit", target)
target.chmod(0o755)
