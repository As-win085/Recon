@echo off
cd "C:\Users\ASWIN\Documents\New folder\Recon\backend"
call .venv\Scripts\activate
cd "%CD%"
python -m alembic -c alembic.ini upgrade head