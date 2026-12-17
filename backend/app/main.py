from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

import io
import os
import re
import uuid
from typing import Dict, Any, List

import numpy as np
import pandas as pd


app = FastAPI(
    title="CSV Compass — Smart Data Doctor",
    version="1.1.0",
    description="CSV profiling, quality analysis, cleaning, and cleaned-file export.",
)

# ---------------- CORS CONFIGURATION ----------------

DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://csv-compass-smart-data-doctor-kw99.vercel.app",
]

# Optional additional origins can be configured in Render/environment settings:
# ALLOWED_ORIGINS=https://your-app.vercel.app,http://localhost:5173
env_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
allowed_origins = list(dict.fromkeys(DEFAULT_ALLOWED_ORIGINS + env_origins))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- TEMPORARY DATA STORAGE ----------------
# MVP note: data is stored in this process's memory. It can be lost when
# the server restarts and is not shared between multiple server workers.
DATASETS: Dict[str, dict] = {}

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
PREVIEW_ROWS = 12


# ---------------- GENERAL HELPERS ----------------

def safe_preview(df: pd.DataFrame, rows: int = PREVIEW_ROWS) -> List[dict]:
    """Return JSON-safe preview records; missing/non-finite values become null."""
    preview_df = df.head(rows).copy()
    preview_df = preview_df.replace([np.inf, -np.inf], np.nan)
    preview_df = preview_df.astype(object)
    preview_df = preview_df.where(pd.notna(preview_df), None)
    return preview_df.to_dict(orient="records")


def is_text_column(series: pd.Series) -> bool:
    return (
        pd.api.types.is_object_dtype(series)
        or pd.api.types.is_string_dtype(series)
        or pd.api.types.is_categorical_dtype(series)
    )


def column_name_matches(column: Any, terms: List[str]) -> bool:
    name = str(column).strip().lower()
    return any(term in name for term in terms)


def numeric_columns(df: pd.DataFrame) -> List[Any]:
    return [
        col for col in df.columns
        if pd.api.types.is_numeric_dtype(df[col])
        and not pd.api.types.is_bool_dtype(df[col])
    ]


# ---------------- DATA QUALITY ANALYSIS ----------------

def analyze(df: pd.DataFrame) -> List[dict]:
    """
    Profile common data quality problems.

    This is a heuristic profiler, not a domain-specific validation engine.
    Date columns are identified by their names; values are parsed for review,
    but ambiguous date strings are not automatically changed.
    """
    issues: List[dict] = []

    if df.empty and len(df.columns) == 0:
        return issues

    rows = max(int(df.shape[0]), 1)
    cells = max(int(df.shape[0] * df.shape[1]), 1)

    # Missing values
    missing = int(df.isna().sum().sum())
    if missing:
        issues.append({
            "type": "Missing values",
            "count": missing,
            "description": (
                "Cells with no value. Cleaning may fill numeric blanks with "
                "the median and text blanks with the most common value."
            ),
        })

    # Exact duplicate rows
    duplicates = int(df.duplicated().sum())
    if duplicates:
        issues.append({
            "type": "Duplicate rows",
            "count": duplicates,
            "description": "Rows that exactly repeat an earlier row.",
        })

    # Fully empty rows / columns
    blank_rows = int(df.isna().all(axis=1).sum())
    if blank_rows:
        issues.append({
            "type": "Empty rows",
            "count": blank_rows,
            "description": "Rows that contain no values.",
        })

    blank_cols = [str(col) for col in df.columns if df[col].isna().all()]
    if blank_cols:
        issues.append({
            "type": "Empty columns",
            "count": len(blank_cols),
            "description": "Columns containing no values: " + ", ".join(blank_cols),
        })

    # Leading/trailing whitespace and inconsistent capitalization
    whitespace_cells = 0
    mixed_case_cells = 0
    mixed_case_columns = []

    for col in df.columns:
        if not is_text_column(df[col]):
            continue

        series = df[col].dropna().astype(str)
        if series.empty:
            continue

        whitespace_cells += int((series != series.str.strip()).sum())

        # Count cells that are neither all-lower nor all-upper. This is a
        # useful review signal, but proper names and IDs may legitimately vary.
        has_letters = series.str.contains(r"[A-Za-z]", regex=True)
        candidate = series[has_letters]
        mixed_mask = (
            (candidate.str.lower() != candidate)
            & (candidate.str.upper() != candidate)
        )
        mixed_case_cells += int(mixed_mask.sum())
        if mixed_mask.any():
            mixed_case_columns.append(str(col))

    if whitespace_cells:
        issues.append({
            "type": "Extra whitespace",
            "count": whitespace_cells,
            "description": "Text cells with leading or trailing spaces.",
        })

    if mixed_case_cells:
        issues.append({
            "type": "Mixed capitalization",
            "count": mixed_case_cells,
            "description": (
                "Text values contain mixed capitalization in column(s): "
                + ", ".join(mixed_case_columns)
                + ". Review before standardizing; names and codes may be case-sensitive."
            ),
        })

    # Date-like columns: identify by column name and count unparseable nonblank values.
    date_terms = ["date", "time", "dob", "created", "updated", "timestamp"]
    date_candidates = []
    invalid_date_values = 0
    ambiguous_date_values = 0

    for col in df.columns:
        if not column_name_matches(col, date_terms):
            continue

        date_candidates.append(str(col))
        values = df[col].dropna()
        for value in values:
            text_value = str(value).strip()
            if not text_value:
                continue

            parsed = pd.to_datetime(text_value, errors="coerce")
            if pd.isna(parsed):
                invalid_date_values += 1
                continue

            # Flag common slash-separated date strings where both day and month
            # could be interpreted in either order (e.g. 03/04/2025).
            if re.match(r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$", text_value):
                parts = re.split(r"[/-]", text_value)
                first, second = int(parts[0]), int(parts[1])
                if 1 <= first <= 12 and 1 <= second <= 12 and first != second:
                    ambiguous_date_values += 1

    if date_candidates:
        issues.append({
            "type": "Date columns to review",
            "count": len(date_candidates),
            "description": (
                "Date-like columns detected: " + ", ".join(date_candidates)
                + ". Values are checked for parseability; formats are not automatically rewritten."
            ),
        })

    if invalid_date_values:
        issues.append({
            "type": "Invalid date values",
            "count": invalid_date_values,
            "description": "Nonblank values in date-like columns that could not be parsed as dates.",
        })

    if ambiguous_date_values:
        issues.append({
            "type": "Ambiguous date values",
            "count": ambiguous_date_values,
            "description": (
                "Slash-separated dates where day/month order may be ambiguous. "
                "Confirm the source convention before standardizing."
            ),
        })

    # Domain-oriented numeric checks based on column names.
    # These are warnings for common business data, not universal rules.
    negative_values = 0
    negative_columns = []
    zero_values = 0
    zero_columns = []

    negative_terms = ["quantity", "qty", "price", "amount", "total", "sales", "cost", "revenue", "stock", "count"]
    zero_terms = ["price", "amount", "total", "sales", "cost", "revenue"]

    for col in numeric_columns(df):
        series = df[col].dropna()
        if column_name_matches(col, negative_terms):
            count = int((series < 0).sum())
            if count:
                negative_values += count
                negative_columns.append(str(col))

        if column_name_matches(col, zero_terms):
            count = int((series == 0).sum())
            if count:
                zero_values += count
                zero_columns.append(str(col))

    if negative_values:
        issues.append({
            "type": "Negative business values",
            "count": negative_values,
            "description": (
                "Negative values found in business-related numeric column(s): "
                + ", ".join(negative_columns)
                + ". They may be valid returns/refunds; review against your rules."
            ),
        })

    if zero_values:
        issues.append({
            "type": "Zero business values",
            "count": zero_values,
            "description": (
                "Zero values found in business-related numeric column(s): "
                + ", ".join(zero_columns)
                + ". Review whether zero is valid for these fields."
            ),
        })

    return issues


# ---------------- DATA QUALITY SCORE ----------------

def quality_score(df: pd.DataFrame) -> int:
    """
    Calculate a transparent heuristic score from 0 to 100.

    Penalties use rates so larger datasets are not penalized simply for having
    more rows. Several issues may overlap, so the total penalty is capped.
    """
    if df.empty or len(df.columns) == 0:
        return 0

    row_count = max(int(len(df)), 1)
    cell_count = max(int(df.shape[0] * df.shape[1]), 1)

    missing_rate = float(df.isna().sum().sum()) / cell_count
    duplicate_rate = float(df.duplicated().sum()) / row_count
    blank_row_rate = float(df.isna().all(axis=1).sum()) / row_count

    issue_counts = {item["type"]: int(item["count"]) for item in analyze(df)}
    whitespace_rate = issue_counts.get("Extra whitespace", 0) / cell_count
    mixed_case_rate = issue_counts.get("Mixed capitalization", 0) / cell_count
    invalid_date_rate = issue_counts.get("Invalid date values", 0) / row_count
    ambiguous_date_rate = issue_counts.get("Ambiguous date values", 0) / row_count
    negative_rate = issue_counts.get("Negative business values", 0) / cell_count
    zero_rate = issue_counts.get("Zero business values", 0) / cell_count

    penalty = (
        missing_rate * 35
        + duplicate_rate * 25
        + blank_row_rate * 10
        + whitespace_rate * 8
        + mixed_case_rate * 5
        + min(invalid_date_rate, 1.0) * 20
        + min(ambiguous_date_rate, 1.0) * 8
        + negative_rate * 10
        + zero_rate * 5
    )

    # A dataset with detected quality issues should not receive a perfect score
    # simply because each issue represents a small percentage of a large file.
    if issue_counts:
        penalty = max(penalty, min(15.0, len(issue_counts) * 1.5))

    return max(0, min(100, int(round(100 - min(penalty, 100)))))


# ---------------- ROOT API ----------------

@app.get("/")
def root():
    return {
        "message": "CSV Compass Smart Data Doctor API",
        "version": app.version,
        "docs": "/docs",
    }


# ---------------- UPLOAD CSV ----------------

@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")

    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="CSV exceeds the 25 MB local MVP limit.",
        )

    if not raw:
        raise HTTPException(status_code=400, detail="The uploaded CSV is empty.")

    try:
        df = pd.read_csv(io.BytesIO(raw))
    except UnicodeDecodeError:
        try:
            df = pd.read_csv(io.BytesIO(raw), encoding="latin-1")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not read CSV: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {exc}")

    if len(df.columns) == 0:
        raise HTTPException(status_code=400, detail="The CSV has no columns.")

    # Normalize non-finite numeric values as missing values for analysis/preview.
    df = df.replace([np.inf, -np.inf], np.nan)

    dataset_id = str(uuid.uuid4())
    DATASETS[dataset_id] = {
        "filename": file.filename,
        "original": df.copy(),
        "cleaned": None,
        "log": [],
    }

    return {
        "id": dataset_id,
        "filename": file.filename,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "score": quality_score(df),
        "issues": analyze(df),
        "preview": safe_preview(df),
        "column_names": [str(col) for col in df.columns],
    }


# ---------------- CLEAN DATASET ----------------

@app.post("/api/clean/{dataset_id}")
def clean_dataset(dataset_id: str, remove_duplicates: bool = True):
    item = DATASETS.get(dataset_id)
    if not item:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found. Please upload it again.",
        )

    # Always clean a copy of the original dataset.
    df = item["original"].copy()
    log = []
    before_rows, before_cols = df.shape

    # Trim leading/trailing whitespace in text cells.
    trim_count = 0
    for col in df.select_dtypes(include=["object", "string"]).columns:
        old = df[col].copy()
        new = old.map(
            lambda value: value.strip() if isinstance(value, str) else value
        )
        trim_count += int(
            (old.fillna("__NULL__") != new.fillna("__NULL__")).sum()
        )
        df[col] = new

    if trim_count:
        log.append(f"Trimmed leading/trailing whitespace in {trim_count} cell(s).")

    # Normalize infinities to missing values before removing/filling.
    df = df.replace([np.inf, -np.inf], np.nan)

    # Remove fully empty rows.
    empty_rows = int(df.isna().all(axis=1).sum())
    if empty_rows:
        df = df.loc[~df.isna().all(axis=1)].copy()
        log.append(f"Removed {empty_rows} fully empty row(s).")

    # Remove fully empty columns.
    empty_cols = [col for col in df.columns if df[col].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
        log.append(
            f"Removed {len(empty_cols)} fully empty column(s): "
            f"{', '.join(map(str, empty_cols))}."
        )

    # Remove exact duplicate rows, keeping the first occurrence.
    if remove_duplicates:
        duplicates = int(df.duplicated().sum())
        if duplicates:
            df = df.drop_duplicates().copy()
            log.append(
                f"Removed {duplicates} exact duplicate row(s); kept the first occurrence."
            )

    # Fill missing values. The action is logged for transparency.
    for col in df.columns:
        count = int(df[col].isna().sum())
        if count == 0:
            continue

        if pd.api.types.is_numeric_dtype(df[col]):
            value = df[col].median()
            if pd.notna(value):
                df[col] = df[col].fillna(value)
                log.append(
                    f"Filled {count} missing value(s) in numeric column '{col}' "
                    f"using its median ({value})."
                )
            else:
                log.append(
                    f"Left missing values in '{col}' because no numeric fill value was available."
                )
        else:
            modes = df[col].dropna().mode()
            if len(modes):
                value = modes.iloc[0]
                df[col] = df[col].fillna(value)
                log.append(
                    f"Filled {count} missing value(s) in text column '{col}' "
                    f"using its most common value ({value})."
                )
            else:
                log.append(
                    f"Left missing values in '{col}' because no fill value was available."
                )

    if not log:
        log.append("No automatic changes were needed.")

    item["cleaned"] = df
    item["log"] = log

    return {
        "rows_before": int(before_rows),
        "rows_after": int(df.shape[0]),
        "columns_before": int(before_cols),
        "columns_after": int(df.shape[1]),
        "score_before": quality_score(item["original"]),
        "score_after": quality_score(df),
        "issues_after": analyze(df),
        "changes": log,
        "preview": safe_preview(df),
        "remaining_missing": int(df.isna().sum().sum()),
        "download_url": f"/api/download/{dataset_id}",
    }


# ---------------- DOWNLOAD CLEANED CSV ----------------

@app.get("/api/download/{dataset_id}")
def download_csv(dataset_id: str):
    item = DATASETS.get(dataset_id)
    if not item or item["cleaned"] is None:
        raise HTTPException(
            status_code=404,
            detail="Clean the dataset before downloading.",
        )

    stream = io.StringIO()
    item["cleaned"].to_csv(stream, index=False)
    stream.seek(0)

    name = item["filename"].rsplit(".", 1)[0] + "_cleaned.csv"
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


# ---------------- DELETE DATASET ----------------

@app.delete("/api/dataset/{dataset_id}")
def delete_dataset(dataset_id: str):
    DATASETS.pop(dataset_id, None)
    return {
        "message": "Dataset removed from this server's temporary memory."
    }
