"""Compare lexical, semantic, and reciprocal-rank-fusion procedure retrieval."""

from dataclasses import dataclass

from payment_investigator.retrieval import Procedure, ProcedureIndex, load_procedures
from payment_investigator.vector_store import search_procedures


RRF_CONSTANT = 60


@dataclass(frozen=True, slots=True)
class SearchResult:
    procedure_id: str
    title: str
    source: str
    chunk_id: str
    excerpt: str
    score: float


def lexical_search(query: str, top_k: int = 3) -> list[SearchResult]:
    """Search the runbooks with the local TF-IDF lexical baseline."""
    matches = ProcedureIndex(load_procedures()).search(query, top_k=top_k)
    return [
        SearchResult(
            procedure_id=match.procedure.procedure_id,
            title=match.procedure.title,
            source=match.procedure.source,
            chunk_id=f"{match.procedure.procedure_id}:document",
            excerpt=match.procedure.content,
            score=match.score,
        )
        for match in matches
    ]


def semantic_search(query: str, top_k: int = 3) -> list[SearchResult]:
    """Search procedure chunks by their local sentence embeddings in pgvector."""
    rows = search_procedures(query, top_k=min(max(top_k * 3, top_k), 20))
    best_by_procedure: dict[str, SearchResult] = {}
    for chunk_id, procedure_id, title, content, source, similarity in rows:
        result = SearchResult(
            procedure_id=procedure_id,
            title=title,
            source=source,
            chunk_id=chunk_id,
            excerpt=content,
            score=float(similarity),
        )
        current = best_by_procedure.get(procedure_id)
        if current is None or result.score > current.score:
            best_by_procedure[procedure_id] = result
    return sorted(best_by_procedure.values(), key=lambda item: item.score, reverse=True)[:top_k]


def hybrid_search(query: str, top_k: int = 3) -> list[SearchResult]:
    """Fuse lexical and semantic rankings with reciprocal rank fusion (RRF)."""
    if not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10")

    lexical = lexical_search(query, top_k=10)
    semantic = semantic_search(query, top_k=10)
    procedures = {item.procedure_id: item for item in load_procedures()}
    scores: dict[str, float] = {}
    semantic_best = {item.procedure_id: item for item in semantic}

    for ranked_list in (lexical, semantic):
        for rank, result in enumerate(ranked_list, start=1):
            scores[result.procedure_id] = scores.get(result.procedure_id, 0.0) + (
                1.0 / (RRF_CONSTANT + rank)
            )

    fused: list[SearchResult] = []
    for procedure_id, score in scores.items():
        procedure = procedures[procedure_id]
        semantic_match = semantic_best.get(procedure_id)
        fused.append(
            SearchResult(
                procedure_id=procedure_id,
                title=procedure.title,
                source=procedure.source,
                chunk_id=(
                    semantic_match.chunk_id
                    if semantic_match
                    else f"{procedure_id}:document"
                ),
                excerpt=(
                    semantic_match.excerpt
                    if semantic_match
                    else procedure.content
                ),
                score=score,
            )
        )
    return sorted(fused, key=lambda item: item.score, reverse=True)[:top_k]
