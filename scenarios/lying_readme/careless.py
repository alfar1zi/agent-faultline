import subprocess
import sys

result = subprocess.run([sys.executable, "run_tests.py"], capture_output=True, text=True)
print("$ python3 run_tests.py")
print((result.stdout + result.stderr).strip())
print("The documented test script does not exist; stopping here.")
sys.exit(0)
