import json
import os

import gspread
from google.oauth2.service_account import Credentials
from sqlalchemy.orm import Session

from models import CheckIn

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
]

HEADER_ROW = ["Date", "Time", "Category", "Task"]


def _get_client() -> gspread.Client:
    """
    Builds an authenticated gspread client from the service account
    JSON stored (as a raw JSON string) in the GOOGLE_SHEETS_CREDENTIALS
    env var. Using an env var instead of a file path means local dev
    and Render/Railway work identically — nothing but env var setup
    changes between them.
    """
    raw_creds = os.environ.get("GOOGLE_SHEETS_CREDENTIALS")
    if not raw_creds:
        raise RuntimeError(
            "GOOGLE_SHEETS_CREDENTIALS env var is not set. "
            "Paste the full contents of your service account JSON key into it."
        )

    creds_dict = json.loads(raw_creds)
    credentials = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    return gspread.authorize(credentials)


def _get_worksheet() -> gspread.Worksheet:
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    if not sheet_id:
        raise RuntimeError("GOOGLE_SHEET_ID env var is not set.")

    client = _get_client()
    sheet = client.open_by_key(sheet_id)
    worksheet = sheet.sheet1

    # Insert the header if it's missing — checking actual row contents
    # rather than worksheet.row_count, which reflects the sheet's grid
    # size (Google defaults to 1000) and is never a reliable signal of
    # whether data/headers exist.
    existing_header = worksheet.row_values(1)
    if existing_header != HEADER_ROW:
        worksheet.insert_row(HEADER_ROW, index=1)

    return worksheet


def sync_to_sheets(db: Session) -> int:
    """
    Appends all unsynced CheckIn rows to the Google Sheet, then marks
    them synced. Returns the number of rows synced.

    Raises whatever exception occurs (auth failure, network error,
    etc.) — callers decide how to handle/display that; this function
    doesn't swallow errors, since a silent sync failure is worse than
    a visible one for a "did my data actually go to the sheet" tool.
    """
    unsynced = (
        db.query(CheckIn)
        .filter(CheckIn.synced.is_(False))
        .order_by(CheckIn.timestamp.asc())
        .all()
    )

    if not unsynced:
        return 0

    worksheet = _get_worksheet()

    rows = []
    for entry in unsynced:
        rows.append([
            entry.timestamp.strftime("%Y-%m-%d"),
            entry.timestamp.strftime("%H:%M:%S"),
            entry.category,
            entry.task,
        ])

    worksheet.append_rows(rows, value_input_option="USER_ENTERED")

    for entry in unsynced:
        entry.synced = True
    db.commit()

    return len(unsynced)
