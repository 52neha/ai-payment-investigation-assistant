"""Visual dashboard for payment procedure retrieval evaluation."""

import json
from pathlib import Path
from time import perf_counter

import pandas as pd
import streamlit as st

from payment_investigator.hybrid_search import (
    lexical_search,
    semantic_search,
    hybrid_search,
)

DATA_PATH = Path(__file__).resolve().parent / "data" / "evaluation_queries.json"

st.set_page_config(
    page_title="Payment Retrieval Dashboard",
    layout="wide",
)

st.title("AI Payment Retrieval Dashboard")
st.write("Compare retrieval methods using labeled payment procedure queries.")

top_k = st.slider("Number of retrieved procedures", 1, 5, 3)

queries = json.loads(DATA_PATH.read_text(encoding="utf-8"))

methods = {
    "Lexical": lexical_search,
    "Semantic": semantic_search,
    "Hybrid": hybrid_search,
}

if st.button("Run evaluation"):
    rows = []

    with st.spinner("Evaluating retrieval methods..."):
        for method, search in methods.items():
            for item in queries:
                relevant = set(item["relevant_ids"])

                start = perf_counter()
                results = search(item["query"], top_k=top_k)
                latency = (perf_counter() - start) * 1000

                retrieved = {r.procedure_id for r in results}
                hits = len(retrieved & relevant)

                rows.append({
                    "Method": method,
                    "Query": item["query"],
                    "Precision": hits / top_k,
                    "Recall": hits / len(relevant) if relevant else 0,
                    "Latency (ms)": latency,
                    "Retrieved IDs": ", ".join(
                        r.procedure_id for r in results
                    ),
                })

    st.session_state["results"] = rows
    st.session_state["evaluated_k"] = top_k

if "results" in st.session_state:
    df = pd.DataFrame(st.session_state["results"])
    evaluated_k = st.session_state["evaluated_k"]

    st.caption(f"Results for top k = {evaluated_k}")

    summary = df.groupby("Method")[
        ["Precision", "Recall", "Latency (ms)"]
    ].mean()

    st.subheader("Average retrieval metrics")
    st.dataframe(summary.round(3))

    st.subheader(f"Precision@{evaluated_k}")
    st.bar_chart(summary[["Precision"]])

    st.subheader(f"Recall@{evaluated_k}")
    st.bar_chart(summary[["Recall"]])

    st.subheader("Average latency")
    st.bar_chart(summary[["Latency (ms)"]])

    st.subheader("Query-level results")
    st.dataframe(df)
else:
    st.info("Select Run evaluation to view results.")