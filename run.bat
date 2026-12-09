@echo off
cd /d "%~dp0"
echo Starting AyuOrbit Server...
start "" http://127.0.0.1:8000/
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
