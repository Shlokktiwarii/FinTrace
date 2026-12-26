from fintrace.retrieval.models import SearchResult
from fintrace.retrieval.qdrant_store import QdrantVectorStore


class QdrantBM25Retriever:
    """Perform BM25 lexical retrieval directly in Qdrant."""

    def __init__(
        self,
        vector_store: QdrantVectorStore,
    ) -> None:
        self._vector_store = vector_store

    def search(
        self,
        query: str,
        limit: int = 5,
    ) -> list[SearchResult]:

        return self._vector_store.search_text(
            query=query,
            limit=limit,
        )