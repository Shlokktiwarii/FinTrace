import unittest
from unittest.mock import Mock

from fintrace.core.query_timing import stage, trace_query
from fintrace.retrieval.reranking_service import RerankedRetrievalService


class QueryLatencyTests(unittest.TestCase):
    def test_rerank_pool_preserves_search_depth(self):
        hybrid, reranker = Mock(), Mock()
        service = RerankedRetrievalService(hybrid, reranker)
        for cap, expected in [(None, 20), (10, 10), (25, 20)]:
            service.search("test", limit=5, candidate_limit=20, rerank_limit=cap)
            hybrid.search.assert_called_with(query="test", limit=expected, candidate_limit=20)
            reranker.rerank.assert_called_with(query="test", candidates=hybrid.search.return_value, limit=5)

    def test_rejects_undersized_pool(self):
        hybrid = Mock()
        service = RerankedRetrievalService(hybrid, Mock())
        with self.assertRaises(ValueError):
            service.search("test", limit=5, rerank_limit=4)
        hybrid.search.assert_not_called()

    def test_timing_isolation_and_failure(self):
        with trace_query(20, 10) as (outer, timings):
            with trace_query(10, 5) as (inner, nested):
                with self.assertLogs("uvicorn.error", level="WARNING") as logs:
                    with self.assertRaises(RuntimeError), stage("llm"):
                        raise RuntimeError("private payload")
                self.assertNotIn("private payload", str(logs.output))
                self.assertIn(inner, str(logs.output))
            with stage("verify"):
                pass
        self.assertNotEqual(inner, outer)
        self.assertEqual(set(timings), {"verify", "total"})
        self.assertEqual(set(nested), {"llm", "total"})
