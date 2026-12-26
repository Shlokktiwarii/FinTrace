from fastembed import TextEmbedding


class FastEmbedEmbeddingProvider:
    """Generate embeddings using ONNX Runtime."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        batch_size: int = 4,
        threads: int = 1,
    ) -> None:

        if batch_size < 1:
            raise ValueError("Batch size must be at least 1")

        if threads < 1:
            raise ValueError("Threads must be at least 1")

        self._model = TextEmbedding(
            model_name=model_name,
            threads=threads,
            providers=["CPUExecutionProvider"],
        )

        self._batch_size = batch_size
        self._dimension = TextEmbedding.get_embedding_size(
            model_name
        )

    @property
    def dimension(self) -> int:
        """Return embedding vector dimensions."""
        return self._dimension

    def embed(self, text: str) -> list[float]:
        """Generate an embedding for a single text."""
        return self.embed_many([text])[0]

    def embed_many(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Generate embeddings for multiple texts."""

        if not texts:
            return []

        if any(not text.strip() for text in texts):
            raise ValueError("Embedding text cannot be empty")

        return [
            vector.tolist()
            for vector in self._model.embed(
                texts,
                batch_size=self._batch_size,
            )
        ]