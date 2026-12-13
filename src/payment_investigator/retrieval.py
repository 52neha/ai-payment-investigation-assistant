"""Local TF-IDF vector retrieval over synthetic payment procedures.

This is a transparent lexical baseline for learning retrieval. It does not create
semantic embeddings; similar wording and shared terms drive its ranking.
"""

import argparse
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


PROCEDURES_PATH = Path(__file__).resolve().parents[2] / "data" / "procedures"
TOKEN_PATTERN = re.compile(r"[a-z0-9_]+")
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "is", "it", "of", "on", "or", "the", "to", "with", "when",
}


@dataclass(frozen=True, slots=True)
class Procedure:
    procedure_id: str
    title: str
    content: str
    source: str


@dataclass(frozen=True, slots=True)
class ProcedureMatch:
    procedure: Procedure
    score: float


def tokenize(text: str) -> list[str]:
    """Lowercase text into useful word tokens."""
    return [token for token in TOKEN_PATTERN.findall(text.lower()) if token not in STOP_WORDS]


def load_procedures(directory: Path = PROCEDURES_PATH) -> list[Procedure]:
    """Read markdown procedures; IDs come from each file's first `Procedure ID` line."""
    procedures: list[Procedure] = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8-sig")
        lines = text.splitlines()
        title = lines[0].removeprefix("# ").strip() if lines else path.stem
        procedure_id = path.stem.upper().replace("_", "-")
        for line in lines:
            if line.startswith("Procedure ID:"):
                procedure_id = line.partition(":")[2].strip()
                break
        procedures.append(
            Procedure(
                procedure_id=procedure_id,
                title=title,
                content="\n".join(lines[1:]).strip(),
                source=path.name,
            )
        )
    return procedures


def vectorize(tokens: list[str], inverse_document_frequency: dict[str, float]) -> dict[str, float]:
    """Build an L2-normalized sparse TF-IDF vector."""
    counts = Counter(tokens)
    if not counts:
        return {}
    total = sum(counts.values())
    weights = {
        term: (count / total) * inverse_document_frequency.get(term, 0.0)
        for term, count in counts.items()
    }
    norm = math.sqrt(sum(weight * weight for weight in weights.values()))
    return {term: weight / norm for term, weight in weights.items()} if norm else {}


class ProcedureIndex:
    """Small in-memory sparse vector index for the synthetic runbook collection."""

    def __init__(self, procedures: list[Procedure]) -> None:
        if not procedures:
            raise ValueError("No procedures found. Add Markdown files under data/procedures.")
        self.procedures = procedures
        tokenized = [tokenize(f"{item.title} {item.content}") for item in procedures]
        document_frequency: Counter[str] = Counter()
        for tokens in tokenized:
            document_frequency.update(set(tokens))
        count = len(procedures)
        self.idf = {
            term: math.log(1 + count / frequency)
            for term, frequency in document_frequency.items()
        }
        self.vectors = [vectorize(tokens, self.idf) for tokens in tokenized]

    def search(self, query: str, top_k: int = 3) -> list[ProcedureMatch]:
        """Rank procedures by cosine similarity to a query's TF-IDF vector."""
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        query_vector = vectorize(tokenize(query), self.idf)
        if not query_vector:
            return []

        matches: list[ProcedureMatch] = []
        for procedure, document_vector in zip(self.procedures, self.vectors):
            score = sum(
                weight * document_vector.get(term, 0.0)
                for term, weight in query_vector.items()
            )
            if score > 0:
                matches.append(ProcedureMatch(procedure=procedure, score=score))
        return sorted(matches, key=lambda item: item.score, reverse=True)[:top_k]


def main() -> None:
    parser = argparse.ArgumentParser(description="Search synthetic payment procedures.")
    parser.add_argument("query", nargs="+", help="Words describing the payment issue")
    parser.add_argument("--top-k", type=int, default=3, help="Maximum matches to show")
    args = parser.parse_args()

    index = ProcedureIndex(load_procedures())
    query = " ".join(args.query)
    matches = index.search(query, top_k=args.top_k)
    print(f"Query: {query}")
    if not matches:
        print("No matching procedures found.")
        return
    for match in matches:
        print(f"\n{match.procedure.procedure_id} — {match.procedure.title} (score={match.score:.3f})")
        print(f"Source: {match.procedure.source}")
        print(match.procedure.content)


if __name__ == "__main__":
    main()
