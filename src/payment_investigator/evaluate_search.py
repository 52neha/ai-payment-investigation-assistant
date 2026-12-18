"""Evaluate procedure retrieval against labeled queries."""

import json
from pathlib import Path
from time import perf_counter

from payment_investigator.hybrid_search import (
    lexical_search,
    semantic_search,
    hybrid_search,
)

DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "evaluation_queries.json"
)


def evaluate_search(top_k: int = 3) -> None:
    queries = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    methods = {
        "Lexical": lexical_search,
        "Semantic": semantic_search,
        "Hybrid": hybrid_search,
    }

    for name, search in methods.items():
        precision_scores = []
        recall_scores = []
        latencies = []

        print(f"\n{name} Search")
        print("-" * 40)

        for item in queries:
            relevant = set(item["relevant_ids"])

            start = perf_counter()
            results = search(item["query"], top_k=top_k)
            elapsed_ms = (perf_counter() - start) * 1000

            retrieved = {
                result.procedure_id for result in results
            }

            hits = len(retrieved & relevant)

            precision = hits / top_k
            recall = hits / len(relevant) if relevant else 0.0

            precision_scores.append(precision)
            recall_scores.append(recall)
            latencies.append(elapsed_ms)

            print(f"Query: {item['query']}")
            print(f"Retrieved: {sorted(retrieved)}")
            print(f"Precision@{top_k}: {precision:.2f}")
            print(f"Recall@{top_k}: {recall:.2f}")

        count = len(queries)

        print(f"\nAverage precision: {sum(precision_scores) / count:.2f}")
        print(f"Average recall: {sum(recall_scores) / count:.2f}")
        print(f"Average latency: {sum(latencies) / count:.2f} ms")


if __name__ == "__main__":
    evaluate_search()