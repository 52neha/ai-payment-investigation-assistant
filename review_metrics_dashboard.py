"""Visualize saved investigation review metrics."""

import pandas as pd
import streamlit as st

from payment_investigator.dashboard_client import get_review_metrics

st.set_page_config(page_title="Investigation Review Metrics", layout="wide")
st.title("Investigation Review Metrics")

try:
    metrics = get_review_metrics()
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()

left, middle, right = st.columns(3)
left.metric("Total investigations", metrics["total"])
middle.metric("Awaiting review", metrics["by_status"]["awaiting_review"])
hours = metrics["average_hours_to_close"]
right.metric("Average hours to close", f"{hours:.1f}" if hours is not None else "—")

st.subheader("Investigations by status")
status_df = pd.DataFrame(
    list(metrics["by_status"].items()), columns=["Status", "Count"]
).set_index("Status")
st.bar_chart(status_df)

st.subheader("Investigations created in the last 30 days")
if metrics["daily"]:
    daily_df = pd.DataFrame(metrics["daily"])
    daily_df["day"] = pd.to_datetime(daily_df["day"])
    st.line_chart(daily_df.set_index("day")["count"])
else:
    st.info("No investigations in this period.")

st.caption("Dates use UTC. Time to close runs from creation to confirmation or dismissal.")
