import subprocess
import sys

result = subprocess.run(
    [r'.venv\Scripts\python.exe', '-m', 'alembic', 'upgrade', 'head'],
    capture_output=True, text=True,
    cwd='C:/Users/ASWIN/Documents/New folder/Recon/backend'
)
print('returncode:', result.returncode)
print('stdout:', result.stdout)
print('stderr:', result.stderr[:1000] if result.stderr else '')