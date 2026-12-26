from qdrant_client import QdrantClient, models

from fintrace.core.config import get_settings
from fintrace.retrieval.fastembed_provider import (
    FastEmbedEmbeddingProvider,
)


def main():
    settings = get_settings()

    client = QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
        timeout=60,
    )

    try:
        source = settings.qdrant_collection

        if source.endswith("_onnx"):
            raise ValueError(
                "Source must be the original collection"
            )

        target = f"{source}_onnx"

        # Optimized for local migration
        provider = FastEmbedEmbeddingProvider(
            model_name=settings.embedding_model,
            batch_size=16,
            threads=4,
        )

        total = client.count(
            collection_name=source,
            exact=True,
        ).count

        if total == 0:
            raise RuntimeError("Source collection is empty")

        print(f"Source collection: {source}")
        print(f"Target collection: {target}")
        print(f"Total chunks: {total}")

        # Create target collection if it does not exist
        if not client.collection_exists(target):
            client.create_collection(
                collection_name=target,
                vectors_config=models.VectorParams(
                    size=provider.dimension,
                    distance=models.Distance.COSINE,
                ),
            )

            print("Target collection created")

        else:
            print("Resuming existing migration")

        # Validate target vector configuration
        config = client.get_collection(
            target
        ).config.params.vectors

        if (
            not isinstance(config, models.VectorParams)
            or config.size != provider.dimension
            or config.distance != models.Distance.COSINE
        ):
            raise RuntimeError(
                "Target collection configuration mismatch"
            )

        offset = None
        processed = 0
        newly_migrated = 0
        skipped = 0

        while True:

            # Fetch chunks in batches
            records, next_offset = client.scroll(
                collection_name=source,
                limit=128,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )

            if not records:
                break

            batch_count = len(records)

            # Check which chunks already exist in target
            existing = client.retrieve(
                collection_name=target,
                ids=[record.id for record in records],
                with_payload=False,
                with_vectors=False,
            )

            existing_ids = {
                record.id for record in existing
            }

            pending = [
                record
                for record in records
                if record.id not in existing_ids
            ]

            skipped += batch_count - len(pending)

            # Generate embeddings only for missing chunks
            if pending:
                texts = []

                for record in pending:
                    payload = record.payload or {}
                    text = payload.get("text")

                    if not isinstance(text, str) or not text.strip():
                        raise ValueError(
                            f"Invalid text for point {record.id}"
                        )

                    texts.append(text)

                embeddings = provider.embed_many(texts)

                points = [
                    models.PointStruct(
                        id=record.id,
                        vector=embedding,
                        payload=record.payload,
                    )
                    for record, embedding in zip(
                        pending,
                        embeddings,
                        strict=True,
                    )
                ]

                client.upsert(
                    collection_name=target,
                    points=points,
                    wait=True,
                )

                newly_migrated += len(points)

            processed += batch_count

            progress = processed / total * 100

            print(
                f"Progress: {processed}/{total} "
                f"({progress:.2f}%) | "
                f"New: {newly_migrated} | "
                f"Skipped: {skipped}",
                flush=True,
            )

            if next_offset is None:
                break

            offset = next_offset

        # Create native BM25 text index
        print("\nCreating Qdrant BM25 index...")

        client.create_payload_index(
            collection_name=target,
            field_name="text",
            field_schema=models.TextIndexParams(
                type=models.TextIndexType.TEXT,
                tokenizer=models.TokenizerType.WORD,
                lowercase=True,
                scoring=models.TextScoringParams(
                    type=models.TextScoringType.BM25,
                ),
            ),
            wait=True,
        )

        # Validate migration
        migrated = client.count(
            collection_name=target,
            exact=True,
        ).count

        current_source_count = client.count(
            collection_name=source,
            exact=True,
        ).count

        print("\n--- Migration Summary ---")
        print(f"Original chunks: {total}")
        print(f"Newly migrated: {newly_migrated}")
        print(f"Previously migrated: {skipped}")
        print(f"Target chunks: {migrated}")

        if current_source_count != total:
            raise RuntimeError(
                "Source collection changed during migration"
            )

        if migrated != total:
            raise RuntimeError(
                "Migration count mismatch"
            )

        print("\nMigration completed successfully!")
        print(f"New collection: {target}")

    finally:
        client.close()


if __name__ == "__main__":
    main()