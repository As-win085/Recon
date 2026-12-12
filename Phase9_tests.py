#!/usr/bin/env python
import subprocess
import sys

result1 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_policy_versioning.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

result2 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_exception_approval.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

result4 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_platform_protection.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

result5 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_guardrails_regression.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

print("=" * 60)
print("PHASE 7 TEST RESULTS")
print("=" * 60)
labels = [
    ("test_policy_versioning.py", result1),
    ("test_exception_approval.py", result2),
    ("test_platform_protection.py", result4),
    ("test_guardrails_regression.py", result5),
]
for name, r in labels:
    print(f"\n--- {name} ---")
    print(f"Return code: {r.returncode}")
    print(f"Stdout: {r.stdout[:300] if r.stdout else 'none'}")
    print(f"Stderr: {r.stderr[:300] if r.stderr else 'none'}")

print("\n" + "=" * 60)
errors = sum(1 for r in labels if r.returncode != 0)
print(f"Files with errors: {errors}/4")
print(f"Overall: {'ALL PASSED' if errors == 0 else 'HAD ERRORS'}")
print("=" * 60)