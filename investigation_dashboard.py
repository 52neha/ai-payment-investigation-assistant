"""Interactive payment investigation dashboard."""

import pandas as pd
import pandas as pd
import streamlit as st

from payment_investigator.report_export import build_csv_export, build_json_export

from payment_investigator.dashboard_client import (
    get_failed_transactions,
    get_history,
    get_history_entry,
    get_review,
    update_review,
    run_workflow,
)

st.set_page_config(
    page_title="Payment Investigation Assistant",
    layout="wide",
)

st.title("AI Payment Investigation Assistant")
st.write("Investigate synthetic payment failures using evidence.")

try:
    transactions = get_failed_transactions()
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()

if not transactions:
    st.info("No failed transactions found.")
    st.stop()

transaction_df = pd.DataFrame(transactions)
transaction_df["created_at"] = pd.to_datetime(transaction_df["created_at"], utc=True)
transaction_df["date"] = transaction_df["created_at"].dt.date
transaction_df["error_filter"] = transaction_df["error_code"].fillna("Unknown")

st.subheader("Filter failed transactions")
processor_options = ["All"] + sorted(transaction_df["processor"].dropna().unique())
error_options = ["All"] + sorted(transaction_df["error_filter"].unique())

filter_col1, filter_col2 = st.columns(2)
with filter_col1:
    selected_processor = st.selectbox("Processor", processor_options)
with filter_col2:
    selected_error = st.selectbox("Error code", error_options)

start_date = transaction_df["date"].min()
end_date = transaction_df["date"].max()
date_range = st.date_input("Date range", value=(start_date, end_date))
if isinstance(date_range, tuple):
    range_start = date_range[0] or start_date
    range_end = date_range[1] or end_date
else:
    range_start = range_end = date_range

filtered_df = transaction_df
if selected_processor != "All":
    filtered_df = filtered_df[filtered_df["processor"] == selected_processor]
if selected_error != "All":
    filtered_df = filtered_df[filtered_df["error_filter"] == selected_error]
filtered_df = filtered_df[
    filtered_df["date"].between(range_start, range_end)
]

filtered_transactions = filtered_df.drop(columns=["date", "error_filter"])
st.metric("Failed transactions matching filters", len(filtered_transactions))
st.dataframe(filtered_transactions)

transaction_map = {
    item["transaction_id"]: item
    for item in filtered_transactions.to_dict(orient="records")
}

selected_ids = st.multiselect(
    "Select transactions",
    options=list(transaction_map),
    max_selections=50,
)

question = st.text_area(
    "Investigation question",
    value="What should we check for these payment failures?",
)

top_k = st.slider("Number of procedures", 1, 10, 3)

if st.button("Run investigation"):
    st.session_state.pop("investigation_result", None)

    if not selected_ids or len(question.strip()) < 3:
        st.warning("Select transactions and enter a question.")
    else:
        try:
            with st.spinner("Running investigation workflow..."):
                result = run_workflow(
                    selected_ids,
                    question,
                    top_k,
                )

            st.session_state["investigation_result"] = result

        except RuntimeError as exc:
            st.error(str(exc))

if "investigation_result" in st.session_state:
    result = st.session_state["investigation_result"]

    st.success(f"Investigation {result['investigation_id']}")

    st.subheader("Investigation summary")
    st.text(result["answer"])

    st.subheader("Procedure citations")

    for citation in result["procedure_citations"]:
        with st.expander(citation["title"]):
            st.write("Procedure ID:", citation["procedure_id"])
            st.write("Source:", citation["source"])
            st.write(citation["excerpt"])

st.subheader("Investigation history")

try:
    history = get_history()
    if not history:
        st.info("No saved investigations yet.")
    else:
        history_df = pd.DataFrame(history)
        history_df["created_at"] = pd.to_datetime(history_df["created_at"], utc=True)
        history_df["date"] = history_df["created_at"].dt.date

        st.write("Filter saved investigations")
        status_options = ["All"] + sorted(history_df["status"].dropna().unique())
        status_filter = st.selectbox("Review status", status_options)

        start_date = history_df["date"].min()
        end_date = history_df["date"].max()
        date_range = st.date_input(
            "Created date range",
            value=(start_date, end_date),
            key="history_date_range",
        )
        if isinstance(date_range, tuple):
            range_start = date_range[0] or start_date
            range_end = date_range[1] or end_date
        else:
            range_start = range_end = date_range

        filtered_history = history_df
        if status_filter != "All":
            filtered_history = filtered_history[
                filtered_history["status"] == status_filter
            ]
        filtered_history = filtered_history[
            filtered_history["date"].between(range_start, range_end)
        ]

        st.dataframe(
            filtered_history[
                ["investigation_id", "created_at", "status", "summary"]
            ],
            hide_index=True,
        )

        if filtered_history.empty:
            st.info("No investigations match these filters.")
        else:
            ids = filtered_history["investigation_id"].tolist()
            selected = st.selectbox("Saved investigation", ids)
            if st.button("Open investigation"):
                st.session_state["opened_investigation"] = get_history_entry(selected)
                st.session_state["opened_investigation_id"] = selected

            if st.session_state.get("opened_investigation_id") == selected:
                entry = st.session_state["opened_investigation"]
                report_data = entry.get("report") or {}
                transaction_ids = list(dict.fromkeys(
                    transaction_id
                    for fact in report_data.get("observed_facts", [])
                    for transaction_id in fact.get("transaction_ids", [])
                ))

                if entry["answer"]:
                    st.text(entry["answer"]["answer"])
                    st.json(entry["answer"]["procedure_citations"])
                else:
                    st.write(entry["report"]["summary"])
                    st.json(entry["report"]["observed_facts"])

                if transaction_ids:
                    st.subheader("Replay with a new question")
                    st.caption(
                        f"Uses the {len(transaction_ids)} transactions from this saved report."
                    )
                    with st.form(f"replay_form_{selected}"):
                        replay_question = st.text_input(
                            "New investigation question",
                            value="What additional operational guidance applies?",
                        )
                        replay_top_k = st.slider(
                            "Procedures to retrieve",
                            min_value=1,
                            max_value=10,
                            value=3,
                            key=f"replay_top_k_{selected}",
                        )
                        replay_submitted = st.form_submit_button(
                            "Run as new investigation"
                        )
                    if replay_submitted:
                        try:
                            replay_result = run_workflow(
                                transaction_ids,
                                replay_question,
                                replay_top_k,
                            )
                            st.session_state["investigation_result"] = replay_result
                            st.rerun()
                        except RuntimeError as exc:
                            st.error(str(exc))

                review = get_review(selected)
                st.write("Review status", review["status"])
                if review["review_note"]:
                    st.write("Review note", review["review_note"])
                if review["reviewed_at"]:
                    st.write("Reviewed at", review["reviewed_at"])

                st.subheader("Download investigation")
                st.download_button(
                    "Download JSON",
                    data=build_json_export(entry, review),
                    file_name=f"{selected}.json",
                    mime="application/json",
                    key=f"download_json_{selected}",
                )
                st.download_button(
                    "Download CSV",
                    data=build_csv_export(entry, review),
                    file_name=f"{selected}.csv",
                    mime="text/csv",
                    key=f"download_csv_{selected}",
                )

                options = {
                    "draft": ["awaiting_review"],
                    "awaiting_review": ["confirmed", "dismissed"],
                }.get(review["status"], [])
                if options:
                    with st.form("review_form"):
                        next_status = st.selectbox("New status", options)
                        note = st.text_area("Review note", max_chars=1000)
                        submitted = st.form_submit_button("Save review")
                    if submitted:
                        update_review(selected, next_status, note)
                        st.rerun()
except RuntimeError as exc:
    st.error(str(exc))
