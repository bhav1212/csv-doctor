import csv
import json
from zipfile import BadZipFile

import streamlit as st

from csvdoctor.cleaner import clean, load
from csvdoctor.diagnosis import CHOICES, EXAMPLE, plan, profile, script

st.set_page_config(page_title="CSV Doctor")
st.title("CSV Doctor")
st.write(
    "Inspect a table before changing it. Keep the report, the cleaned data and the exact code that produced it."
)
file = st.file_uploader("UTF-8 CSV or Excel workbook", type=["csv", "xlsx"])
if st.button("Profile file" if file else "Run example", type="primary"):
    st.session_state.pop("profiled", None)
    try:
        frame = (
            load(file.getvalue(), file.name) if file else load(EXAMPLE, "sample.csv")
        )
        samples = []
        st.session_state["profiled"] = (frame, profile(frame, samples=samples), samples)
    except (csv.Error, ValueError, OSError, BadZipFile) as exc:
        st.error(str(exc))
if "profiled" in st.session_state:
    frame, report, samples = st.session_state["profiled"]
    st.subheader("Findings to review")
    st.caption(
        f"{len(frame)} rows, {len(frame.columns)} columns. Nothing is changed by default."
    )
    if report["issues"]:
        st.dataframe(report["issues"], hide_index=True)
        selected = st.selectbox(
            "Preview affected rows for a finding",
            range(len(samples)),
            index=None,
            format_func=lambda i: (
                f"{report['issues'][i]['column']} / {report['issues'][i]['issue']}"
            ),
        )
        if selected is not None:
            st.caption(
                "First five matches at most. These samples stay out of the JSON report."
            )
            st.dataframe(frame.iloc[samples[selected]])
    else:
        st.info("No supported issue detected. This is not a guarantee of data quality.")
    selection = st.multiselect("Apply these transformations", CHOICES)
    actions = plan(report, selection)
    st.subheader("Result preview")
    result = clean(frame, actions)
    st.dataframe(result.head(12), hide_index=True)
    a, b, c = st.columns(3)
    a.download_button("Report JSON", json.dumps(report, indent=2), "report.json")
    b.download_button("Cleaning script", script(actions), "clean.py")
    c.download_button("Cleaned CSV", result.to_csv(index=False), "cleaned.csv")
