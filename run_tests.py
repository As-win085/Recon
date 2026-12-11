#!/usr/bin/env python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, '-m', 'pytest', 'tests/test_policy_versioning.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)
print('returncode:', result.returncode)
print('stdout:', result.stdout)
print('stderr:', result.stderr[:1000] if result.stderr else '')