"""Optional instructor log: appends one row per completed interview to a
Google Sheet via a service account. Fully optional — if the
`gcp_service_account` / `SHEET_ID` secrets are absent, every call here is a
silent no-op so the app works fine without Sheets configured.
"""

from datetime import datetime

import streamlit as st

_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",
]


def sheets_configured() -> bool:
    return "gcp_service_account" in st.secrets and bool(st.secrets.get("SHEET_ID"))


def log_interview(student_name: str, persona_label: str, turn_count: int, transcript_text: str) -> None:
    if not sheets_configured():
        return
    try:
        import gspread
        from google.oauth2.service_account import Credentials

        creds = Credentials.from_service_account_info(
            dict(st.secrets["gcp_service_account"]), scopes=_SCOPES
        )
        gc = gspread.authorize(creds)
        sheet = gc.open_by_key(st.secrets["SHEET_ID"]).sheet1
        sheet.append_row(
            [
                student_name,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                persona_label,
                turn_count,
                transcript_text,
            ]
        )
    except Exception:
        # Logging must never break the student's session. Errors land in the
        # Streamlit Cloud app logs (stdout) for the instructor to notice.
        print("sheets.log_interview failed", flush=True)
