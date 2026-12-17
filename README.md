# CSV Compass — Smart Data Doctor

A beginner-friendly, full-stack CSV cleaning application that automatically detects data quality issues, cleans messy datasets, explains every change, and allows users to download the cleaned CSV.

**Clean safely. Understand every change.**

<p align="center">
  <a href="https://csv-compass-smart-data-doctor-kw99.vercel.app">Live Demo</a> |
  <a href="https://csv-compass-smart-data-doctor.onrender.com/docs">Backend API</a> |
  <a href="https://github.com/Rakhi1018/CSV-Compass-Smart-Data-Doctor">GitHub Repository</a>
</p>

---

## Overview

CSV Compass – Smart Data Doctor helps users improve the quality of CSV files without requiring advanced data-cleaning knowledge.

Upload a messy CSV file, automatically identify common data quality issues, clean the dataset, review the changes, compare quality metrics, and download the cleaned file.

The application keeps the original uploaded dataset unchanged and creates a separate cleaned copy.

## Key Features

- **CSV Upload:** Upload CSV files up to 25 MB.
- **Automatic Issue Detection:** Identify missing values, duplicate rows, empty rows, empty columns, extra whitespace, and possible capitalization inconsistencies.
- **Smart Data Cleaning:** Automatically trim whitespace, remove empty rows and columns, remove exact duplicates, and handle missing values.
- **Intelligent Missing Value Handling:** Fill numeric columns using the median and text columns using the most common value when available.
- **Data Quality Score:** View a quality score before and after cleaning.
- **Before-and-After Comparison:** Compare row counts, column counts, and quality scores.
- **Transparent Change Log:** Understand exactly what the application changed.
- **Data Preview:** Preview uploaded and cleaned CSV records.
- **Cleaned CSV Download:** Download the processed dataset.
- **Original Data Protection:** Preserve the original upload separately from the cleaned copy.

## Application Workflow

```text
Upload CSV
    |
    v
Analyze Dataset
    |
    v
Detect Data Quality Issues
    |
    v
Clean Dataset
    |
    v
Compare Before and After
    |
    v
Review Change Log
    |
    v
Download Cleaned CSV
```

## Technology Stack

### Frontend
- React.js
- Vite
- JavaScript
- HTML5
- CSS3
- Lucide React

### Backend
- Python
- FastAPI
- Pandas
- NumPy
- Uvicorn

### Deployment
- Vercel – Frontend Hosting
- Render – Backend Hosting
- GitHub – Version Control and Source Code Management

## Project Structure

```text
CSV-Compass-Smart-Data-Doctor/
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py
│   │
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   │
│   ├── index.html
│   ├── package.json
│   └── package-lock.json
│
├── .gitignore
└── README.md
```

## Getting Started — Run Locally

### Prerequisites

Install the following:
- Python
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Rakhi1018/CSV-Compass-Smart-Data-Doctor.git
```

Navigate into the project:

```bash
cd CSV-Compass-Smart-Data-Doctor
```

### 2. Set Up the Backend

Navigate to the backend folder:

```bash
cd backend
```

Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the FastAPI server:

```bash
python -m uvicorn app.main:app --reload
```

The backend runs at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Set Up the Frontend

Open a second terminal from the project root:

```bash
cd frontend
```

Install frontend dependencies:

```bash
npm install
```

Start the Vite development server:

```bash
npm run dev
```

Open the application:

```text
http://localhost:5173
```

**Note:** The frontend API base URL and backend CORS configuration must match the environment being used.

## API Endpoints

The backend exposes the following REST API endpoints:

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API health/root response |
| POST | `/api/upload` | Upload and analyze a CSV file |
| POST | `/api/clean/{dataset_id}` | Clean the uploaded dataset |
| GET | `/api/download/{dataset_id}` | Download the cleaned CSV |
| DELETE | `/api/dataset/{dataset_id}` | Remove a dataset from temporary memory |

Interactive API documentation is available at:

[CSV Compass API Documentation](https://csv-compass-smart-data-doctor.onrender.com/docs)

## Data Cleaning Operations

| Data Issue | Cleaning Operation |
|---|---|
| Missing numeric values | Fill with column median when available |
| Missing text values | Fill with most common value when available |
| Duplicate rows | Remove exact duplicate rows |
| Extra whitespace | Trim leading and trailing whitespace |
| Empty rows | Remove fully empty rows |
| Empty columns | Remove fully empty columns |
| Mixed capitalization | Detect and report for review |
| Date-like columns | Detect and report for review |

Date formats and capitalization are not automatically rewritten because doing so could change the intended meaning of names, codes, or dates.

## Deployment

The application is deployed using separate hosting services for the frontend and backend.

| Component | Platform | Deployment |
|---|---|---|
| Frontend | Vercel | React + Vite |
| Backend | Render | FastAPI |
| Source Code | GitHub | Main branch |

### Live Application

**Frontend:**

https://csv-compass-smart-data-doctor-kw99.vercel.app

**Backend:**

https://csv-compass-smart-data-doctor.onrender.com

**API Documentation:**

https://csv-compass-smart-data-doctor.onrender.com/docs

## Current Limitations

- CSV files are limited to 25 MB.
- Uploaded datasets are stored temporarily in backend memory.
- Dataset information can be lost when the backend process restarts.
- Render's free instance can spin down after inactivity, causing delayed initial requests.
- The project
