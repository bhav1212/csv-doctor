import csv
import json
from zipfile import BadZipFile

import streamlit as st

from csvdoctor.cleaner import clean, load, worksheet_names
from csvdoctor.diagnosis import CHOICES, EXAMPLE, plan, profile, script

st.set_page_config(page_title="CSV Doctor")
st.title("CSV Doctor")
st.write(
    "Inspect a table before changing it. Keep the report, the cleaned data and the exact code that produced it."
)


def clear_profile():
    st.session_state.pop("profiled", None)


file = st.file_uploader(
    "UTF-8 CSV or Excel workbook", type=["csv", "xlsx"], on_change=clear_profile
)
sheet = None
if file and file.name.lower().endswith(".xlsx"):
    try:
        names = worksheet_names(file.getvalue())
    except (ValueError, OSError, BadZipFile) as exc:
        st.error(str(exc))
        st.stop()
    sheet = st.selectbox("Worksheet", names, on_change=clear_profile)

if st.button("Profile file" if file else "Run example", type="primary"):
    st.session_state.pop("profiled", None)
    try:
        frame = (
            load(file.getvalue(), file.name, sheet)
            if file
            else load(EXAMPLE, "sample.csv")
        )
        st.session_state["profiled"] = (frame, profile(frame))
    except (csv.Error, ValueError, OSError, BadZipFile) as exc:
        st.error(str(exc))
if "profiled" in st.session_state:
    frame, report = st.session_state["profiled"]
    st.subheader("Findings to review")
    st.caption(
        f"{len(frame)} rows, {len(frame.columns)} columns. Nothing is changed by default."
    )
    if report["issues"]:
        st.dataframe(report["issues"], hide_index=True)
    else:
        st.info("No supported issue detected. This is not a guarantee of data quality.")
    selection = st.multiselect("Apply these transformations", CHOICES)
    actions = plan(report, selection)
    if sheet is not None:
        actions["sheet"] = sheet
    st.subheader("Result preview")
    result = clean(frame, actions)
    st.dataframe(result.head(12), hide_index=True)
    a, b, c = st.columns(3)
    a.download_button("Report JSON", json.dumps(report, indent=2), "report.json")
    b.download_button("Cleaning script", script(actions), "clean.py")
    c.download_button("Cleaned CSV", result.to_csv(index=False), "cleaned.csv")
