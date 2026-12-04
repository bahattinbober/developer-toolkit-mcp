"""In-memory BM25 retrieval index."""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass

from developer_toolkit.retrieval.documents import (
    SemanticDocument,
)
from developer_toolkit.retrieval.tokenizer import tokenize


@dataclass(frozen=True)
class SearchHit:
    document: SemanticDocument
    score: float
    matched_terms: tuple[str, ...]


class BM25Index:
    """Rank semantic documents using BM25."""

    def __init__(
        self,
        documents: list[SemanticDocument],
        k1: float = 1.5,
        b: float = 0.75,
    ):
        if not math.isfinite(k1) or k1 <= 0:
            raise ValueError("k1 must be positive and finite.")

        if not 0 <= b <= 1:
            raise ValueError("b must be between 0 and 1.")

        self.documents = tuple(documents)
        self.k1 = k1
        self.b = b

        self.postings = defaultdict(list)
        self.lengths = []

        ids = set()

        for index, document in enumerate(self.documents):
            if document.document_id in ids:
                raise ValueError("Duplicate document ID.")

            ids.add(document.document_id)

            tokens = tokenize(document.text)
            frequencies = Counter(tokens)

            self.lengths.append(len(tokens))

            for term, frequency in frequencies.items():
                self.postings[term].append((index, frequency))

        self.average_length = sum(self.lengths) / max(len(self.documents), 1)

        self.idf = {}

        count = len(self.documents)

        for term, postings in self.postings.items():
            frequency = len(postings)

            self.idf[term] = math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))

    def search(
        self,
        query: str,
        limit: int = 20,
    ) -> list[SearchHit]:
        """Return ranked documents matching query terms."""

        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")

        if not self.documents:
            return []

        terms = sorted(set(tokenize(query)))

        scores = defaultdict(float)
        matches = defaultdict(set)

        average = max(self.average_length, 1)

        for term in terms:
            for index, frequency in self.postings.get(term, []):
                length = self.lengths[index]

                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * length / average
                )

                contribution = self.idf[term] * frequency * (self.k1 + 1) / denominator

                scores[index] += contribution
                matches[index].add(term)

        ranked = sorted(
            scores,
            key=lambda index: (
                -scores[index],
                self.documents[index].file,
                self.documents[index].start_line,
                self.documents[index].document_id,
            ),
        )

        return [
            SearchHit(
                document=self.documents[index],
                score=scores[index],
                matched_terms=tuple(sorted(matches[index])),
            )
            for index in ranked[:limit]
        ]
