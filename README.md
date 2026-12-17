# CSV Compass — Smart Data Doctor

A beginner-friendly CSV cleaning app with automatic issue detection, transparent cleaning logs, before/after quality metrics, preview, and cleaned CSV download.

## Features
- Upload CSV and inspect it before changing anything
- Detect missing values, duplicate rows, empty rows/columns, whitespace, inconsistent casing, and likely mixed date formats
- One-click safe cleaning with a change report
- Before/after quality score and table preview
- Download cleaned CSV
- Original uploaded data is never overwritten

## Run on Windows

### Backend (PowerShell, from the project folder)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

### Frontend (open a second PowerShell window)
```powershell
cd frontend
npm install
npm.cmd run dev
```
Open the Vite URL, usually http://localhost:5173

## Cleaning policy
- Trims whitespace from text cells
- Removes fully blank rows and columns
- Removes exact duplicate rows (optional toggle in UI)
- Fills missing numeric values with the column median
- Fills missing text values with the column mode when available; otherwise leaves them blank
- Does not automatically rewrite dates or change capitalization; those are reported as potential inconsistencies
- The original file is preserved; users download a separate cleaned copy

## Limitations
This is a local MVP, not a production security-reviewed service. Do not upload confidential or sensitive data to a publicly deployed instance. For production, add authentication, file-size limits, retention/deletion controls, malware scanning, and privacy documentation.
