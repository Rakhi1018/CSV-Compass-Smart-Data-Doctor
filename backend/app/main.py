
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

import pandas as pd
import numpy as np
import io
import uuid
from typing import Dict


app = FastAPI(
    title="CSV Compass — Smart Data Doctor",
    version="1.0.1"
)


# ---------------- CORS CONFIGURATION ----------------

app.add_middleware(
    CORSMiddleware,
   allow_origins=[
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://csv-compass-smart-data-doctor-kw99.vercel.app",
],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- TEMPORARY DATA STORAGE ----------------

DATASETS: Dict[str, dict] = {}


# ---------------- JSON SAFE PREVIEW ----------------

def safe_preview(df: pd.DataFrame, rows: int = 12):
    """
    Convert pandas values into JSON-safe Python values.
    NaN, infinity and missing values become None (JSON null).
    """

    preview_df = df.head(rows).copy()

    # Convert positive and negative infinity to missing values
    preview_df = preview_df.replace(
        [np.inf, -np.inf],
        np.nan
    )

    # Convert columns to object type so missing values
    # can be replaced with Python None
    preview_df = preview_df.astype(object)

    # Replace all pandas/numpy missing values with None
    preview_df = preview_df.where(
        pd.notna(preview_df),
        None
    )

    return preview_df.to_dict(orient="records")


# ---------------- DATA QUALITY SCORE ----------------

def quality_score(df: pd.DataFrame) -> int:

    if df.empty or len(df.columns) == 0:
        return 0

    cells = max(
        int(df.shape[0] * df.shape[1]),
        1
    )

    missing_ratio = (
        float(df.isna().sum().sum()) / cells
    )

    duplicate_ratio = (
        float(df.duplicated().sum()) /
        max(len(df), 1)
    )

    blank_rows = (
        int(df.isna().all(axis=1).sum()) /
        max(len(df), 1)
    )

    penalty = min(
        75,
        missing_ratio * 45
        + duplicate_ratio * 25
        + blank_rows * 5
    )

    return max(
        0,
        min(100, round(100 - penalty))
    )


# ---------------- DATA ANALYSIS ----------------

def analyze(df: pd.DataFrame):

    issues = []

    # Missing values
    missing = int(df.isna().sum().sum())

    if missing:
        issues.append({
            "type": "Missing values",
            "count": missing,
            "description": (
                "Cells with no value. Numeric blanks may be "
                "filled with the median; text blanks with "
                "the most common value when available."
            )
        })

    # Duplicate rows
    duplicates = int(df.duplicated().sum())

    if duplicates:
        issues.append({
            "type": "Duplicate rows",
            "count": duplicates,
            "description": (
                "Rows that exactly repeat an earlier row."
            )
        })

    # Empty rows
    blank_rows = int(
        df.isna().all(axis=1).sum()
    )

    if blank_rows:
        issues.append({
            "type": "Empty rows",
            "count": blank_rows,
            "description": (
                "Rows that contain no values."
            )
        })

    # Empty columns
    blank_cols = [
        str(col)
        for col in df.columns
        if df[col].isna().all()
    ]

    if blank_cols:
        issues.append({
            "type": "Empty columns",
            "count": len(blank_cols),
            "description": (
                "Columns containing no values: "
                + ", ".join(blank_cols)
            )
        })

    # Extra whitespace and mixed capitalization
    whitespace = 0
    mixed_case_cols = []

    for col in df.select_dtypes(
        include=["object", "string"]
    ).columns:

        series = df[col].dropna().astype(str)

        whitespace += int(
            (series != series.str.strip()).sum()
        )

        if (
            len(series)
            and (series.str.lower() != series).any()
            and (series.str.upper() != series).any()
        ):
            mixed_case_cols.append(str(col))

    if whitespace:
        issues.append({
            "type": "Extra whitespace",
            "count": whitespace,
            "description": (
                "Text values with leading or trailing spaces."
            )
        })

    if mixed_case_cols:
        issues.append({
            "type": "Mixed capitalization",
            "count": len(mixed_case_cols),
            "description": (
                "Possible inconsistent capitalization in: "
                + ", ".join(mixed_case_cols)
                + ". Review before standardizing; names "
                "and codes may be case-sensitive."
            )
        })

    # Date columns to review
    date_candidates = []

    for col in df.columns:

        name = str(col).lower()

        if any(
            word in name
            for word in [
                "date",
                "time",
                "dob",
                "created",
                "updated"
            ]
        ):
            date_candidates.append(str(col))

    if date_candidates:
        issues.append({
            "type": "Date columns to review",
            "count": len(date_candidates),
            "description": (
                "Date-like columns detected: "
                + ", ".join(date_candidates)
                + ". Date formats are not automatically "
                "rewritten to avoid ambiguous day/month values."
            )
        })

    return issues


# ---------------- ROOT API ----------------

@app.get("/")
def root():

    return {
        "message": "CSV Compass Smart Data Doctor API",
        "docs": "/docs"
    }


# ---------------- UPLOAD CSV ----------------

@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):

    if (
        not file.filename
        or not file.filename.lower().endswith(".csv")
    ):
        raise HTTPException(
            status_code=400,
            detail="Please upload a .csv file."
        )

    raw = await file.read()

    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="CSV exceeds the 25 MB local MVP limit."
        )

    try:
        df = pd.read_csv(
            io.BytesIO(raw)
        )

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read CSV: {exc}"
        )

    if len(df.columns) == 0:
        raise HTTPException(
            status_code=400,
            detail="The CSV has no columns."
        )

    dataset_id = str(uuid.uuid4())

    DATASETS[dataset_id] = {
        "filename": file.filename,
        "original": df.copy(),
        "cleaned": None,
        "log": []
    }

    return {
        "id": dataset_id,
        "filename": file.filename,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "score": quality_score(df),
        "issues": analyze(df),
        "preview": safe_preview(df),
        "column_names": [
            str(col)
            for col in df.columns
        ]
    }


# ---------------- CLEAN DATASET ----------------

@app.post("/api/clean/{dataset_id}")
def clean_dataset(
    dataset_id: str,
    remove_duplicates: bool = True
):

    item = DATASETS.get(dataset_id)

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found. Please upload it again."
        )

    # Always clean a copy of the original dataset
    df = item["original"].copy()

    log = []

    before_rows, before_cols = df.shape

    # Trim leading and trailing whitespace
    trim_count = 0

    for col in df.select_dtypes(
        include=["object", "string"]
    ).columns:

        old = df[col].copy()

        new = old.map(
            lambda value:
                value.strip()
                if isinstance(value, str)
                else value
        )

        trim_count += int(
            (old.fillna("__NULL__") !=
             new.fillna("__NULL__")).sum()
        )

        df[col] = new

    if trim_count:
        log.append(
            f"Trimmed leading/trailing whitespace "
            f"in {trim_count} cell(s)."
        )

    # Remove fully empty rows
    empty_rows = int(
        df.isna().all(axis=1).sum()
    )

    if empty_rows:

        df = df.loc[
            ~df.isna().all(axis=1)
        ].copy()

        log.append(
            f"Removed {empty_rows} fully empty row(s)."
        )

    # Remove fully empty columns
    empty_cols = [
        col
        for col in df.columns
        if df[col].isna().all()
    ]

    if empty_cols:

        df = df.drop(
            columns=empty_cols
        )

        log.append(
            f"Removed {len(empty_cols)} fully empty "
            f"column(s): {', '.join(map(str, empty_cols))}."
        )

    # Remove duplicate rows
    if remove_duplicates:

        duplicates = int(
            df.duplicated().sum()
        )

        if duplicates:

            df = df.drop_duplicates().copy()

            log.append(
                f"Removed {duplicates} exact duplicate "
                f"row(s); kept the first occurrence."
            )

    # Fill missing values where a reasonable value exists
    for col in df.columns:

        count = int(
            df[col].isna().sum()
        )

        if count == 0:
            continue

        if pd.api.types.is_numeric_dtype(df[col]):

            value = df[col].median()

            if pd.notna(value):

                df[col] = df[col].fillna(value)

                log.append(
                    f"Filled {count} missing value(s) "
                    f"in numeric column '{col}' using "
                    f"its median ({value})."
                )

            else:

                log.append(
                    f"Left missing values in '{col}' "
                    f"unchanged because no safe numeric "
                    f"fill value was available."
                )

        else:

            modes = df[col].dropna().mode()

            if len(modes):

                value = modes.iloc[0]

                df[col] = df[col].fillna(value)

                log.append(
                    f"Filled {count} missing value(s) "
                    f"in text column '{col}' using its "
                    f"most common value ({value})."
                )

            else:

                log.append(
                    f"Left missing values in '{col}' "
                    f"unchanged because no safe fill "
                    f"value was available."
                )

    if not log:

        log.append(
            "No automatic changes were needed. "
            "The dataset already passed the available "
            "cleaning checks."
        )

    # Save cleaned version separately from original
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
        "remaining_missing": int(
            df.isna().sum().sum()
        ),
        "download_url": (
            f"/api/download/{dataset_id}"
        )
    }


# ---------------- DOWNLOAD CLEANED CSV ----------------

@app.get("/api/download/{dataset_id}")
def download_csv(dataset_id: str):

    item = DATASETS.get(dataset_id)

    if (
        not item
        or item["cleaned"] is None
    ):
        raise HTTPException(
            status_code=404,
            detail="Clean the dataset before downloading."
        )

    stream = io.StringIO()

    item["cleaned"].to_csv(
        stream,
        index=False
    )

    stream.seek(0)

    name = (
        item["filename"].rsplit(".", 1)[0]
        + "_cleaned.csv"
    )

    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                f'attachment; filename="{name}"'
        }
    )


# ---------------- DELETE DATASET ----------------

@app.delete("/api/dataset/{dataset_id}")
def delete_dataset(dataset_id: str):

    DATASETS.pop(
        dataset_id,
        None
    )

    return {
        "message":
            "Dataset removed from this server's temporary memory."
    }
