"""Interactive payment investigation dashboard."""

import streamlit as st

from payment_investigator.dashboard_client import (
    get_failed_transactions,
    get_history,
    get_history_entry,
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

st.metric("Failed transactions loaded", len(transactions))

transaction_map = {
    item["transaction_id"]: item
    for item in transactions
}

st.subheader("Failed transactions")
st.dataframe(transactions)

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
        ids = [item["investigation_id"] for item in history]
        selected = st.selectbox("Saved investigation", ids)

        if st.button("Open investigation"):
            entry = get_history_entry(selected)
            if entry["answer"]:
                st.text(entry["answer"]["answer"])
                st.json(entry["answer"]["procedure_citations"])
            else:
                st.write(entry["report"]["summary"])
                st.json(entry["report"]["observed_facts"])

except RuntimeError as exc:
    st.error(str(exc))
