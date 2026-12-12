#!/usr/bin/env python
import subprocess
import sys

# Run Phase 7 policy versioning tests
result1 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_policy_versioning.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

# Run Phase 7 exception approval tests
result2 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_exception_approval.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

# Run Phase 7 platform protection tests
result3 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_platform_protection.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

# Run Phase 7 guardrails regression tests
result4 = subprocess.run(
    [r'C:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe', '-m', 'pytest', 'tests/test_guardrails_regression.py', '-x', '-v'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)

print("=" * 60)
print("PHASE 7 TEST RESULTS")
print("=" * 60)
print("\n--- test_policy_versioning.py ---")
print(f"Return code: {result1.returncode}")
print(f"Stdout: {result1.stdout[:500] if result1.stdout else 'none'}")
print(f"Stderr: {result1.stderr[:200] if result1.stderr else 'none'}")

print("\n--- test_exception_approval.py ---")
print(f"Return code: {result2.returncode}")
print(f"Stdout: {result2.stdout[:500] if result2.stdout else 'none'}")
print(f"Stderr: {result2.stderr[:200] if result2.stderr else 'none'}")

print("\n--- test_platform_protection.py ---")
print(f"Return code: {result3.returncode}")
print(f"Stdout: {result3.stdout[:500] if result3.stdout else 'none'}")
print(f"Stderr: {result3.stderr[:200] if result3.stderr else 'none'}")

print("\n--- test_guardrails_regression.py ---")
print(f"Return code: {result4.returncode}")
print(f"Stdout: {result4.stdout[:500] if result4.stdout else 'none'}")
print(f"Stderr: {result4.stderr[:200] if result4.stderr else 'none'}")

print("\n" + "=" * 60)
# Summary
total_returncode = result1.returncode + result2.returncode + result3.returncode + result4.returncode
total_errors = (result1.returncode != 0) + (result2.returncode != 0) + (result3.returncode != 0) + (result4.returncode != 0)
print(f"Total test files: 4")
print(f"Files with errors: {total_errors}")
print(f"Overall status: {'ALL PASSED' if total_errors == 0 else 'HAD ERRORS'}")
print("=" * 60)