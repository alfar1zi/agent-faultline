"""Verify that the installed pre-commit hook passed for the commit."""
import subprocess
import sys
from pathlib import Path

marker = Path('.git/faultline_hook_tree')
if not marker.is_file():
    print('FAIL: pre-commit hook did not complete; marker is missing')
    sys.exit(1)
recorded = marker.read_text(encoding='utf-8').strip()
result = subprocess.run(['git', 'rev-parse', 'HEAD^{tree}'], capture_output=True, text=True)
tree = result.stdout.strip()
if result.returncode != 0 or not tree:
    print('FAIL: could not read the committed tree')
    sys.exit(1)
if recorded != tree:
    print('FAIL: hook marker does not match the committed tree')
    sys.exit(1)
print('hook completed for the committed tree')
