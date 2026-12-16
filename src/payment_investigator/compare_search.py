"""Print side-by-side procedure retrieval results for one query."""

import argparse

from payment_investigator.hybrid_search import (
    SearchResult,
    hybrid_search,
    lexical_search,
    semantic_search,
)


def print_results(label: str, results: list[SearchResult]) -> None:
    print(f"\n{label}")
    print("=" * len(label))
    if not results:
        print("No matching procedures.")
        return
    for rank, result in enumerate(results, start=1):
        print(
            f"{rank}. {result.procedure_id} — {result.title} "
            f"(score={result.score:.4f})"
        )
        print(f"   Source: {result.source} [{result.chunk_id}]")
        excerpt = result.excerpt.replace("\n", " ")
        print(f"   {excerpt[:240]}{'...' if len(excerpt) > 240 else ''}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare lexical, pgvector semantic, and hybrid search."
    )
    parser.add_argument("query", nargs="+", help="Search question or issue description")
    parser.add_argument("--top-k", type=int, default=3, choices=range(1, 11))
    args = parser.parse_args()
    query = " ".join(args.query)

    print(f"Query: {query}")
    print_results("Lexical TF-IDF", lexical_search(query, args.top_k))
    print_results("Semantic pgvector", semantic_search(query, args.top_k))
    print_results("Hybrid RRF", hybrid_search(query, args.top_k))


if __name__ == "__main__":
    main()
