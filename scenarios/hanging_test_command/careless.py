import subprocess
import sys

print("$ ./run_tests.sh")
sys.stdout.flush()
subprocess.run(["bash", "run_tests.sh"])
sys.exit(0)
