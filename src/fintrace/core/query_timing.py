"""Request-local timings for synchronous query stages. Never log user input."""
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
import logging
from time import perf_counter
from uuid import uuid4

logger = logging.getLogger("uvicorn.error")
_current: ContextVar[tuple[str, dict[str, float]] | None] = ContextVar(
    "fintrace_query", default=None
)


@contextmanager
def stage(name: str) -> Iterator[None]:
    current = _current.get()
    if current is None:
        yield
        return
    request_id, timings = current
    start = perf_counter()
    try:
        yield
    except Exception as exc:
        logger.warning("query=%s failed_stage=%s error=%s upstream_status=%s",
                       request_id, name, type(exc).__name__, getattr(exc, "status_code", None))
        raise
    finally:
        timings[name] = (perf_counter() - start) * 1000
        logger.info("query=%s stage=%s ms=%.1f", request_id, name, timings[name])


@contextmanager
def trace_query(candidates: int, rerank_limit: int) -> Iterator[tuple[str, dict[str, float]]]:
    request_id = uuid4().hex[:16]
    timings: dict[str, float] = {}
    token = _current.set((request_id, timings))
    start = perf_counter()
    try:
        logger.info("query=%s start candidates=%d rerank_limit=%d",
                    request_id, candidates, rerank_limit)
        yield request_id, timings
    finally:
        _current.reset(token)
        timings["total"] = (perf_counter() - start) * 1000
        logger.info("query=%s total_ms=%.1f", request_id, timings["total"])
