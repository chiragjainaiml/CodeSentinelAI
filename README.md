# CodeSentinel AI

An autonomous multi-agent software engineering platform.

## Requirements
Python 3.11+

## Setup
```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run backend
```powershell
uvicorn app.main:app --reload
```

## Run tests
```powershell
pytest -v
```

## API documentation
http://127.0.0.1:8000/docs
