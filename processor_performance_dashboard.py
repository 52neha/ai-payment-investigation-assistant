"""Show synthetic payment performance by processor."""

import pandas as pd
import streamlit as st

from payment_investigator.dashboard_client import get_all_transactions

st.set_page_config(page_title="Processor Performance", layout="wide")
st.title("Synthetic Payment Processor Performance")
st.caption("Metrics describe the synthetic project dataset.")

try:
    transactions = get_all_transactions()
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()

if not transactions:
    st.info("The API returned no transaction records.")
    st.stop()

df = pd.DataFrame(transactions)
df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
df["is_failed"] = df["status"].eq("failed")

total = len(df)
failed = int(df["is_failed"].sum())
failure_rate = failed / total if total else 0.0

col1, col2, col3 = st.columns(3)
col1.metric("Transactions", total)
col2.metric("Failed", failed)
col3.metric("Failure rate", f"{failure_rate:.1%}")

st.subheader("Transactions by processor and status")
status_counts = (
    df.groupby(["processor", "status"])
    .size()
    .unstack(fill_value=0)
)
st.bar_chart(status_counts)

st.subheader("Failure rate by processor")
processor_metrics = (
    df.groupby("processor")
    .agg(
        transactions=("transaction_id", "count"),
        failures=("is_failed", "sum"),
    )
)
processor_metrics["failure_rate"] = (
    processor_metrics["failures"] / processor_metrics["transactions"]
)
st.dataframe(processor_metrics.style.format({"failure_rate": "{:.1%}"}))

processors = sorted(df["processor"].dropna().unique())
selected_processor = st.selectbox("Processor trend", processors)
processor_df = df[df["processor"] == selected_processor]
daily_failures = (
    processor_df.loc[processor_df["is_failed"]]
    .assign(day=lambda rows: rows["created_at"].dt.floor("D"))
    .groupby("day")
    .size()
    .rename("failures")
)

st.subheader(f"Daily failures for {selected_processor}")
if daily_failures.empty:
    st.info("No failures for this processor in the dataset.")
else:
    st.line_chart(daily_failures)

st.subheader(f"Failure codes for {selected_processor}")
errors = processor_df.loc[
    processor_df["is_failed"] & processor_df["error_code"].notna(),
    "error_code",
].value_counts()
if errors.empty:
    st.info("No failure codes for this processor.")
else:
    st.bar_chart(errors.rename("failures"))
