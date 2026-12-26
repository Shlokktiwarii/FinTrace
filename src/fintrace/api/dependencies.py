from fintrace.core.config import Settings
from fintrace.generation.provider_factory import create_llm_provider
from fintrace.generation.service import GenerationService
from fintrace.ingestion.indexing_pipeline import DocumentIndexingPipeline
from fintrace.ingestion.parsers.pdf import PdfParser
from fintrace.ingestion.normalizer import DocumentNormalizer
from fintrace.ingestion.structure import DocumentStructureExtractor
from fintrace.ingestion.chunker import DocumentChunker

from fintrace.retrieval.fastembed_provider import (
    FastEmbedEmbeddingProvider,
)
from fintrace.retrieval.fastembed_reranker import FastEmbedReranker
from fintrace.retrieval.hybrid import HybridRetrievalService
from fintrace.retrieval.qdrant_store import QdrantVectorStore
from fintrace.retrieval.qdrant_bm25 import QdrantBM25Retriever
from fintrace.retrieval.reranking_service import RerankedRetrievalService
from fintrace.retrieval.service import DenseRetrievalService
from fintrace.retrieval.indexer import ChunkIndexer

from fintrace.verification.service import VerificationService


def initialize_services(settings: Settings) -> dict:

    embedding_provider = FastEmbedEmbeddingProvider(
        model_name=settings.embedding_model,
        batch_size=settings.embedding_batch_size,
    )

    vector_store = QdrantVectorStore(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
        collection_name=settings.qdrant_collection,
        vector_size=embedding_provider.dimension,
    )

    indexing_pipeline = DocumentIndexingPipeline(
        parser=PdfParser(),
        normalizer=DocumentNormalizer(),
        structure_extractor=DocumentStructureExtractor(),
        chunker=DocumentChunker(),
        indexer=ChunkIndexer(embedding_provider),
        vector_store=vector_store,
    )

    dense_retriever = DenseRetrievalService(
        embedding_provider=embedding_provider,
        vector_store=vector_store,
    )

    sparse_retriever = QdrantBM25Retriever(
        vector_store=vector_store,
    )

    hybrid_retriever = HybridRetrievalService(
        dense_retriever=dense_retriever,
        sparse_retriever=sparse_retriever,
        rrf_k=60,
    )

    reranker = FastEmbedReranker(
        model_name=settings.reranker_model,
        batch_size=settings.reranker_batch_size,
    )

    retrieval_service = RerankedRetrievalService(
        hybrid_retriever=hybrid_retriever,
        reranker=reranker,
    )

    llm_provider = create_llm_provider(settings)

    generation_service = GenerationService(
        provider=llm_provider,
    )

    verification_service = VerificationService()

    return {
        "embedding_provider": embedding_provider,
        "vector_store": vector_store,
        "sparse_retriever": sparse_retriever,
        "indexing_pipeline": indexing_pipeline,
        "retrieval": retrieval_service,
        "generation": generation_service,
        "verification": verification_service,
    }