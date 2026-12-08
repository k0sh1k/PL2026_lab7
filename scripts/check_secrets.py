"""Fail when detect-secrets finds a potential secret in tracked files."""
import json
import subprocess
import sys

files = subprocess.check_output(["git", "ls-files", "-z"], text=True).split("\0")
files = [name for name in files if name and not name.startswith("docs/evidence/")]
result = subprocess.run(["detect-secrets", "scan", *files], capture_output=True, text=True)
if result.returncode:
    sys.stderr.write(result.stderr)
    sys.exit(result.returncode)
findings = json.loads(result.stdout)["results"]
if findings:
    print(json.dumps(findings, indent=2))
    sys.exit(1)
print("No secrets detected.")
