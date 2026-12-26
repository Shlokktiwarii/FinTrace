from fastembed.rerank.cross_encoder import TextCrossEncoder

from fintrace.retrieval.models import SearchResult


class FastEmbedReranker:
    """Rerank retrieved chunks using ONNX Runtime."""

    def __init__(
        self,
        model_name: str = "Xenova/ms-marco-MiniLM-L-6-v2",
        batch_size: int = 4,
    ) -> None:
        if batch_size < 1:
            raise ValueError("Batch size must be at least 1")

        self._model = TextCrossEncoder(
            model_name=model_name,
            threads=1,
            providers=["CPUExecutionProvider"],
        )
        self._batch_size = batch_size

    def rerank(
        self,
        query: str,
        candidates: list[SearchResult],
        limit: int | None = None,
    ) -> list[SearchResult]:

        if not query.strip():
            raise ValueError("Query must not be empty")

        if limit is not None and limit < 1:
            raise ValueError("Limit must be at least 1")

        if not candidates:
            return []

        documents = [
            candidate.chunk.text
            for candidate in candidates
        ]

        scores = list(
            self._model.rerank(
                query,
                documents,
                batch_size=self._batch_size,
            )
        )

        results = [
            SearchResult(
                chunk=candidate.chunk,
                score=float(score),
            )
            for candidate, score in zip(
                candidates,
                scores,
                strict=True,
            )
        ]

        results.sort(
            key=lambda result: result.score,
            reverse=True,
        )

        return results[:limit]